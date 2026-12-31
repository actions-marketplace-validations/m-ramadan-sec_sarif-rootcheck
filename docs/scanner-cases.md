# How the scan root changes the reported path

We generated SARIF with three real tools on December 31, 2026. The fixture is synthetic. Two harmless Python files print a fixed marker. The comparison manifest is relative to the root of [demo](../cases/demo), just as if that directory were the checkout. Each file produces one location.

| Generator | Nested run | Root run | URI base ID |
|---|---|---|---|
| Semgrep OSS 1.190.0 on macOS | 0/2 matched | 2/2 matched | `%SRCROOT%` |
| Trivy 0.77.0 on macOS | 0/2 matched | 2/2 matched | `ROOTPATH` |
| CodeQL 2.27.7 on Ubuntu | 0/2 matched | 2/2 matched | `%SRCROOT%` |

All three nested runs produced `alpha.py` and `beta.py`. The same tools at the root produced `services/api/alpha.py` and `services/api/beta.py`. The first pair is correct relative to the nested source directory. It fails if interpreted directly against the checkout root. An uploader that resolves URI bases or accepts an explicit source root may behave differently. We tested path matching, not GitHub ingestion or vulnerability detection.

## Reproduce the measurements

Run `bash cases/reproduce.sh` from this repository with Python 3.11+, Semgrep and Trivy on PATH. The script works only on the supplied fixture and removes temporary reports. Semgrep uses a local print pattern. Trivy uses its secret scanner with a marker rule and no real credentials. Both tools run once inside `services/api` and once inside `demo`.

For CodeQL, see the [successful run](https://github.com/m-ramadan-sec/sarif-rootcheck/actions/runs/53020100763) and [manual workflow](../.github/workflows/paths.yml). The workflow verifies the bundle checksum, creates two Python databases with different source roots and uses a query that selects the print calls. The earlier module-name query yielded zero locations and was excluded. No reports were uploaded to code scanning.

## Correct the source first

- **Semgrep**. Check the workflow step's `working-directory`. Run at checkout root with the intended include and exclude filters.
- **Trivy**. Check both the working directory and filesystem target. In this example `trivy fs .` run at the fixture root keeps the prefix. Review exclusions before changing scope.
- **CodeQL**. Use the checkout root for [database create --source-root](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/prepare-code-for-analysis), then rebuild and regenerate the report.

Rerun Rootcheck against the exact scanned revision. Its hints use the driver name as a clue. They cannot recover how a scanner was invoked or prove the cause of a mismatch. The rules for writing a corrected copy are stricter than the checks for displaying a candidate.
