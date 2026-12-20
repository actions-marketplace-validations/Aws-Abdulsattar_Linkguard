"""Configuration loading from pyproject.toml."""

import math
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class LinkguardConfig:
    """Settings loaded from [tool.linkguard] in pyproject.toml."""

    internal_only: bool = False
    strict_redirects: bool = False
    fail_on_empty: bool = False
    timeout: float = 10.0
    ignore_urls: list[str] = field(default_factory=list)


def find_pyproject(start_path: Path) -> Path | None:
    """Locate the nearest pyproject.toml at or above start_path."""
    current = start_path.resolve()
    if current.is_file():
        current = current.parent

    for directory in (current, *current.parents):
        candidate = directory / "pyproject.toml"
        if candidate.is_file():
            return candidate
    return None


def _bool_setting(section: dict, key: str, source: Path) -> bool:
    value = section.get(key, False)
    if not isinstance(value, bool):
        raise ValueError(
            f"{source}: [tool.linkguard] {key} must be true or false (e.g. {key} = true), "
            f"got {value!r}"
        )
    return value


def _timeout_setting(section: dict, source: Path) -> float:
    value = section.get("timeout", 10.0)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"{source}: [tool.linkguard] timeout must be a number of seconds "
            f"(e.g. timeout = 10.0), got {value!r}"
        )
    timeout = float(value)
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError(
            f"{source}: [tool.linkguard] timeout must be a finite number greater than 0 "
            f"(e.g. timeout = 10.0), got {value!r}"
        )
    return timeout


def _ignore_urls_setting(section: dict, source: Path) -> list[str]:
    value = section.get("ignore_urls", [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(
            f"{source}: [tool.linkguard] ignore_urls must be a list of regex strings "
            f'(e.g. ignore_urls = ["^https://example\\\\.com"]), got {value!r}'
        )
    return list(value)


def load_config(start_path: Path) -> LinkguardConfig:
    """Load [tool.linkguard] from pyproject.toml if present.

    Raises ValueError with a user-facing message when the file cannot be
    parsed or a setting has the wrong type, instead of silently ignoring
    a configuration the user meant to apply.
    """
    pyproject_path = find_pyproject(start_path)
    if pyproject_path is None:
        return LinkguardConfig()

    try:
        with pyproject_path.open("rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(
            f"{pyproject_path}: invalid TOML (fix the syntax error and rerun): {exc}"
        ) from exc
    except OSError as exc:
        raise ValueError(f"{pyproject_path}: cannot read config: {exc}") from exc

    tool = data.get("tool", {})
    section = tool.get("linkguard", {}) if isinstance(tool, dict) else {}
    if not isinstance(section, dict):
        raise ValueError(f"{pyproject_path}: [tool.linkguard] must be a table")

    return LinkguardConfig(
        internal_only=_bool_setting(section, "internal_only", pyproject_path),
        strict_redirects=_bool_setting(section, "strict_redirects", pyproject_path),
        fail_on_empty=_bool_setting(section, "fail_on_empty", pyproject_path),
        timeout=_timeout_setting(section, pyproject_path),
        ignore_urls=_ignore_urls_setting(section, pyproject_path),
    )
