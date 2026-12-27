# Reproduce the path comparison

Local observations on 2026-12-27, macOS, synthetic data only. These are
behavior checks on two files. They say nothing about speed, prevalence or
accuracy across scanners. No findings were uploaded.

## Same input, different questions

From the project root, inspect the two primary paths with jq 1.7.1 (Apple
build) and compare them to the sorted manifest using standard shell tools.

```sh
export LC_ALL=C
for f in examples/subfolder.sarif examples/corrected.sarif; do
  jq -r '.runs[].results[].locations[0].physicalLocation.artifactLocation.uri' "$f" |
    sort | comm -12 - examples/tree.txt
done
```

The first intersection was empty. The second listed both files. For these
literal ASCII paths that is a sufficient membership check. This small script
leaves decoding, run isolation and prefix search to the user.

In a separate disposable Python environment with
[Microsoft sarif-tools 3.0.5](https://github.com/microsoft/sarif-tools/releases/tag/v3.0.5),
run the following commands.

```sh
sarif csv -o normal.csv examples/subfolder.sarif
sarif csv --autotrim -o trim.csv examples/subfolder.sarif
```

The two CSV Location values were `src/app.py` and `src/policy.py`.
With autotrim they were `app.py` and `policy.py`. Removing the shared
prefix is useful for display. This operation takes no repository manifest.

## Rootcheck results

Run each line independently. The first two deliberately return 1.

```sh
python -m sarif_rootcheck examples/subfolder.sarif examples/tree.txt --show-paths
python -m sarif_rootcheck examples/subfolder.sarif examples/twins.txt --json
python -m sarif_rootcheck examples/corrected.sarif examples/tree.txt
```

| Inputs | Exact matches | Observed result | Exit |
| --- | ---: | --- | ---: |
| Subfolder, tree | 0/2 | One candidate, `services/api/` | 1 |
| Subfolder, twins | 0/2 | Two candidates, no suggestion | 1 |
| Corrected, tree | 2/2 | Matched | 0 |

The [unit tests](../tests/test_analysis.py) also compare the search to
exhaustive enumeration on 127 nonempty subsets of a seven-path manifest
and ten pairs of target paths, for 1,270 comparisons. These are small
deterministic cases. The [Git integration test](../tests/test_git.py)
builds a temporary Git tree with punctuation, a space and Unicode.

The [landscape review](landscape.md) covers GitHub upload and Microsoft's
SARIF Multitool from their documentation. Neither was executed for this
comparison. The examples do not simulate GitHub's ingestion service.
