# Changelog

All notable changes to linkguard are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed

- Skip links in indented Markdown code and respect escaped link-label brackets, while retaining paragraph and list continuations (#79).
- Read complete angle-bracket destinations that contain parentheses and ignore parenthesised reference definitions (#81).
- Recognize `id` and `name` anchors on any HTML element so links to terms, spans, and other elements pass validation (#57).
- Skip destinations with a URI scheme (`vscode:`, `obsidian://`, `doi:`, ...) or a protocol-relative `//host` target instead of reporting them as broken file paths; relative/absolute paths and http(s) links are unchanged (#54).

## [0.5.0] - 2026-12-24

Thank you to the twelve contributors behind this release:
@pawanshrivas7, @rajvveer, @MarioZhang420, @Divyanshgupta2580,
@sandeshbagmare, @ganesk1298, @yehochanan1, @aditya0015raj,
@sultanofficial717, @Anand0295, @gravion-ux, and @jayantkjais.

### Fixed

- Rewrite redirected inline Markdown links whose destinations contain HTML entities (#71).
- Skip HTML comments (single-line and multi-line) when extracting links and reference definitions (#49).
- Decode HTML entities such as `&amp;` in link destinations before checking them, so the checked target matches the rendered link (#51).
- Accept GitHub line anchors (`#L10`, `#L10-L20`, `?plain=1#L5`) and `#user-content-<slug>` heading anchors when the target file exists, instead of reporting them broken (#59).

- Recognise setext headings (`Heading` underlined with `=` or `-`) when collecting anchors, so links to them are no longer reported broken (#29).
- Build heading anchors from link labels and omit images and badges, preserving surrounding spaces as hyphens (`Title [![CI](badge.svg)](ci-url)` → `#title-`) (#38).
- Accept `#top` anchors case-insensitively without a matching heading, while still checking that the target file exists (#37).
- Keep balanced parentheses in Markdown link and image targets, including both parts of a badge link (#36).
- Validate GitHub Action timeout, path and ignore-url inputs before running Linkguard, with escaped error annotations.
- Heading anchors now match GitHub's slug rules for punctuation between spaces: "Tools & Utilities" anchors as `#tools--utilities`, so valid links to such headings are no longer reported broken.

### Added

- Extract the outer link of a badge image inside a link (`[![alt](image)](target)`); both the image and the target are now checked.

- Check quoted `src` attributes on HTML `<img>` tags, including external URLs.
- Extract full, collapsed, and shortcut Markdown reference links and images, including case-insensitive labels and optional titles.

### Changed

- Improved exit-code-2 error messages in `cli.py` and `config.py` with example
  values and fix hints (nonexistent path, invalid timeout, invalid TOML, and
  wrong `[tool.linkguard]` setting types).

## [0.4.0] - 2026-12-20

The community release: every feature below was contributed by a
first-time external contributor. Thank you @briandicky09,
@dantebo3010, @Eljees, and @aaizaghafoor1-collab.

### Added

- Check Markdown HTTP and HTTPS autolinks such as `<https://example.com>`.
- `--fail-on-empty` flag, `fail_on_empty` config setting, and `fail-on-empty`
  GitHub Action input to fail CI when no Markdown files are found.
- Extract `href` values from HTML `<a href="...">` and `<a href='...'>`
  tags (skipping code spans, fenced blocks, and ignored URI schemes) so
  internal paths, `#anchors`, and external URLs are checked like Markdown
  links.

### Changed

- Expanded `CONTRIBUTING.md` into a full contributor guide.
- Documentation and Question issue templates.

### Fixed

- `--ignore-url` patterns now match source file paths on Windows by normalising them with `as_posix()` (#10).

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
