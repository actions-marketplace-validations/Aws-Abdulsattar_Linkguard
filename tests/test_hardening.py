"""Regression tests for the Phase 1 hardening work."""

from pathlib import Path, PureWindowsPath

import pytest

from linkguard.checker import find_markdown_files, run_checks
from linkguard.cli import main
from linkguard.config import load_config
from linkguard.fixer import apply_redirect_fixes
from linkguard.models import CheckResult, LinkRef, LinkStatus
from linkguard.parser import slugify_heading


def test_scan_root_containing_build_segment_is_not_false_clean(tmp_path: Path) -> None:
    docs = tmp_path / "build" / "docs"
    docs.mkdir(parents=True)
    (docs / "README.md").write_text("[Missing](./missing.md)\n", encoding="utf-8")

    assert find_markdown_files(docs) == [docs / "README.md"]
    results = run_checks(docs, internal_only=True)
    assert [r.status for r in results] == [LinkStatus.BROKEN]


def test_nested_build_directory_is_still_skipped(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("# Hi\n", encoding="utf-8")
    build = tmp_path / "build"
    build.mkdir()
    (build / "generated.md").write_text("# Generated\n", encoding="utf-8")

    assert find_markdown_files(tmp_path) == [tmp_path / "README.md"]


def test_percent_encoded_internal_path_and_anchor(tmp_path: Path) -> None:
    (tmp_path / "my guide.md").write_text("# Setup Steps\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("[Guide](./my%20guide.md#setup-steps)\n", encoding="utf-8")

    results = run_checks(tmp_path, internal_only=True)
    assert [r.status for r in results] == [LinkStatus.OK]


def test_slugify_keeps_underscores() -> None:
    assert slugify_heading("setup_steps") == "setup_steps"
    assert slugify_heading("**Bold** heading") == "bold-heading"


def test_invalid_ignore_regex_is_a_clear_error(tmp_path: Path, capsys) -> None:
    (tmp_path / "README.md").write_text("# Hi\n", encoding="utf-8")

    exit_code = main([str(tmp_path), "--internal-only", "--ignore-url", "["])

    assert exit_code == 2
    assert "invalid --ignore-url regex" in capsys.readouterr().err


def test_no_markdown_files_passes_with_a_warning(tmp_path: Path, capsys) -> None:
    exit_code = main([str(tmp_path), "--internal-only"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "[WARNING]" in captured.out
    assert "No Markdown files found" in captured.out
    assert "nothing was checked" in captured.out
    assert "0 ok, 0 redirects, 0 broken, 0 skipped" in captured.out


def test_no_markdown_files_json_reports_files_scanned(tmp_path: Path, capsys) -> None:
    import json

    exit_code = main([str(tmp_path), "--internal-only", "--json"])

    data = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert data["files_scanned"] == 0
    assert "nothing was checked" in data["warning"]
    assert data["results"] == []


@pytest.mark.parametrize("timeout", ["0", "-1", "nan", "inf"])
def test_invalid_timeout_is_a_clear_error(tmp_path: Path, capsys, timeout: str) -> None:
    (tmp_path / "README.md").write_text("# Hi\n", encoding="utf-8")

    exit_code = main([str(tmp_path), "--timeout", timeout])

    assert exit_code == 2
    err = capsys.readouterr().err
    assert "--timeout must be" in err
    assert "e.g. --timeout 10" in err


def test_invalid_config_types_are_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[tool.linkguard]\ntimeout = "soon"\n', encoding="utf-8"
    )

    with pytest.raises(ValueError, match=r"timeout must be a number.*e\.g\. timeout = 10\.0"):
        load_config(tmp_path)


def test_malformed_config_is_reported(tmp_path: Path, capsys) -> None:
    (tmp_path / "README.md").write_text("# Hi\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text("[tool.linkguard\n", encoding="utf-8")

    exit_code = main([str(tmp_path), "--internal-only"])

    assert exit_code == 2
    err = capsys.readouterr().err
    assert "invalid TOML" in err
    assert "fix the syntax error" in err


def test_fixer_does_not_count_unreplaced_links(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    readme.write_text("See <https://github.com/old/repo> for details.\n", encoding="utf-8")
    result = CheckResult(
        link=LinkRef(
            source_file=readme,
            line_number=1,
            target="https://github.com/old/repo",
            is_external=True,
        ),
        status=LinkStatus.REDIRECT,
        status_code=301,
        final_url="https://github.com/new/repo",
    )

    assert apply_redirect_fixes([result]) == 0
    assert "old/repo" in readme.read_text(encoding="utf-8")


def test_explicit_and_footnote_anchors(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "# Title {#custom-id}\n\n"
        '<a id="html-anchor"></a>\n\n'
        "[Custom](#custom-id) [Html](#html-anchor) [Note](#fn:1)\n\n"
        "[^1]: Footnote text.\n",
        encoding="utf-8",
    )

    results = run_checks(tmp_path, internal_only=True)
    assert [r.status for r in results] == [LinkStatus.OK] * 3


def test_ignore_pattern_matches_source_path(tmp_path: Path) -> None:
    generated = tmp_path / "generated"
    generated.mkdir()
    (generated / "page.md").write_text("[Missing](./missing.md)\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Hi\n", encoding="utf-8")

    results = run_checks(tmp_path, internal_only=True, ignore_patterns=[r"generated/"])
    assert [r.status for r in results] == [LinkStatus.SKIPPED]


def test_ignore_pattern_matches_windows_style_source_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "README.md").write_text("# Hi\n", encoding="utf-8")
    link = LinkRef(
        source_file=PureWindowsPath("generated\\page.md"),
        line_number=1,
        target="./missing.md",
        is_external=False,
    )
    monkeypatch.setattr("linkguard.checker.extract_links", lambda md_file, text: [link])

    results = run_checks(tmp_path, internal_only=True, ignore_patterns=[r"generated/"])
    assert [r.status for r in results] == [LinkStatus.SKIPPED]
