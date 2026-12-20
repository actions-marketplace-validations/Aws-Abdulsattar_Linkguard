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
