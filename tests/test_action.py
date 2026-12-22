"""Static safety tests for action.yml and the CI workflows.

The live behaviour is covered by .github/workflows/test-action.yml;
these tests guard the properties that must never regress in review:
no input interpolation into shell scripts, and external actions pinned
to full commit SHAs.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTION = (ROOT / "action.yml").read_text(encoding="utf-8")
WORKFLOWS = {
    path.name: path.read_text(encoding="utf-8")
    for path in (ROOT / ".github" / "workflows").glob("*.yml")
}


def test_action_inputs_are_not_interpolated_into_shell() -> None:
    run_blocks = re.findall(r"run: \|\n((?:[ ]{8,}.*\n?)+)", ACTION)
    assert run_blocks, "expected a run block in action.yml"
    for block in run_blocks:
        assert "${{" not in block
    # Inputs reach the script through the environment instead.
    for name in (
        "INPUT_PATH",
        "INPUT_INTERNAL_ONLY",
        "INPUT_STRICT_REDIRECTS",
        "INPUT_FAIL_ON_EMPTY",
        "INPUT_FIX_REDIRECTS",
        "INPUT_IGNORE_URL",
        "INPUT_TIMEOUT",
    ):
        assert f"{name}: ${{{{ inputs." in ACTION


def test_action_runs_exact_checkout_code() -> None:
    assert 'uvx --from "$GITHUB_ACTION_PATH" linkguard' in ACTION
    assert "uvx linkguard-cli" not in ACTION


def test_external_actions_are_sha_pinned() -> None:
    uses_lines = re.findall(r"uses:\s*(\S+)", ACTION + "\n".join(WORKFLOWS.values()))
    external = [u for u in uses_lines if not u.startswith("./")]
    assert external, "expected external action references"
    for ref in external:
        assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", ref), ref


def test_action_test_workflow_covers_clean_and_broken_fixtures() -> None:
    workflow = WORKFLOWS["test-action.yml"]
    assert "tests/fixtures/action docs" in workflow
    assert "tests/fixtures/action-broken" in workflow
    assert "continue-on-error: true" in workflow


def test_dependabot_keeps_pins_current() -> None:
    dependabot = (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    assert 'package-ecosystem: "github-actions"' in dependabot


def test_action_invalid_inputs_fail_before_cli(tmp_path) -> None:
    import os
    import subprocess
    import sys
    import textwrap

    shell = textwrap.dedent(ACTION.split("      run: |\n", 1)[1])
    # Use the real validation script but replace the CLI launcher with a marker.
    shell = shell.replace("uv run --no-project python -", f'"{sys.executable}" -')
    shell = shell.replace(
        'uvx --from "$GITHUB_ACTION_PATH" linkguard "${args[@]}"', 'echo "CLI reached"'
    )
    env = {
        **os.environ,
        "INPUT_PATH": str(tmp_path),
        "INPUT_TIMEOUT": "10",
        "INPUT_IGNORE_URL": "",
        "INPUT_INTERNAL_ONLY": "false",
        "INPUT_STRICT_REDIRECTS": "false",
        "INPUT_FAIL_ON_EMPTY": "false",
        "INPUT_FIX_REDIRECTS": "false",
    }
    for key, value in (
        ("INPUT_TIMEOUT", "abc"),
        ("INPUT_TIMEOUT", "0"),
        ("INPUT_TIMEOUT", "-5"),
        ("INPUT_TIMEOUT", "nan"),
        ("INPUT_PATH", str(tmp_path / "missing")),
        ("INPUT_IGNORE_URL", "["),
    ):
        result = subprocess.run(
            ["bash", "-c", shell],
            cwd=tmp_path,
            env={**env, key: value},
            capture_output=True,
            text=True,
        )
        assert result.returncode == 2
        assert "::error::" in result.stderr
        assert key.removeprefix("INPUT_").lower().replace("_", "-") in result.stderr
        assert value in result.stderr
        assert "CLI reached" not in result.stdout

    result = subprocess.run(
        ["bash", "-c", shell],
        cwd=tmp_path,
        env={**env, "INPUT_PATH": "", "INPUT_TIMEOUT": ""},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "CLI reached" in result.stdout
