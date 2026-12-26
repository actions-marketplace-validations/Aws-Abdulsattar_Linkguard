"""Markdown link and heading anchor extraction."""

import html
import re
from pathlib import Path

from linkguard.models import LinkRef

# Prefer one level of balanced parentheses. If the closing delimiter is missing
# after a pair, fall back to the original first-')' rule for malformed targets.
_DESTINATION = r'\(((?:[^()\s]|\([^()\s]*\))+|[^)\s]+)(?:\s+"[^"]*")?\)'
# Match links/images and autolinks in one pass so [text](<https://...>) counts once.
_MD_LINK_RE = re.compile(
    rf"!?\[[^\]]*\]{_DESTINATION}|(?<!\\)<(https?://[^\s<>]+)>",
    re.IGNORECASE,
)
# Badge: an image inside a link, [![alt](image)](target). Both targets count.
_BADGE_RE = re.compile(rf"\[!\[[^\]]*\]{_DESTINATION}\]{_DESTINATION}")
# Matches HTML anchor tags: <a href="..."> or <a href='...'>
# Requires whitespace before href so attributes like data-href are ignored.
_HTML_LINK_RE = re.compile(
    r"""<a\b[^>]*\s+href\s*=\s*(?:"([^"]*)"|'([^']*)')""",
    re.IGNORECASE,
)
_HTML_IMAGE_RE = re.compile(
    # Skip complete quoted attributes so src-like text inside alt is not a link.
    r"""<img(?=\s)(?:[^<>"']|"[^"]*"|'[^']*')*?\ssrc\s*=\s*(?:"([^"]*)"|'([^']*)')""",
    re.IGNORECASE,
)
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
_SETEXT_RE = re.compile(r"^\s{0,3}(=+|-+)\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_INLINE_CODE_RE = re.compile(r"`[^`]+`")
# Match code first so link syntax inside it stays literal. A badge must match
# before its inner image, otherwise the outer link destination would survive.
_HEADING_INLINE_RE = re.compile(
    rf"(?P<code>{_INLINE_CODE_RE.pattern})|{_BADGE_RE.pattern}"
    rf"|!\[[^\]]*\]{_DESTINATION}|\[(?P<label>[^\]]*)\]{_DESTINATION}"
)
# Explicit anchors: attr_list "{#custom-id}", HTML id=/name= attributes,
# and footnote definitions "[^1]:" (rendered as #fn:1 by MkDocs/Python-Markdown).
_ATTR_ID_RE = re.compile(r"\{#([A-Za-z0-9_.:-]+)\}")
_HTML_ID_RE = re.compile(r"""<(?:a|h[1-6])\b[^>]*\b(?:id|name)=["']([^"']+)["']""", re.IGNORECASE)
_FOOTNOTE_DEF_RE = re.compile(r"^\s{0,3}\[\^([^\]]+)\]:")

# Any URI scheme (mailto:, vscode:, doi:, ...) or protocol-relative //host
# destination can never be a repo file, so it is skipped like mailto today.
# http(s) is the exception: those stay external and are still checked.
_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)
_REFERENCE_DEF_RE = re.compile(
    r"""^ {0,3}\[([^\]]+)\]:\s*(?:<([^>]+)>|(\S+))(?:\s+(?:"[^"]*"|'[^']*'|\([^)]*\)))?\s*$"""
)
_REFERENCE_USE_RE = re.compile(r"!?(\[([^\]]*)\])(\[([^\]]*)\])?")


def slugify_heading(heading: str) -> str:
    """Convert a Markdown heading to a GitHub-style anchor slug."""
    # GitHub uses the link label but no text from images (including alt text).
    text = _HEADING_INLINE_RE.sub(r"\g<code>\g<label>", heading.strip()).lower()
    # Remove inline markdown formatting like `code` or **bold**.
    # Underscores stay: GitHub keeps them in anchors (snake_case).
    text = re.sub(r"[`*~]", "", text)
    # Keep word characters, spaces, and hyphens
    text = re.sub(r"[^\w\s-]", "", text)
    # Each space becomes a hyphen, as on GitHub: punctuation between
    # spaces leaves a double hyphen ("Tools & Utilities" -> "tools--utilities").
    # Keep spaces left by leading or trailing images ("Title ![CI](ci.svg)" -> "title-").
    return re.sub(r"\s", "-", text)


