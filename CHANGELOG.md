# Changelog

All notable changes to linkguard are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `--fail-on-empty` flag, `fail_on_empty` config setting, and `fail-on-empty`
  GitHub Action input to fail CI when no Markdown files are found.
- Extract `href` values from HTML `<a href="...">` and `<a href='...'>`
  tags (skipping code spans, fenced blocks, and ignored URI schemes) so
  internal paths, `#anchors`, and external URLs are checked like Markdown
  links.

### Changed

- Expanded `CONTRIBUTING.md` into a full contributor guide.
- Documentation and Question issue templates.

## [0.3.0] - 2026-12-19

### Fixed

- Scanning a root whose path contains `build`, `dist`, or
  `node_modules` no longer silently checks nothing.
- Percent-encoded internal paths and anchors resolve correctly.
- Underscores in headings keep their GitHub anchor form.
- `--fix-redirects` no longer counts links it did not rewrite.
- Explicit anchors (`{#custom-id}`, HTML `id=`/`name=`, footnote
  `#fn:` anchors) are recognised.

### Changed

- GitHub Action inputs are passed through the environment instead of
  being interpolated into the shell script, external actions are
  pinned to full commit SHAs, and the Action runs the exact code from
  its own checkout instead of the latest PyPI release.
- Invalid `--ignore-url` regexes, invalid timeouts, and malformed
  `pyproject.toml` config now fail with a clear error and exit code 2
  instead of a traceback. A scan finding no Markdown files passes with
  an explicit warning (JSON: `files_scanned` and `warning`) instead of
  looking like a checked-and-clean scan.
- GitHub Actions annotations escape document-controlled values.

### Added

- `fix-redirects` input for the GitHub Action.
- Automated tests for the Action itself, plus real-repository testing
  notes in `docs/real-repository-testing.md`.
- Dependabot configuration for GitHub Actions and dev dependencies.
- pre-commit hook definition.

## [0.2.0] - 2026-12-18

### Added

- `--fix-redirects` to rewrite permanent redirects in place.
- `[tool.linkguard]` configuration in `pyproject.toml`.
- GitHub Actions PR annotations.

## [0.1.0] - 2026-12-18

### Added

- Initial release: internal link and heading-anchor checks, permanent
  redirect (301/308) detection, `--internal-only`,
  `--strict-redirects`, `--ignore-url`, `--json`, and the composite
  GitHub Action.
