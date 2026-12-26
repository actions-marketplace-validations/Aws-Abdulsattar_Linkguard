"""Tests for Markdown link and anchor parsing."""

from pathlib import Path

from linkguard.parser import extract_anchors, extract_links, slugify_heading


def test_slugify_heading() -> None:
    assert slugify_heading("Getting Started!") == "getting-started"
    assert slugify_heading("`linkguard` CLI v0.1") == "linkguard-cli-v01"
    # GitHub keeps a double hyphen where punctuation sat between spaces.
    assert slugify_heading("AI-Powered & Next-Gen IDEs") == "ai-powered--next-gen-ides"
    assert slugify_heading("Version Control & Tools") == "version-control--tools"


def test_heading_links_use_their_visible_text() -> None:
    assert slugify_heading("[Linked Heading](https://example.com/docs)") == "linked-heading"
    heading = 'Use [**Docs**](guide(v2).md "Read me") and [`setup_steps`](setup.md)'
    assert slugify_heading(heading) == "use-docs-and-setup_steps"


def test_heading_images_and_badges_leave_surrounding_spaces() -> None:
    assert slugify_heading("Title [![CI](badge.svg)](ci-url)") == "title-"
    assert slugify_heading("![Logo](logo.png) Project") == "-project"
    assert slugify_heading("Build [![CI](ci(1).svg)](run(main)) status") == "build--status"


def test_heading_link_syntax_inside_code_is_literal() -> None:
    assert slugify_heading("`[x](y)` and [Docs](guide.md)") == "xy-and-docs"


def test_linked_heading_shares_the_plain_heading_counter() -> None:
    assert extract_anchors("## [Usage](docs.md)\n## Usage") == {"usage", "usage-1"}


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


def test_extract_links_skips_uri_schemes_and_protocol_relative() -> None:
    md = """[a](vscode:extension/foo) [b](obsidian://open?vault=x)
[c](doi:10.1234/example) [d](//example.com/page) [e](tel:+12345)
[f](./guide.md) [g](/abs.md) [h](https://example.com) [i](HTTP://example.com)
<a href="vscode://file/x">app</a> and <a href="//example.com/y">cdn</a>
"""
    links = extract_links(Path("README.md"), md)
    assert [(link.target, link.is_external) for link in links] == [
        ("./guide.md", False),
        ("/abs.md", False),
        ("https://example.com", True),
        ("HTTP://example.com", True),
    ]


def test_extract_http_autolinks_in_source_order() -> None:
    md = """See <https://example.com/docs> and [guide](./guide.md).
<a href="./local.md">local</a> and <HTTP://example.com/path?q=1#part>.
[label](<https://example.com/once>) and <https://example.com/a(b)>.
"""
    links = extract_links(Path("README.md"), md)
    assert [(link.target, link.is_external, link.line_number) for link in links] == [
        ("https://example.com/docs", True, 1),
        ("./guide.md", False, 1),
        ("./local.md", False, 2),
        ("HTTP://example.com/path?q=1#part", True, 2),
        ("https://example.com/once", True, 3),
        ("https://example.com/a(b)", True, 3),
    ]


def test_extract_links_handles_titles_line_edges_and_crlf() -> None:
    md = '[first](./first.md "title") and [second](./second.md)\r\n[third](./third.md)'

    links = extract_links(Path("README.md"), md)

    assert [(link.target, link.line_number) for link in links] == [
        ("./first.md", 1),
        ("./second.md", 1),
        ("./third.md", 2),
    ]


def test_ignore_email_non_links_and_autolinks_in_code() -> None:
    md = """<someone@example.com> <mailto:someone@example.com> <div> <your-token>
<https://example.com/has spaces> and `<https://example.com/inline>`
~~~md
<https://example.com/fenced>
~~~
"""
    md += r"Escaped: \<https://example.com/escaped>"
    assert extract_links(Path("README.md"), md) == []


