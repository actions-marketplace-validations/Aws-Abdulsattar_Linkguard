"""Tests for internal and external link checking."""

import urllib.error
from pathlib import Path
from unittest.mock import patch

from linkguard.checker import check_external_link, run_checks
from linkguard.models import LinkRef, LinkStatus


def test_internal_links_and_anchors(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "guide.md").write_text("# Setup Guide\n\nHello.\n", encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "[Good](./docs/guide.md#setup-guide)\n"
        "[Bad Anchor](./docs/guide.md#missing)\n"
        "[Missing File](./nope.md)\n",
        encoding="utf-8",
    )

    results = run_checks(tmp_path, internal_only=True)
    statuses = {r.link.target: r.status for r in results}
    assert statuses["./docs/guide.md#setup-guide"] == LinkStatus.OK
    assert statuses["./docs/guide.md#missing"] == LinkStatus.BROKEN
    assert statuses["./nope.md"] == LinkStatus.BROKEN


def test_top_anchor_is_valid_without_matching_heading(tmp_path: Path) -> None:
    (tmp_path / "guide.md").write_text("# Guide\n", encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "# Readme\n"
        "[Top](#top)\n"
        "[Uppercase](#TOP)\n"
        "[Other](guide.md#top)\n"
        "[Other uppercase](guide.md#TOP)\n"
        "[Missing heading](#topic)\n"
        "[Missing file](missing.md#top)\n",
        encoding="utf-8",
    )

    results = run_checks(tmp_path, internal_only=True)
    statuses = {r.link.target: r.status for r in results}
    assert statuses["#top"] == LinkStatus.OK
    assert statuses["#TOP"] == LinkStatus.OK
    assert statuses["guide.md#top"] == LinkStatus.OK
    assert statuses["guide.md#TOP"] == LinkStatus.OK
    assert statuses["#topic"] == LinkStatus.BROKEN
    assert statuses["missing.md#top"] == LinkStatus.BROKEN


def test_external_redirect_detected() -> None:
    link = LinkRef(
        source_file=Path("README.md"),
        line_number=1,
        target="https://github.com/olduser/repo",
        is_external=True,
    )
    with patch(
        "linkguard.checker._request_url",
        return_value=(200, "https://github.com/newuser/repo", 301),
    ):
        result = check_external_link(link)

    assert result.status == LinkStatus.REDIRECT
    assert result.status_code == 301
    assert result.final_url == "https://github.com/newuser/repo"


def test_external_404_detected() -> None:
    link = LinkRef(
        source_file=Path("README.md"),
        line_number=1,
        target="https://example.com/404",
        is_external=True,
    )
    err = urllib.error.HTTPError(
        url=link.target,
        code=404,
        msg="Not Found",
        hdrs=None,  # type: ignore[arg-type]
        fp=None,
    )
    with patch("linkguard.checker._request_url", side_effect=err):
        result = check_external_link(link)

    assert result.status == LinkStatus.BROKEN
    assert result.status_code == 404
