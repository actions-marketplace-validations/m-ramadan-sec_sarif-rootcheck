# <img src="assets/badge.png" width="40" alt=""> SARIF Rootcheck

[Website](https://sarif.moramadan.com/) · [العربية](https://sarif.moramadan.com/ar/) · [Release v0.3.0](https://github.com/m-ramadan-sec/sarif-rootcheck/releases/tag/v0.3.0) · [GitHub Marketplace](https://github.com/marketplace/actions/sarif-rootcheck)

Check whether SARIF findings point to files in the commit you plan to upload
them against. When a monorepo scan drops a directory prefix, find out whether
one directory explains every missing path.

A scan inside `services/api` reports `src/app.py`. Both API and web services
have that file. Only the API also has `src/policy.py`. Together the two paths
suggest a directory worth checking. If both services have both files,
sarif-rootcheck reports the ambiguity and leaves the decision to you.

Use the [GitHub Action](#github-action) to stop a bad upload or
[write a verified copy](#safe-auto-fix) after reviewing the scan directory.
Checking alone never modifies a report.

[Reproduce the Semgrep, Trivy and CodeQL path cases](docs/scanner-cases.md). For mismatches the CLI and Action print a source hint. JSON includes `source_hint` per run.

## Try it

Use Python 3.11 or newer. From a clone, the module runs offline with no
installation or third-party runtime packages.

```sh
git clone https://github.com/m-ramadan-sec/sarif-rootcheck.git
cd sarif-rootcheck
python -m sarif_rootcheck examples/subfolder.sarif examples/tree.txt --show-paths
```

This example **exits 1** because the original locations are missing.

```text
run 0  candidate  |  0/2 matched  2 missing  0 unsupported
  1 possible prefix for 2 distinct paths
  Prefix: "services/api/"
  result 0  missing "src/app.py"
  result 1  missing "src/policy.py"
  Verify the scan directory and regenerate with repository-relative paths.
```

Replace `tree.txt` with `twins.txt` to see two possible directories.
To check the corrected example and get exit 0, run

```sh
python -m sarif_rootcheck examples/corrected.sarif examples/tree.txt
```

## Safe Auto-Fix

Check the scanner's working directory first. The two files in the example
above both belong to `services/api/`. To approve that exact prefix and
write a new report, choose a filename that does not exist.

```sh
python -m sarif_rootcheck examples/subfolder.sarif examples/tree.txt --confirm-prefix services/api/ --fix-output reviewed.sarif
python -m sarif_rootcheck reviewed.sarif examples/tree.txt
```

The first command updates two primary URIs in the copy. The second reports
`2/2 matched`. The original file stays unchanged. Use the same options with
`--git .` for a local checkout.

- A missing path must have a single shared prefix supported by at least two
  distinct files per affected run. Confirmation cannot override ambiguity.
- One unsafe run blocks the whole operation. Indexed, base-relative and
  linked locations in affected results need manual review.
- Rootcheck checks the serialized copy again before creating the destination.
  It never replaces an existing entry. Choose a private directory on a
  filesystem supporting hard links.
- A clean report produces an unchanged copy. Treat every copy as sensitive.
  Review it before upload. See [repair limits](docs/design.md#repair-contract).

## GitHub Action

The composite action needs Bash, Git and Python 3.11+ on PATH. It uses the
code bundled at the selected ref without installing packages. Add this step
after checkout and report generation in a trusted job.

```yaml
- name: Check report paths before upload
  uses: m-ramadan-sec/sarif-rootcheck@v0.3.0
  with:
    report: results.sarif
```

Missing or unsupported paths fail the step. For a known scan directory,
use the following step instead. Keep the prefix in reviewed workflow
configuration and consume `steps.rootcheck.outputs.fixed-report` on success.

```yaml
- name: Verify a corrected copy
  id: rootcheck
  uses: m-ramadan-sec/sarif-rootcheck@v0.3.0
  with:
    report: results.sarif
    confirm-prefix: services/api/
```

The action never uploads results. See the [runnable workflow and outputs](docs/action.md)
for a complete synthetic example and the [security guide](SECURITY.md) for
permissions and pinning.

[Reproduce the Semgrep, Trivy and CodeQL path cases](docs/scanner-cases.md). For mismatches the CLI and Action print a source hint. JSON includes `source_hint` per run.

## Try it against this checkout

With Git installed, run this synthetic example at the root of this clone.

```sh
python -m sarif_rootcheck examples/checkout.sarif --git . --show-paths
```

The example reports `analysis.py` and `paths.py` without their package
directory. Expect exit 1 and a single suggested prefix, `sarif_rootcheck/`.
No scanner or upload is involved.

## Check your own report

Install the command from a trusted clone with `python -m pip install .` in a
virtual environment. Building may download setuptools. For a trusted local
checkout, run this from the root or any subdirectory when you scanned the current commit.

```sh
sarif-rootcheck report.sarif
```

The CLI starts at the current directory and finds the nearest checkout. It never selects a repository from report contents.

Use `--git /path/to/checkout` to select another repository. Git mode reads
HEAD by default, ignoring staged, modified and untracked files. To check a
different snapshot, add `--rev` followed by a full local commit or tree ID.
Branch names, short IDs and revision expressions are rejected. A missing
revision or unavailable Git returns exit 2. Use the exact revision scanned.

### Using a separate manifest

For an untrusted checkout, supply an exported file list from a trusted source.
You can also pipe a manifest from Git in a binary-safe shell such as Bash.

```bash
set -o pipefail
git ls-tree -rz --full-tree --name-only HEAD | sarif-rootcheck report.sarif - --null --json
```

Run this step before uploading. Keep the upload conditional on success.
For Windows shells that convert native output to text, use Git Bash or
supply a plain UTF-8 list like [tree.txt](examples/tree.txt). One input may
be `-` for stdin. The manifest contains literal paths, one per line by default.
Use `--null` for NUL-terminated entries from [Git](https://git-scm.com/docs/git-ls-tree).

| Exit | Meaning | Next step |
| --- | --- | --- |
| 0 | Every run matched or was empty after any requested repair | Check scanner success separately. |
| 1 | Missing or unsupported primary location, or repair refused | Inspect the zero-based run and result numbers. Verify the checkout, working directory and output configuration. Regenerate and check again. |
| 2 | Invalid input, usage, resource limit or write failure | Check the file format and size. |

By default the output omits paths, messages, rule IDs and source text.
Use `--show-paths` locally to reveal a unique prefix and up to five problem
examples per run. Treat those values as untrusted. JSON schema 1 returns
`runs` with the same counts and statuses. A hidden prefix is `null`.

## Boundaries

- The check models [GitHub's repository-relative interpretation](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) of **relative** primary URIs. It counts base IDs without resolving them.
- Only inline SARIF 2.1.0 `results[].locations[0].physicalLocation.artifactLocation.uri` is checked. Absolute URIs, parent traversal, index-only references and missing primary paths need review.
- Path membership cannot establish intent, detect a wrong file that already exists, verify line numbers, follow symlinks, validate the full SARIF schema or predict upload success.
- The original report stays unchanged. The command never follows a reported path. Checkout mode invokes Git, with network transports disabled. Manifest mode needs no Git installation.

See [the design](docs/design.md), [evidence and alternatives](docs/landscape.md)
and [reproducible comparison](docs/comparison.md).

Maintained by [Mohamed Ramadan](https://www.moramadan.com/) ([m-ramadan-sec](https://github.com/m-ramadan-sec)).

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md)
