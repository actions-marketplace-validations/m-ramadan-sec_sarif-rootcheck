# Security

Report vulnerabilities privately through [GitHub Security Advisories](https://github.com/m-ramadan-sec/sarif-rootcheck/security/advisories/new).
Use a minimal synthetic reproduction. Include the release, Python version,
operating system, observed behavior and potential impact. Keep sensitive
data out of public issues and reports. Security fixes target the latest
release.

Run a trusted installation with explicit report and manifest inputs. Keep
the command and its Python environment outside untrusted checkouts. Use
an isolated CI job with minimal permissions, no secrets and resource limits.
Do not execute report values or interpolate them into shell commands.

Use `--git` only with a trusted Git executable, environment and local
checkout. Git can read repository configuration. For untrusted repositories
use a plain manifest exported in isolation. Git mode lists a local snapshot
without fetching missing objects. It excludes changes outside that snapshot.

The CLI reads the named inputs or stdin. It never follows paths inside the
report. Inputs can contain secrets. Keep them out of logs and artifacts.
Path disclosure requires `--show-paths`. Counts and result indices can still
reveal information. The parser loads JSON into memory, and file size limits
do not bound peak memory.

A match establishes only literal path membership in the supplied list.
Review the scanner exit status, revision, tree completeness and any base
IDs separately. A report producer can supply inaccurate locations.
