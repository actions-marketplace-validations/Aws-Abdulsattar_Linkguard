"""Tests for the linkguard CLI."""

import json
from pathlib import Path
from unittest.mock import patch

from linkguard.cli import main
from linkguard.models import CheckResult, LinkStatus


def test_cli_checks_and_ignores_html_image_sources(tmp_path: Path, capsys) -> None:
    (tmp_path / "logo.png").touch()
    (tmp_path / "README.md").write_text(
        '<img src="logo.png"> <img src="missing.png">', encoding="utf-8"
    )
    args = [str(tmp_path), "--internal-only"]
    assert main(args) == 1
    assert "missing.png" in capsys.readouterr().out
    assert main([*args, "--ignore-url", r"missing\.png"]) == 0
    assert "1 ok, 0 redirects, 0 broken" in capsys.readouterr().out


def test_cli_internal_only_clean(tmp_path: Path, capsys) -> None:
    (tmp_path / "README.md").write_text("# Hi\n\n[Self](#hi)\n", encoding="utf-8")
    exit_code = main([str(tmp_path), "--internal-only"])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "1 ok, 0 redirects, 0 broken" in captured.out


def test_cli_strict_redirects_fails(tmp_path: Path, capsys) -> None:
    readme = tmp_path / "README.md"
    readme.write_text("[Moved](https://github.com/old/repo)\n", encoding="utf-8")

    def fake_external(link, timeout=10.0):
        return CheckResult(
            link=link,
            status=LinkStatus.REDIRECT,
            status_code=301,
            final_url="https://github.com/new/repo",
            message="Permanent redirect (301) -> https://github.com/new/repo",
        )

    with patch("linkguard.checker.check_external_link", side_effect=fake_external):
        exit_code = main([str(tmp_path), "--strict-redirects", "--json"])

    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert exit_code == 1
    assert data["fixed_redirects"] == 0
    assert data["results"][0]["status"] == "redirect"
    assert data["results"][0]["final_url"] == "https://github.com/new/repo"


def test_cli_fix_redirects_rewrites_file(tmp_path: Path, capsys) -> None:
    readme = tmp_path / "README.md"
    readme.write_text("[Moved](https://github.com/old/repo)\n", encoding="utf-8")

    def fake_external(link, timeout=10.0):
        return CheckResult(
            link=link,
            status=LinkStatus.REDIRECT,
            status_code=301,
            final_url="https://github.com/new/repo",
            message="Permanent redirect (301) -> https://github.com/new/repo",
        )

    with patch("linkguard.checker.check_external_link", side_effect=fake_external):
        exit_code = main([str(tmp_path), "--fix-redirects", "--strict-redirects"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Fixed 1 redirected link(s)." in captured.out
    assert readme.read_text(encoding="utf-8") == "[Moved](https://github.com/new/repo)\n"


def test_cli_fix_redirects_rewrites_entity_encoded_destination(tmp_path: Path, capsys) -> None:
    readme = tmp_path / "README.md"
    readme.write_text('[Moved](https://example.org/old?a=1&amp;b=2 "Title")\n', encoding="utf-8")
    new_target = "https://example.org/new?a=1&b=2"

    def fake_external(link, timeout=10.0):
        assert link.target == "https://example.org/old?a=1&b=2"
        return CheckResult(
            link=link, status=LinkStatus.REDIRECT, status_code=301, final_url=new_target
        )

    with patch("linkguard.checker.check_external_link", side_effect=fake_external):
        exit_code = main([str(tmp_path), "--fix-redirects", "--strict-redirects"])

    assert exit_code == 0
    assert "Fixed 1 redirected link(s)." in capsys.readouterr().out
    assert readme.read_text(encoding="utf-8") == f'[Moved]({new_target} "Title")\n'


def test_cli_github_annotations(tmp_path: Path, capsys) -> None:
    readme = tmp_path / "README.md"
    readme.write_text("[Missing](./missing.md)\n", encoding="utf-8")

    exit_code = main([str(tmp_path), "--internal-only", "--github-annotations"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "::error file=" in captured.out
    assert "./missing.md" in captured.out


def test_cli_empty_scan_warns_and_passes_by_default(tmp_path: Path, capsys) -> None:
    exit_code = main([str(tmp_path), "--internal-only", "--github-annotations"])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "[WARNING]" in captured.out
    assert "No Markdown files found" in captured.out
    assert "::warning::" in captured.out


def test_cli_fail_on_empty_exits_1(tmp_path: Path, capsys) -> None:
    exit_code = main([str(tmp_path), "--fail-on-empty", "--github-annotations"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "[ERROR]" in captured.out
    assert "No Markdown files found" in captured.out
    assert "::error::" in captured.out


def test_cli_fail_on_empty_json(tmp_path: Path, capsys) -> None:
    exit_code = main([str(tmp_path), "--fail-on-empty", "--json"])
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert exit_code == 1
    assert data["warning"].startswith("No Markdown files found")


def test_cli_fail_on_empty_passes_when_files_found(tmp_path: Path, capsys) -> None:
    readme = tmp_path / "README.md"
    readme.write_text("[Guide](./guide.md)\n", encoding="utf-8")
    (tmp_path / "guide.md").write_text("# Guide\n", encoding="utf-8")
    exit_code = main([str(tmp_path), "--internal-only", "--fail-on-empty"])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "No Markdown files found" not in captured.out