def extract_anchors(markdown_text: str) -> set[str]:
    """Return all GitHub-style heading anchor slugs in a Markdown document."""
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    in_fence = False

    previous = ""
    for line in markdown_text.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            previous = ""
            continue
        if in_fence:
            previous = ""
            continue

        anchors.update(match.group(1).lower() for match in _ATTR_ID_RE.finditer(line))
        anchors.update(match.group(1).lower() for match in _HTML_ID_RE.finditer(line))
        footnote = _FOOTNOTE_DEF_RE.match(line)
        if footnote:
            anchors.add(f"fn:{footnote.group(1).lower()}")

        match = _HEADING_RE.match(line)
        if match:
            heading_text = match.group(1)
        elif _SETEXT_RE.match(line) and previous.strip() and not _HEADING_RE.match(previous):
            # Setext heading: text line underlined with = (level 1) or - (level 2).
            # A --- after a blank line has no previous text, so it stays a break.
            heading_text = previous.strip()
        else:
            previous = line
            continue
        previous = ""

        heading = _ATTR_ID_RE.sub("", heading_text)
        base = slugify_heading(heading)
        if not base:
            continue

        count = counts.get(base, 0)
        slug = base if count == 0 else f"{base}-{count}"
        counts[base] = count + 1
        anchors.add(slug)

    return anchors


def _strip_html_comments(markdown_text: str) -> str:
    """Remove HTML comments outside fenced/inline code while preserving line numbers."""
    out_lines: list[str] = []
    in_fence = False
    in_comment = False

    for line in markdown_text.splitlines():
        if not in_comment and _FENCE_RE.match(line):
            in_fence = not in_fence
            out_lines.append(line)
            continue
        if in_fence:
            out_lines.append(line)
            continue

        result: list[str] = []
        i = 0
        n = len(line)
        while i < n:
            if in_comment:
                end = line.find("-->", i)
                if end == -1:
                    break
                in_comment = False
                i = end + 3
            else:
                if line[i] == "`":
                    tick_end = i
                    while tick_end < n and line[tick_end] == "`":
                        tick_end += 1
                    ticks = line[i:tick_end]
                    close = line.find(ticks, tick_end)
                    if close != -1:
                        result.append(line[i : close + len(ticks)])
                        i = close + len(ticks)
                        continue
                if line.startswith("<!--", i):
                    in_comment = True
                    i += 4
                else:
                    result.append(line[i])
                    i += 1

        out_lines.append("".join(result))

    return "\n".join(out_lines)


def extract_links(file_path: Path, markdown_text: str) -> list[LinkRef]:
    """Extract links from Markdown text, skipping code blocks and HTML comments."""
    links: list[LinkRef] = []
    lines = _strip_html_comments(markdown_text).splitlines()
    definitions: dict[str, str] = {}
    in_fence = False

    # Collect definitions first so shortcut references can resolve regardless
    # of whether their definition appears before or after the usage.
    for line in lines:
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        cleaned = _INLINE_CODE_RE.sub("", line)
        definition = _REFERENCE_DEF_RE.match(cleaned)
        if definition:
            label = " ".join(definition.group(1).split()).casefold()
            target = (definition.group(2) or definition.group(3)).strip()
            definitions[label] = target

    in_fence = False
    for line_number, line in enumerate(lines, start=1):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        cleaned = _INLINE_CODE_RE.sub("", line)
        raw_matches: list[tuple[int, str]] = []
        badge_spans: list[tuple[int, int]] = []
        for match in _BADGE_RE.finditer(cleaned):
            badge_spans.append(match.span())
            raw_matches.append((match.start(), match.group(1).strip("<>")))
            raw_matches.append((match.start() + 1, match.group(2).strip("<>")))
        raw_matches.extend(
            (match.start(), (match.group(1) or match.group(2)).strip("<>"))
            for match in _MD_LINK_RE.finditer(cleaned)
            if not any(start <= match.start() < end for start, end in badge_spans)
        )
        for pattern in (_HTML_LINK_RE, _HTML_IMAGE_RE):
            for match in pattern.finditer(cleaned):
                target = match.group(1) if match.group(1) is not None else match.group(2)
                raw_matches.append((match.start(), target.strip()))
        # Reference definitions are metadata, not link usages.
        if _REFERENCE_DEF_RE.match(cleaned):
            continue

        for reference in _REFERENCE_USE_RE.finditer(cleaned):
            # Inline links are already handled by _MD_LINK_RE.
            if reference.end() < len(cleaned) and cleaned[reference.end()] == "(":
                continue
            label_text = reference.group(4)
            if not label_text:
                label_text = reference.group(2)
            label = " ".join(label_text.split()).casefold()
            target = definitions.get(label)
            if target is not None:
                raw_matches.append((reference.start(), target))

        raw_matches.sort(key=lambda item: item[0])

        for _, raw_target in raw_matches:
            target = html.unescape(raw_target)
            is_external = target.lower().startswith(("http://", "https://"))
            if not target or target.startswith("//"):
                continue
            if not is_external and _SCHEME_RE.match(target):
                continue
            links.append(
                LinkRef(
                    source_file=file_path,
                    line_number=line_number,
                    target=target,
                    is_external=is_external,
                    raw_target=raw_target if raw_target != target else None,
                )
            )

    return links
