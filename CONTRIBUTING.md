# Contributing to Linkguard

Thanks for your interest in contributing to Linkguard! Linkguard checks
Markdown documentation for broken internal links, missing `#heading`
anchors, and permanent redirects (301/308) — the kind left behind when a
GitHub username or repository is renamed — and can rewrite redirected
links for you. It is a small, zero-dependency Python CLI that also ships
as a composite GitHub Action and a pre-commit hook.

Contributions of all sizes are welcome, from a typo fix to a new check.
This guide explains how to get set up, what we expect from changes, and
how to get them merged.

## Table of Contents

- [Ways to Contribute](#ways-to-contribute)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Project Guidelines](#project-guidelines)
- [Code Quality and Testing](#code-quality-and-testing)
- [Submitting Changes](#submitting-changes)
- [Pull Request Guidelines](#pull-request-guidelines)
- [Reporting Bugs](#reporting-bugs)
- [Suggesting Features](#suggesting-features)
- [Security Issues](#security-issues)
- [Community](#community)

## Ways to Contribute

You do not need to write code to help:

- **Report bugs.** False positives and false negatives are the most
  valuable reports we get. A minimal Markdown snippet that reproduces
  the problem is gold.
- **Suggest features.** A new check, option, or integration, with the
  documentation situation it would solve.
- **Improve documentation.** The README, this guide, and the notes in
  `docs/` can always be clearer. Documentation pull requests are
  reviewed just like code.
- **Test on real repositories.** Run Linkguard against a docs-heavy
  project and tell us what it finds — see
  [docs/real-repository-testing.md](docs/real-repository-testing.md)
  for how we do it and what we already know.
- **Fix bugs and add features.** Look for issues labelled
  `good first issue` if you are new to the codebase.
- **Review pull requests.** A second pair of eyes on correctness and
  false-positive risk is always appreciated.

## Getting Started

1. **Check existing issues first.** Someone may already be working on
   the same thing, or the behaviour may be a known, documented
   limitation.
2. **For anything non-trivial, open an issue before writing code.**
   A short discussion up front saves rework later, especially for new
   checks or changes to exit codes and output formats, which other
   people's CI depends on.
3. **Small fixes can go straight to a pull request.** Typos, broken
   links in our own docs (yes, Linkguard checks itself), and obvious
   one-line bugs do not need an issue first.

New to the codebase? The layout is deliberately small:

| Path | What lives there |
| --- | --- |
| `src/linkguard/parser.py` | Extracts links and heading anchors from Markdown |
| `src/linkguard/checker.py` | Decides whether each link is ok, broken, redirected, or skipped |
| `src/linkguard/cli.py` | Command-line interface, output formats, exit codes |
| `src/linkguard/config.py` | `[tool.linkguard]` configuration from `pyproject.toml` |
| `src/linkguard/fixer.py` | Rewrites redirected links in place (`--fix-redirects`) |
| `src/linkguard/models.py` | Shared data types (`Link`, `CheckResult`, `LinkStatus`) |
| `action.yml` | The composite GitHub Action |
| `tests/` | The test suite, including Action integration tests |

## Development Setup

You need Python 3.11 or newer and
[uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone https://github.com/Aws-Abdulsattar/Linkguard.git
cd Linkguard
uv sync --locked
```

That creates a virtual environment with the development dependencies
(pytest and ruff). Linkguard itself has **zero runtime dependencies**,
and we intend to keep it that way.

Useful commands while developing:

```bash
uv run linkguard --help          # the CLI you are working on
uv run linkguard docs/ --internal-only
uv run pytest                    # test suite
uv run ruff check .              # lint
uv run ruff format .             # format
```

Working on the GitHub Action? `action.yml` runs the CLI from its own
checkout, and `.github/workflows/test-action.yml` exercises it exactly
as a user would, including a fixture path containing spaces. The static
guards in `tests/test_action.py` (no input interpolation into shell
scripts, external actions pinned to full commit SHAs) run as part of
the normal test suite.

## Project Guidelines

A few principles shape every change:

- **Zero runtime dependencies.** The standard library only. If a
  feature seems to need a dependency, open an issue to discuss it
  first.
- **False positives are worse than false negatives.** Linkguard runs
  in other people's CI. A check that cries wolf gets the tool removed,
  so when in doubt, skip rather than flag — and document the
  limitation.
- **Exit codes are an API.** `0` clean (an empty scan passes with an
  explicit warning), `1` broken links or unfixed redirects in strict
  mode, `2` usage or configuration errors. Do not change these
  casually; discuss first.
- **Never interpolate untrusted input into shell scripts.** Action
  inputs go through environment variables, and document-controlled
  values in GitHub Actions annotations are escaped. Tests guard both
  properties; keep them green.
- **Pin external actions to full commit SHAs** in workflows, with the
  version in a trailing comment. Dependabot proposes updates.
- **Keep the surface small.** One idea per flag, one behaviour per
  check. Prefer a documented `--ignore-url` workaround over a
  special-case option for a single site generator.

## Code Quality and Testing

Before opening a pull request, make sure all of these pass:

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run linkguard . --internal-only --ignore-url "tests/fixtures/action-broken"
```

That last command is Linkguard checking its own documentation — the
`action-broken` fixture is intentionally broken, hence the ignore
pattern. CI runs the same checks on Python 3.11, 3.12, and 3.13, plus
the Action integration jobs.

Testing expectations:

- **Every bug fix comes with a regression test** that fails without
  the fix. For parser and checker changes, a minimal Markdown snippet
  in the test is usually enough.
- **New behaviour needs tests for the unhappy path too**: invalid
  input, malformed config, empty scans. Clear errors with exit code 2
  beat tracebacks.
- **Tests must not need the network.** External-link behaviour is
  tested with local fixtures and mocks, not live URLs.
- Match the style of the surrounding code. Ruff enforces formatting;
  if `ruff format` changes your code, that is the style.

## Submitting Changes

**Claim an issue before you start.** Comment on the issue you would
like to work on and wait to be assigned before opening a pull request.
This avoids two people building the same thing. If an issue is
already assigned, pick another one or ask whether help is wanted.

1. Fork the repository and create a branch from `main`. A descriptive
   name helps: `fix/anchor-underscores`, `feat/reference-links`,
   `docs/contributing`.
2. Make your change in small, focused commits. One logical change per
   commit, with a message that explains *why*, not just *what*.
3. Add or update tests, and update the documentation if behaviour
   changed.
4. Add a line to `CHANGELOG.md` under **Unreleased**, in the
   appropriate section (Added, Changed, Fixed).
5. Run the full check list from
   [Code Quality and Testing](#code-quality-and-testing).
6. Push your branch and open a pull request against `main`.

## Pull Request Guidelines

The pull request template asks for three things; please fill it in:

- **What does this change?** One or two sentences, linking the issue
  it fixes (`Fixes #123`) if there is one.
- **Why?** The problem it solves, or the false positive/negative it
  removes.
- **Checklist:** tests, ruff, docs self-check, changelog.

Beyond the template:

- **Keep pull requests focused.** One fix or one feature per PR.
  Unrelated cleanups belong in their own PR, where they can be
  reviewed on their merits.
- **Show the before and after** for behaviour changes: the Markdown
  input and Linkguard's output on each side. This is the fastest way
  to convince a reviewer.
- **Expect questions about false positives.** "What valid document
  could this flag?" is a standard review question here, not a
  rejection.
- **CI must be green** before merge, including the Action fixture
  jobs. If a check fails for a reason unrelated to your change, say so
  in the PR and we will look together.
- Maintainers may ask for changes or suggest a smaller scope. That is
  about keeping the tool trustworthy, not about your contribution
  being unwelcome.

## Reporting Bugs

Use the **Bug report** issue template. The most helpful reports
include:

- What Linkguard reported, and what you expected instead.
- A **minimal Markdown snippet** that reproduces it, including any
  linked files or headings involved.
- The exact command you ran, or your Action inputs.
- Your Linkguard version (`linkguard --version`, or the Action ref
  you pinned).
- The full output, if you have it.

False positives — valid links flagged as broken — and false negatives
— broken or redirected links that pass — are both bugs. If Linkguard
crashes with a traceback, that is always a bug; please include it.

Before reporting, it is worth checking the known limitations in
[docs/real-repository-testing.md](docs/real-repository-testing.md):
links to build-generated files, site-generator-specific anchors, and
reference-style links are documented there, along with the
`--ignore-url` workarounds.

## Suggesting Features

Use the **Feature request** issue template. Tell us:

- The documentation situation Linkguard does not handle today.
- What you would like it to do, ideally with a Markdown example.
- Workarounds you use now, such as `--ignore-url` patterns. These
  tell us how much the gap actually hurts.

Features are weighed against the project guidelines above: zero
dependencies, low false-positive risk, and a small surface. A feature
that only helps one site generator will likely be declined in favour
of documenting the ignore pattern, but the discussion is still useful
— it shows us where the edges are.

## Security Issues

**Do not open a public issue for security vulnerabilities.** Report
them privately through
[GitHub Security Advisories](https://github.com/Aws-Abdulsattar/Linkguard/security/advisories/new),
as described in [SECURITY.md](SECURITY.md).

This matters here more than in most tools: Linkguard parses
untrusted documents and runs in CI, so issues like shell injection
through Action inputs, annotation forgery through crafted link
targets, or unsafe redirect handling are exactly what we want to hear
about privately first.

## Community

Linkguard is a small project, and we would like it to stay a friendly
one:

- Be kind and specific. Critique code and ideas, not people.
- Assume good faith. Most disagreements are about trade-offs, and
  trade-offs can be discussed.
- Questions are welcome as issues. If the documentation did not answer
  your question, that is a documentation bug we would like to fix.
- Credit is given where it is due: contributors are named in release
  notes for the changes they shipped.

By contributing, you agree that your contributions will be licensed
under the project's [MIT License](LICENSE).

Thanks again for helping keep documentation links honest. 🛡️
