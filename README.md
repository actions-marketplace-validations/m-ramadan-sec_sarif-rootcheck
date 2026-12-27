# sarif-rootcheck

Check whether SARIF findings point to files in the commit you plan to upload
them against. When a monorepo scan drops a directory prefix, find out whether
one directory explains every missing path.

A scan inside `services/api` reports `src/app.py`. Both API and web services
have that file. Only the API also has `src/policy.py`. Together the two paths
suggest a directory worth checking. If both services have both files,
sarif-rootcheck reports the ambiguity and leaves the decision to you.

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

## Check your own report

Install the command from a trusted clone with `python -m pip install .` in a
virtual environment. Building may download setuptools. In the repository you
scanned, use a binary-safe shell such as Bash and the exact Git revision
analyzed. Here the scan was of HEAD.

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
| 0 | Every run matched or had an empty results array | Check scanner success separately. |
| 1 | At least one missing or unsupported primary location | Inspect the zero-based run and result numbers. Verify the checkout, working directory and output configuration. Regenerate and check again. |
| 2 | Invalid input, usage or resource limit | Check the file format and size. |

By default the output omits paths, messages, rule IDs and source text.
Use `--show-paths` locally to reveal a unique prefix and up to five problem
examples per run. Treat those values as untrusted. JSON schema 1 returns
`runs` with the same counts and statuses. A hidden prefix is `null`.

## Boundaries

- The check models [GitHub's repository-relative interpretation](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) of **relative** primary URIs. It counts base IDs without resolving them.
- Only inline SARIF 2.1.0 `results[].locations[0].physicalLocation.artifactLocation.uri` is checked. Absolute URIs, parent traversal, index-only references and missing primary paths need review.
- Path membership cannot establish intent, detect a wrong file that already exists, verify line numbers, follow symlinks, validate the full SARIF schema or predict upload success.
- Reports stay unchanged. The command reads the two supplied inputs and never opens a reported path, runs Git or contacts a service.

See [the design](docs/design.md), [evidence and alternatives](docs/landscape.md)
and [reproducible comparison](docs/comparison.md).

Maintained by [m-ramadan-sec](https://github.com/m-ramadan-sec).
[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md)