def test_extract_html_images_in_source_order() -> None:
    md = """[first](a.md) <img alt="a > b" src='local.png'> <a href="b.md">next</a>
<IMG data-src="lazy.png" SRC = "https://example.com/photo.jpg" />
<img data-src="lazy.png" srcset="other.jpg 2x" alt="fake src='skip.png'">
<img src=""> <img src="data:image/png;base64,abc"> `<img src="inline.png">`
~~~
<img src="fenced.png">
~~~
"""
    links = extract_links(Path("README.md"), md)
    assert [(link.target, link.is_external, link.line_number) for link in links] == [
        ("a.md", False, 1),
        ("local.png", False, 1),
        ("b.md", False, 1),
        ("https://example.com/photo.jpg", True, 2),
    ]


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


def test_extract_reference_style_links() -> None:
    md = """[Guide][docs] and [docs][] and [docs].
![diagram][IMAGE]

[docs]: ./guide.md "Guide title"
[image]: <./diagram.png> 'Image title'
"""
    links = extract_links(Path("README.md"), md)

    assert [(link.target, link.line_number) for link in links] == [
        ("./guide.md", 1),
        ("./guide.md", 1),
        ("./guide.md", 1),
        ("./diagram.png", 2),
    ]


def test_reference_labels_are_case_insensitive_and_collapse_whitespace() -> None:
    md = """[Read this][  My   Guide  ]
[my guide]: https://example.com/guide (Optional title)
"""
    links = extract_links(Path("README.md"), md)

    assert [(link.target, link.is_external, link.line_number) for link in links] == [
        ("https://example.com/guide", True, 1),
    ]


def test_reference_links_skip_code_and_undefined_labels() -> None:
    md = """`[inline][ref]`
```md
[fenced][ref]
```
[undefined][missing] and [ref]
[ref]: ./real.md
"""
    links = extract_links(Path("README.md"), md)

    assert [(link.target, link.line_number) for link in links] == [
        ("./real.md", 5),
    ]


def test_balanced_parentheses_in_destinations() -> None:
    md = (
        "![screenshot](./Screenshot(234).png) "
        "[Python](https://en.wikipedia.org/wiki/Python_(programming_language)) "
        '[release](docs_(v1)/guide(2).md "title")'
    )
    assert [link.target for link in extract_links(Path("README.md"), md)] == [
        "./Screenshot(234).png",
        "https://en.wikipedia.org/wiki/Python_(programming_language)",
        "docs_(v1)/guide(2).md",
    ]


def test_balanced_parentheses_in_both_badge_targets() -> None:
    md = '[![CI](ci(1).svg "build")](project_(main) "status")'
    assert [link.target for link in extract_links(Path("README.md"), md)] == [
        "ci(1).svg",
        "project_(main)",
    ]


def test_angle_bracket_destinations_keep_parentheses_and_titles() -> None:
    md = (
        "[example](<(https://example.com/path_(foo))>) "
        '[guide](<foo(bar).md> "Title") '
        "[![badge](<badge(unpaired).svg>)](<docs/unclosed(.md>) "
        "[plain](ordinary.md)"
    )
    assert [link.target for link in extract_links(Path("README.md"), md)] == [
        "(https://example.com/path_(foo))",
        "foo(bar).md",
        "badge(unpaired).svg",
        "docs/unclosed(.md",
        "ordinary.md",
    ]


def test_parenthesised_reference_definition_is_not_a_destination() -> None:
    md = """[invalid] and [ordinary] and [angle]
[invalid]: (foo.md)
[ordinary]: (foo).md
[angle]: <(foo.md)>
"""
    assert [link.target for link in extract_links(Path("README.md"), md)] == [
        "(foo).md",
        "(foo.md)",
    ]


def test_unbalanced_parentheses_keep_first_closing_delimiter() -> None:
    md = "[partial](docs(v1) [next](ok.md) [extra](a.md))"
    assert [link.target for link in extract_links(Path("README.md"), md)] == [
        "docs(v1",
        "ok.md",
        "a.md",
    ]


