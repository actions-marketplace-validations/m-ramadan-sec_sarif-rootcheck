# Contributing

Start with a minimal synthetic report, a file list and the expected status.
Explain what the scanner emitted and which consumer should interpret it.
Never submit real findings, repository inventories, logs or credentials.
Use [private reporting](SECURITY.md) for vulnerabilities.

Use Python 3.11+ and Git. In a virtual environment, run

```sh
python -m pip install ruff==0.17.8 mypy==2.5.0
python -m unittest discover -s tests -v
ruff format --check sarif_rootcheck tests action_runner.py
ruff check sarif_rootcheck tests action_runner.py
mypy sarif_rootcheck tests action_runner.py
python -m pip install .
sarif-rootcheck examples/corrected.sarif examples/tree.txt --json
```

The tests use only the standard library. Git integration tests skip when Git is
unavailable. Ruff checks formatting and lint, mypy checks types, and
setuptools builds the distribution. None ships as a runtime dependency.

Keep changes small. Test both a positive case and a refusal case for any
new inference rule. Preserve default redaction and explain changes to the
JSON contract or exit codes. Update the changelog and documentation with
the same patch. Submit only material you can contribute under the MIT license.
