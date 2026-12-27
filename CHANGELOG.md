# Changelog

## Unreleased

- Read a trusted checkout's file list directly with `--git ROOT`, optionally selecting a full local commit or tree ID with `--rev`.
- Add a synthetic report to demonstrate missing package paths against this checkout.

## 0.1.0 — 2026-12-27

- Check primary relative SARIF 2.1.0 locations against newline or NUL-delimited file lists.
- Suggest a unique missing directory only when every distinct path in a run supports it and at least two paths contribute.
- Report ambiguity, mixed paths, unsupported locations and insufficient evidence separately.
- Provide redacted text and JSON output with explicit exit codes for CI.
