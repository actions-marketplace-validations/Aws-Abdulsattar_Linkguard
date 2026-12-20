"""Tests for Markdown link and anchor parsing."""

from pathlib import Path

from linkguard.parser import extract_anchors, extract_links, slugify_heading


def test_slugify_heading() -> None:
    assert slugify_heading("Getting Started!") == "getting-started"
    assert slugify_heading("`linkguard` CLI v0.1") == "linkguard-cli-v01"


def test_extract_anchors_handles_duplicates_and_fences() -> None:
    md = """# Overview
## Usage
```markdown
# Not A Heading
```
## Usage
"""
    anchors = extract_anchors(md)
    assert anchors == {"overview", "usage", "usage-1"}


def test_extract_links_skips_code_blocks_and_mailto() -> None:
    md = """See [Docs](./docs/guide.md) and [Home](https://example.com).
Ignore `inline [fake](https://bad.invalid)` and [email](mailto:test@example.com).

```md
[fenced](https://ignored.invalid)
```
"""
    links = extract_links(Path("README.md"), md)
    targets = [link.target for link in links]
    assert targets == ["./docs/guide.md", "https://example.com"]
    assert [link.is_external for link in links] == [False, True]


def test_extract_html_anchor_links() -> None:
    md = """See <a href="https://example.com/docs">docs</a>.
And <A class="btn" HREF='./guide.md'>guide</A>.
Jump to <a href="#overview">overview</a>.
Check <a data-href="./ignored-attr.md" href=" ./spaced.md ">spaced</a>.
Ignore <a href="mailto:test@example.com">mail</a> and <a href="tel:+12345">phone</a>.
Ignore <a href="javascript:void(0)">js</a> and <a href="JAVASCRIPT:alert(1)">JS</a>.
Ignore <a id="named" name="anchor"></a> and `inline <a href="https://bad.invalid">code</a>`.
Mix [md](./first.md) and <a href="./second.md">html</a> on one line.

```html
<a href="https://fenced.invalid">fenced</a>
```
"""
    links = extract_links(Path("README.md"), md)
    assert [(link.target, link.is_external, link.line_number) for link in links] == [
        ("https://example.com/docs", True, 1),
        ("./guide.md", False, 2),
        ("#overview", False, 3),
        ("./spaced.md", False, 4),
        ("./first.md", False, 8),
        ("./second.md", False, 8),
    ]
