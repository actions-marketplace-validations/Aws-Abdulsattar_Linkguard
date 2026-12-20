"""Tests for pyproject.toml configuration loading."""

from pathlib import Path

import pytest

from linkguard.config import load_config


def test_load_config_defaults_when_missing(tmp_path: Path) -> None:
    cfg = load_config(tmp_path)
    assert cfg.internal_only is False
    assert cfg.strict_redirects is False
    assert cfg.fail_on_empty is False
    assert cfg.timeout == 10.0
    assert cfg.ignore_urls == []


def test_load_config_reads_tool_linkguard(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[tool.linkguard]\n"
        "internal_only = true\n"
        "strict_redirects = true\n"
        "fail_on_empty = true\n"
        "timeout = 5.5\n"
        'ignore_urls = ["localhost", "example\\\\.com"]\n',
        encoding="utf-8",
    )
    docs = tmp_path / "docs"
    docs.mkdir()

    cfg = load_config(docs)
    assert cfg.internal_only is True
    assert cfg.strict_redirects is True
    assert cfg.fail_on_empty is True
    assert cfg.timeout == 5.5
    assert cfg.ignore_urls == ["localhost", r"example\.com"]


def test_load_config_rejects_non_bool_fail_on_empty(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[tool.linkguard]\nfail_on_empty = "yes"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="fail_on_empty"):
        load_config(tmp_path)
