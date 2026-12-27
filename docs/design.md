# How the check works

The CLI in `sarif_rootcheck/__main__.py` reads two bounded UTF-8 inputs, rejects
duplicate JSON keys, and renders plain text or JSON. The plain manifest format
accepts LF and CRLF. A NUL manifest must end in NUL. Use Git's binary output
for real trees so a newline in a filename cannot be mistaken for two entries.

With `--git ROOT`, `git_tree.py` obtains the same NUL-delimited manifest
using `git ls-tree`. It selects the checkout's explicit `.git` entry so a
missing checkout cannot silently select an ancestor. It accepts HEAD or a
full 40 or 64 digit hexadecimal object ID, runs without a shell, discards
Git diagnostics and disables transports, prompts and lazy fetches. Git
gets a 30-second time limit and the same 16 MiB output limit as a supplied
manifest. A failed listing discards all output. No report field is passed
to Git. The comparison and JSON format are identical in both modes.

`analysis.py` visits each run separately. It examines only the first location
of each result. It requires an explicit results array. A missing primary URI
counts as unsupported. Fields outside this subset, including invocation
success, messages, rules and secondary locations, are outside the check.
Structural errors in the containers examined cause exit 2.

`paths.py` decodes each URI once as UTF-8, accepts one leading `./` and compares
literal Unicode strings, including case. It rejects schemes, absolute paths,
backslashes, empty components, dot segments, nonprinting characters, encoded
separators, malformed escapes and raw query or fragment markers. A manifest
path is already decoded. No URI opens a file. A base ID is counted and the
URI is tested as if relative to the repository root. Other consumers may
resolve bases differently.

## Decision order per run

| Status | Condition |
| --- | --- |
| empty | No results. There is no path evidence. |
| unsupported | At least one primary path cannot be checked. |
| matched | Every path appears in the manifest. |
| mixed | Some paths already match, or multiple base contexts occur among misses. |
| insufficient | Fewer than two distinct paths remain. |
| unresolved | No directory covers all paths. |
| candidate | Exactly one directory covers all paths. |
| ambiguous | Multiple directories cover all paths. |

Only the last three states perform inference. The manifest is indexed by
basename and by full path. Pick the reported path whose basename has the
fewest entries. Any working prefix must map that path to one of those
entries. Strip the exact suffix at a slash boundary, then check every other
path under the resulting prefix by set membership. This examines every
possible nonempty prefix without a vote or a confidence score. Repeated
results count toward the summary but never provide extra votes.

Index space is linear in manifest text. For P distinct paths and A anchor
entries, sorting costs O(P log P) comparisons and testing costs at most
A × P lookups, plus the cost of building and hashing the strings. A shared
64 million character budget accounts for inspected anchor entries and
trial paths across runs. The CLI caps each input at 16 MiB, runs at 1,000,
manifest delimiters at 300,000 and decoded paths at 4,096 characters.
Encoded URIs over 12,288 characters are unsupported. JSON is parsed in
memory. Use process limits for untrusted inputs.

## Reading the evidence

`--json` emits one object with `schema` set to 1 and a `runs` array. Each run
has zero-based `run`, result counts (`results`, `matched`, `missing`,
`unsupported`, `with_base_id`), `distinct_paths` for supported paths, `status`,
`candidate_count`, `prefix` and up to five `examples`. Each example gives a
zero-based `result` and a `reason`. With `--show-paths`, a missing example
also has a decoded `path`, and a unique candidate has a trailing-slash prefix.
A count of zero can mean inference was skipped. Consult the status.

A generated file may legitimately be absent. A symlink or submodule entry
can match a name without proving a usable source location. An incomplete
manifest can hide competing directories. Check both the scanned revision and
the producer configuration before acting on a suggestion.
