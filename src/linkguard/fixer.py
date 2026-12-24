"""Rewrite permanently redirected URLs in Markdown files."""

from collections import defaultdict
from pathlib import Path

from linkguard.models import CheckResult, LinkStatus


def apply_redirect_fixes(results: list[CheckResult]) -> int:
    """Replace redirected link targets with their final URLs. Returns count fixed."""
    by_file: dict[Path, list[CheckResult]] = defaultdict(list)
    for result in results:
        if (
            result.status == LinkStatus.REDIRECT
            and result.final_url
            and result.link.line_number > 0
        ):
            by_file[result.link.source_file].append(result)

    total_fixed = 0
    for file_path, file_results in by_file.items():
        raw = file_path.read_text(encoding="utf-8")
        newline = "\r\n" if "\r\n" in raw else "\n"
        lines = raw.splitlines()
        trailing_newline = raw.endswith(("\n", "\r\n"))

        file_changed = False
        for res in file_results:
            idx = res.link.line_number - 1
            if not (0 <= idx < len(lines)):
                continue
            old_target = res.link.raw_target or res.link.target
            new_target = res.final_url
            if new_target and f"({old_target}" in lines[idx]:
                lines[idx] = lines[idx].replace(f"({old_target}", f"({new_target}", 1)
                total_fixed += 1
                file_changed = True

        if file_changed:
            updated = newline.join(lines) + (newline if trailing_newline else "")
            file_path.write_text(updated, encoding="utf-8")

    return total_fixed
