# Run Rootcheck on GitHub Actions

The [published action demo](../.github/workflows/demo.yml) uses the
synthetic checkout report in this repository. On a fork with Actions
enabled, open **Actions → Demo the published action → Run workflow**.
The job checks the two corrected URIs against an independently constructed
expected document, verifies that the original is unchanged and checks the
new copy again. It does not publish any reports.

## Use in another repository

Check out the exact revision your scanner used. Put Python 3.11+ on PATH
with `actions/setup-python` if necessary. Bash and Git are required. Use a
trusted runner and checkout. The action uses only the local tree and bundled
Python code. It needs no token or write permission. Use `contents: read` for
checkout and disable persisted credentials. Pin the action to a reviewed
commit for production. The demo uses a release tag to test its resolution.

After your scanner creates `results.sarif`, add this step to the same job.

```yaml
- name: Gate SARIF upload
  id: rootcheck
  uses: m-ramadan-sec/sarif-rootcheck@v0.3.0
  with:
    report: results.sarif
```

Keep the default success condition on later upload steps. Do not override
failure with `continue-on-error` or an unconditional upload. If the check
blocks, inspect the run and result indices locally with `--show-paths`.
Verify the scanner's working directory and the analyzed revision.

| Input | Meaning |
| --- | --- |
| `report` | Required file relative to the workspace. Parent segments, absolute paths and links escaping the workspace are rejected. |
| `revision` | Defaults to HEAD. A full local commit or tree ID selects another snapshot. Ensure checkout has fetched it. |
| `confirm-prefix` | Omit to check only. Set a reviewed literal directory such as `services/api/` to request a separate verified copy. |

| Output | Meaning |
| --- | --- |
| `status` | `matched` for clean or empty runs, `fixed` after editing, `blocked` for a path mismatch or refusal, `error` for input or storage errors. |
| `changed` | Number of primary URI fields updated. Repeated findings count separately. |
| `fixed-report` | Absolute path in runner temp after a successful copy request, including a clean copy. Otherwise empty. |

In copy mode, pass the output to a later step in the same job using
`env`. Keep the file private. Check-only mode leaves this output empty.

```yaml
- name: Confirm the verified file is available
  shell: bash
  env:
    REPORT: ${{ steps.rootcheck.outputs.fixed-report }}
  run: test -s "$REPORT"
```

A successful check establishes path membership only. An empty report can
pass even if the scanner failed. Check the scanner exit status independently.
See [repair restrictions](design.md#repair-contract) and [security](../SECURITY.md).
