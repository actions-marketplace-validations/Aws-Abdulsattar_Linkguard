# Security Policy

## Supported versions

Only the latest release of linkguard receives security fixes.

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub's
[private vulnerability reporting](https://github.com/Aws-Abdulsattar/Linkguard/security/advisories/new)
instead of opening a public issue. You should receive a response
within a few days.

## Security notes for users

- The GitHub Action passes all inputs through environment variables,
  never interpolating them into shell scripts, and pins external
  actions to full commit SHAs.
- The Action runs the exact code from the tag or SHA you pinned.
- Linkguard only makes HTTP HEAD/GET requests to URLs found in your
  Markdown files (skip this with `--internal-only`). It sends a
  `linkguard-cli` User-Agent and no credentials.
- `--fix-redirects` rewrites files in your working tree; review the
  diff before committing, as with any automated edit.
