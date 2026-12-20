"""Command-line interface for linkguard."""

import argparse
import json
import math
import os
import sys
from pathlib import Path

from linkguard import __version__
from linkguard.checker import find_markdown_files, run_checks
from linkguard.config import load_config
from linkguard.fixer import apply_redirect_fixes
from linkguard.models import CheckResult, LinkStatus


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="linkguard",
        description="Check Markdown docs for broken links, missing anchors, and moved URLs.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="File or directory to scan (default: current directory).",
    )
    parser.add_argument(
        "--internal-only",
        action="store_true",
        help="Only check internal file paths and heading anchors (no HTTP requests).",
    )
    parser.add_argument(
        "--strict-redirects",
        action="store_true",
        help="Treat permanent redirects (301/308) as failures (exit code 1).",
    )
    parser.add_argument(
        "--fail-on-empty",
        action="store_true",
        help="Exit with code 1 when no Markdown files are found.",
    )
    parser.add_argument(
        "--fix-redirects",
        action="store_true",
        help="Automatically rewrite permanent redirects (301/308) to their final URL.",
    )
    parser.add_argument(
        "--ignore-url",
        action="append",
        default=[],
        metavar="REGEX",
        help="Regex pattern for URLs or paths to skip (can be used multiple times).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="HTTP request timeout in seconds (default: 10, or pyproject.toml setting).",
    )
    parser.add_argument(
        "--github-annotations",
        action="store_true",
        help="Emit GitHub Actions workflow annotations (auto-enabled in GitHub Actions).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output results as JSON.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _format_json(
    results: list[CheckResult],
    fixed_count: int,
    *,
    files_scanned: int,
    warning: str | None = None,
) -> str:
    payload = {
        "files_scanned": files_scanned,
        "warning": warning,
        "fixed_redirects": fixed_count,
        "results": [
            {
                "file": str(r.link.source_file),
                "line": r.link.line_number,
                "target": r.link.target,
                "status": r.status.value,
                "status_code": r.status_code,
                "final_url": r.final_url,
                "message": r.message,
            }
            for r in results
        ],
    }
    return json.dumps(payload, indent=2)


def _escape_annotation(value: object, *, property_value: bool = False) -> str:
    """Escape a value for a GitHub Actions workflow command.

    Link targets and file names come from scanned documents, so they must
    not be able to break out of the annotation or forge new commands.
    """
    text = str(value).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if property_value:
        text = text.replace(":", "%3A").replace(",", "%2C")
    return text


def _emit_github_annotations(
    broken: list[CheckResult],
    redirects: list[CheckResult],
    *,
    strict_redirects: bool,
) -> None:
    for r in broken:
        msg = r.message or "Broken link"
        print(
            f"::error file={_escape_annotation(r.link.source_file, property_value=True)},"
            f"line={r.link.line_number}::"
            f"{_escape_annotation(r.link.target)}: {_escape_annotation(msg)}"
        )

    level = "error" if strict_redirects else "warning"
    for r in redirects:
        dest = r.final_url or r.message
        print(
            f"::{level} file={_escape_annotation(r.link.source_file, property_value=True)},"
            f"line={r.link.line_number}::"
            f"Permanent redirect: {_escape_annotation(r.link.target)} -> "
            f"{_escape_annotation(dest)}"
        )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point.

    Returns 0 if clean, 1 if link failures were found, and 2 for usage
    or configuration errors (bad path, invalid regex, invalid config).
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    target_path = Path(args.path)

    if not target_path.exists():
        print(
            f"Error: path does not exist: {target_path} "
            "(check the path or pass a file/directory, e.g. `linkguard docs`)",
            file=sys.stderr,
        )
        return 2

    markdown_files = find_markdown_files(target_path)

    try:
        cfg = load_config(target_path)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    internal_only = args.internal_only or cfg.internal_only
    strict_redirects = args.strict_redirects or cfg.strict_redirects
    fail_on_empty = args.fail_on_empty or cfg.fail_on_empty
    timeout = args.timeout if args.timeout is not None else cfg.timeout
    if not math.isfinite(timeout) or timeout <= 0:
        print(
            f"Error: --timeout must be a finite number of seconds greater than 0 "
            f"(e.g. --timeout 10), got {timeout}",
            file=sys.stderr,
        )
        return 2
    ignore_patterns = [*cfg.ignore_urls, *args.ignore_url]
    github_annotations = args.github_annotations or os.environ.get("GITHUB_ACTIONS") == "true"

    try:
        results = run_checks(
            target_path,
            internal_only=internal_only,
            ignore_patterns=ignore_patterns,
            timeout=timeout,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    # An empty scan is a pass by default, but --fail-on-empty makes it
    # a failure: nothing was checked, so CI must not go green. It
    # must never look like a checked-and-clean scan, so it carries an
    # explicit warning. This is scan-level state, not a LinkStatus —
    # there is no link to attach a status to.
    warning = None
    if not markdown_files:
        warning = f"No Markdown files found under {target_path}; nothing was checked."

    fixed_count = apply_redirect_fixes(results) if args.fix_redirects else 0

    broken = [r for r in results if r.status == LinkStatus.BROKEN]
    redirects = [r for r in results if r.status == LinkStatus.REDIRECT]
    ok_count = sum(1 for r in results if r.status == LinkStatus.OK)
    skipped_count = sum(1 for r in results if r.status == LinkStatus.SKIPPED)

    if args.as_json:
        print(
            _format_json(
                results,
                fixed_count,
                files_scanned=len(markdown_files),
                warning=warning,
            )
        )
    else:
        if warning:
            print(f"[{'ERROR' if fail_on_empty else 'WARNING'}]  {warning}")
            if github_annotations:
                print(f"::{'error' if fail_on_empty else 'warning'}::{_escape_annotation(warning)}")
        for r in broken:
            print(f"[BROKEN]   {r.link.source_file}:{r.link.line_number} -> {r.link.target}")
            if r.message:
                print(f"           {r.message}")
        for r in redirects:
            tag = "[FIXED]   " if args.fix_redirects and r.final_url else "[REDIRECT]"
            print(f"{tag} {r.link.source_file}:{r.link.line_number} -> {r.link.target}")
            if r.message:
                print(f"           {r.message}")

        if github_annotations:
            remaining_redirects = [] if args.fix_redirects else redirects
            _emit_github_annotations(
                broken,
                remaining_redirects,
                strict_redirects=strict_redirects,
            )

        if fixed_count:
            print(f"\nFixed {fixed_count} redirected link(s).")

        print(
            f"\nSummary: {ok_count} ok, {len(redirects)} redirects, "
            f"{len(broken)} broken, {skipped_count} skipped."
        )

    unfixed_redirects = [r for r in redirects if not (args.fix_redirects and r.final_url)]
    if broken or (strict_redirects and unfixed_redirects) or (fail_on_empty and warning):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
