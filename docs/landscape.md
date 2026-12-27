# When a scan starts below the repository root

Research snapshot, 2026-12-27. We looked for SARIF path failures, monorepo
uploads, validation, rebasing and path trimming in public issues, discussions,
project manuals and repositories. This is a targeted review. Issue counts and
stars cannot tell us the number of affected teams or their willingness to adopt a tool.

## Evidence

[GitHub's ingestion documentation](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support)
describes relative paths from the repository root, conversion of absolute URIs
and the need for stable paths across runs. Changing a path can close an old
alert and create another. A syntactically valid relative path can still point
at a missing file or a different copy of the same filename.

| Reported | Public record | What someone observed |
| --- | --- | --- |
| 2022-07-20 | [codeql-action #1147](https://github.com/github/codeql-action/issues/1147) | A package scan emitted paths relative to the package. |
| 2024-03-28 | [codeql-action #2215](https://github.com/github/codeql-action/issues/2215) | Android Lint base IDs and the repository view did not line up. |
| 2025-05-23 | [codeql-action #2904](https://github.com/github/codeql-action/issues/2904) | A Trivy subfolder scan produced short paths and parent references. |
| 2026-07-01 | [SARIF Viewer #644](https://github.com/microsoft/sarif-vscode-extension/issues/644) | A VS Code user reported repeated manual root remapping. |

All four were open at review. These are reports across versions and consumers,
not independent reproductions. The [community discussion of empty uploads](https://github.com/orgs/community/discussions/118496)
also illustrates a separate alert lifecycle problem. A path check cannot
determine whether a scan ran completely or an alert should close.

## Alternatives and project health

Stars and release dates below came from the public GitHub repository and
release APIs on the review date. All were unarchived. Stars indicate attention
only. The action version excludes CodeQL bundle releases.

| Option | Stars | Release observed | When to use it |
| --- | ---: | --- | --- |
| [github/codeql-action](https://github.com/github/codeql-action/blob/main/upload-sarif/action.yml) | 1,697 | [v4.39.7](https://github.com/github/codeql-action/releases/tag/v4.39.7), 2026-12-14 | Upload and fingerprint findings. The checkout path helps with absolute URIs. |
| [Microsoft SARIF SDK](https://github.com/microsoft/sarif-sdk/blob/main/docs/multitool-usage.md) | 229 | [v5.8.0](https://github.com/microsoft/sarif-sdk/releases/tag/v5.8.0), 2026-10-14 | Validate interchange rules or rebase URIs with a known base. See [GH1005 and GH1006](https://github.com/microsoft/sarif-sdk/blob/main/docs/ValidationRules.md). |
| [Microsoft sarif-tools](https://github.com/microsoft/sarif-tools) | 162 | [v3.0.5](https://github.com/microsoft/sarif-tools/releases/tag/v3.0.5), 2025-07-17 | Export findings to CSV, trim a common prefix or compare reports. Its latest release was older, with repository pushes in October 2026. |
| [jq](https://github.com/jqlang/jq) and Git | 36,558 | [jq 1.8.2](https://github.com/jqlang/jq/releases/tag/jq-1.8.2), 2026-06-20 | A good fit for one producer with a known layout. A team can script both membership checks and inference. |

## Decision

We did not find a documented command in those workflows that asks which
single directory, if any, would make every distinct relative primary location
in a run match a supplied commit tree. That is a smaller question than SARIF
validation. It can be answered before upload, even on a machine with only an
exported path list and a report.

The useful output is often a refusal. Two services can both contain
`src/app.py`. Another distinct file may disambiguate them. A hundred
findings in the same file supply no additional evidence. Even a unique fit
does not establish intent. Verify the working directory and regenerate the
report at the source. Parent references like the ones in #2904 need separate
review. We deliberately avoid following them or rewriting any findings.