def test_extract_links_badge_image_inside_link() -> None:
    text = (
        "[![CI](https://img.example/badge.svg)](https://example.com/actions) and [plain](docs.md)"
    )
    links = extract_links(Path("README.md"), text)
    assert [link.target for link in links] == [
        "https://img.example/badge.svg",
        "https://example.com/actions",
        "docs.md",
    ]


def test_setext_headings_produce_anchors():
    text = "My Heading\n==========\n\nSub Heading\n-----------\n"
    assert extract_anchors(text) == {"my-heading", "sub-heading"}


def test_setext_duplicate_suffixes():
    text = "Title\n=====\n\n# Title\n"
    assert extract_anchors(text) == {"title", "title-1"}


def test_thematic_break_is_not_a_heading():
    assert extract_anchors("Some text.\n\n---\n\nMore text.\n") == set()


def test_extract_links_decodes_html_entities_in_targets() -> None:
    text = "[search](https://example.com/search?a=1&amp;b=2) [docs](docs/guide&amp;reference.md)"
    links = extract_links(Path("README.md"), text)
    assert [link.target for link in links] == [
        "https://example.com/search?a=1&b=2",
        "docs/guide&reference.md",
    ]


def test_setext_inside_fence_ignored():
    assert extract_anchors("```\nHeading\n=======\n```\n") == set()


def test_extract_links_skips_single_and_multiline_html_comments() -> None:
    md = """<!-- [Name](https://ignored-single.example) -->
[Before](before.md) <!-- [mid](https://ignored-inline.example) --> [After](after.md)
<!--
[Multiline](https://ignored-multi.example)
[ref-in-comment]: https://ignored-ref.example
-->
Use `<!-- [code](https://ignored-code.example) -->` safely.
[Final](final.md)
"""
    links = extract_links(Path("README.md"), md)
    assert [(link.target, link.line_number) for link in links] == [
        ("before.md", 2),
        ("after.md", 2),
        ("final.md", 8),
    ]


def test_html_anchors_on_any_element() -> None:
    md = """<dt id="Term">Term</dt><span NAME='alias'></span>
<div class="box" id = "Box" name="other"></div>
<custom-element
    id=details></custom-element>"""
    assert extract_anchors(md) == {"term", "alias", "box", "other", "details"}


def test_html_anchors_ignore_lookalikes_and_examples() -> None:
    md = """<a data-id="wrong" title="example name='fake'"></a>
<!-- <span id="hidden"></span> -->
`<div id="inline">`
```html
<dt id="fenced">
```
<h2 id="real">Heading</h2>"""
    assert extract_anchors(md) == {"real"}


def test_extract_links_skips_indented_code_blocks() -> None:
    md = "    [code](missing.md)\n\t[tab](missing.md)\n\n[real](target.md)"
    links = extract_links(Path("README.md"), md)
    assert [(link.target, link.line_number) for link in links] == [("target.md", 4)]


def test_extract_links_keeps_indented_paragraph_and_list_links() -> None:
    md = (
        "A paragraph\n    [continuation](paragraph.md)\n\n"
        "- list item\n    [continuation](list.md)\n\n"
        "    [same list](list2.md)\n\n"
        "      [nested code](missing.md)\n\n"
        "[outside](outside.md)"
    )
    assert [link.target for link in extract_links(Path("README.md"), md)] == [
        "paragraph.md",
        "list.md",
        "list2.md",
        "outside.md",
    ]


def test_extract_links_respects_escaped_brackets() -> None:
    md = r"\[literal](missing.md) [a\]b](target.md) \\[real](even.md)"
    assert [link.target for link in extract_links(Path("README.md"), md)] == [
        "target.md",
        "even.md",
    ]


def test_extract_links_skips_escaped_reference_uses() -> None:
    md = "[ref]: valid.md\n\n" + r"\[ref] [ref]"
    assert [link.target for link in extract_links(Path("README.md"), md)] == ["valid.md"]
