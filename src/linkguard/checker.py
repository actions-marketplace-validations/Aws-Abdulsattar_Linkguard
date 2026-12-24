"""Internal and external link verification logic."""

import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import unquote

from linkguard import __version__
from linkguard.models import CheckResult, LinkRef, LinkStatus
from linkguard.parser import extract_anchors, extract_links

_SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"}
_USER_AGENT = f"linkguard-cli/{__version__} (+https://github.com/Aws-Abdulsattar/Linkguard)"


class _RedirectTracker(urllib.request.HTTPRedirectHandler):
    """Track permanent redirects (301/308) while still following them."""

    def __init__(self) -> None:
        self.permanent_redirect_code: int | None = None

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if code in (301, 308) and self.permanent_redirect_code is None:
            self.permanent_redirect_code = code
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def find_markdown_files(root: Path) -> list[Path]:
    """Recursively find Markdown files under root, skipping common build/venv dirs."""
    if root.is_file():
        return [root] if root.suffix.lower() in {".md", ".markdown"} else []

    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        # Only skip directories *below* root. Checking the full path
        # would false-clean when root itself contains a segment like
        # "build" or "dist" (e.g. scanning build/docs checks nothing).
        relative_parts = path.relative_to(root).parts
        if any(part in _SKIP_DIRS for part in relative_parts[:-1]):
            continue
        if path.is_file() and path.suffix.lower() in {".md", ".markdown"}:
            files.append(path)
    return files


def _get_anchors(file_path: Path, cache: dict[Path, set[str]]) -> set[str]:
    resolved = file_path.resolve()
    if resolved not in cache:
        text = resolved.read_text(encoding="utf-8", errors="replace")
        cache[resolved] = extract_anchors(text)
    return cache[resolved]


def check_internal_link(
    link: LinkRef,
    root: Path,
    anchor_cache: dict[Path, set[str]],
) -> CheckResult:
    """Verify an internal file path and optional #heading anchor."""
    raw_path, _, anchor = link.target.partition("#")
    raw_path = unquote(raw_path.split("?", maxsplit=1)[0])
    anchor = unquote(anchor)

    if not raw_path:
        target_path = link.source_file
    elif raw_path.startswith("/"):
        target_path = root / raw_path.lstrip("/")
    else:
        target_path = link.source_file.parent / raw_path

    if not target_path.exists():
        return CheckResult(
            link=link,
            status=LinkStatus.BROKEN,
            message=f"Target does not exist: {target_path}",
        )

    # HTML treats #top (case-insensitive) as a document-top fragment.
    if anchor.lower() == "top":
        return CheckResult(link=link, status=LinkStatus.OK)

    # GitHub prefixes rendered heading ids with "user-content-"; the
    # remainder is the ordinary heading slug.
    if anchor.lower().startswith("user-content-"):
        anchor = anchor[len("user-content-") :]
        if anchor.lower() == "top":
            return CheckResult(link=link, status=LinkStatus.OK)

    # GitHub line anchors (#L10, #L10-L20) point into the file view, so
    # they resolve whenever the target file exists.
    if re.fullmatch(r"L\d+(?:-L\d+)?", anchor):
        return CheckResult(link=link, status=LinkStatus.OK)

    if anchor and target_path.is_file() and target_path.suffix.lower() in {".md", ".markdown"}:
        anchors = _get_anchors(target_path, anchor_cache)
        if anchor.lower() not in anchors:
            return CheckResult(
                link=link,
                status=LinkStatus.BROKEN,
                message=f"Missing heading anchor #{anchor} in {target_path.name}",
            )

    return CheckResult(link=link, status=LinkStatus.OK)


def _request_url(url: str, method: str, timeout: float) -> tuple[int, str, int | None]:
    tracker = _RedirectTracker()
    opener = urllib.request.build_opener(tracker)
    req = urllib.request.Request(
        url,
        method=method,
        headers={"User-Agent": _USER_AGENT, "Accept": "*/*"},
    )
    with opener.open(req, timeout=timeout) as resp:
        return resp.status, resp.geturl(), tracker.permanent_redirect_code


def check_external_link(link: LinkRef, timeout: float = 10.0) -> CheckResult:
    """Check an HTTP/HTTPS URL and flag broken links or permanent redirects."""
    url = link.target
    try:
        try:
            code, final_url, perm_code = _request_url(url, "HEAD", timeout)
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 405):
                code, final_url, perm_code = _request_url(url, "GET", timeout)
            else:
                raise
    except urllib.error.HTTPError as exc:
        return CheckResult(
            link=link,
            status=LinkStatus.BROKEN,
            status_code=exc.code,
            message=f"HTTP {exc.code}: {exc.reason}",
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return CheckResult(
            link=link,
            status=LinkStatus.BROKEN,
            message=f"Request failed: {exc}",
        )

    if perm_code is not None and final_url.rstrip("/") != url.rstrip("/"):
        return CheckResult(
            link=link,
            status=LinkStatus.REDIRECT,
            status_code=perm_code,
            final_url=final_url,
            message=f"Permanent redirect ({perm_code}) -> {final_url}",
        )

    return CheckResult(link=link, status=LinkStatus.OK, status_code=code, final_url=final_url)


def run_checks(
    root: Path,
    *,
    internal_only: bool = False,
    ignore_patterns: list[str] | None = None,
    timeout: float = 10.0,
    max_workers: int = 8,
) -> list[CheckResult]:
    """Scan Markdown files under root and return all CheckResults."""
    compiled_ignores: list[re.Pattern[str]] = []
    for pattern in ignore_patterns or []:
        try:
            compiled_ignores.append(re.compile(pattern))
        except re.error as exc:
            raise ValueError(f"invalid --ignore-url regex {pattern!r}: {exc}") from exc
    md_files = find_markdown_files(root)
    anchor_cache: dict[Path, set[str]] = {}

    results: list[CheckResult] = []
    external_links: list[LinkRef] = []

    for md_file in md_files:
        text = md_file.read_text(encoding="utf-8", errors="replace")
        anchor_cache[md_file.resolve()] = extract_anchors(text)

        for link in extract_links(md_file, text):
            # Ignore patterns match the link target or the source file
            # path, so generated directories can be skipped wholesale.
            if any(
                pattern.search(link.target) or pattern.search(link.source_file.as_posix())
                for pattern in compiled_ignores
            ):
                results.append(CheckResult(link=link, status=LinkStatus.SKIPPED))
                continue

            if not link.is_external:
                results.append(check_internal_link(link, root, anchor_cache))
            elif internal_only:
                results.append(CheckResult(link=link, status=LinkStatus.SKIPPED))
            else:
                external_links.append(link)

    if not external_links:
        return results

    # Deduplicate external URLs so each unique URL is fetched once
    unique_urls = {link.target for link in external_links}
    url_results: dict[str, CheckResult] = {}

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_url = {
            executor.submit(
                check_external_link,
                LinkRef(source_file=root, line_number=0, target=url, is_external=True),
                timeout,
            ): url
            for url in unique_urls
        }
        for future in as_completed(future_to_url):
            url = future_to_url[future]
            url_results[url] = future.result()

    for link in external_links:
        base = url_results[link.target]
        results.append(
            CheckResult(
                link=link,
                status=base.status,
                status_code=base.status_code,
                final_url=base.final_url,
                message=base.message,
            )
        )

    return results
