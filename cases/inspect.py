"""Show only paths, driver and Rootcheck verdict from the public synthetic case."""

import json
import sys
from pathlib import Path

from sarif_rootcheck.__main__ import evaluate, manifest
from sarif_rootcheck.analysis import primary

tree = manifest("services/api/alpha.py\nservices/api/beta.py\n", False)
for name in sys.argv[1:]:
    source = Path(name).read_text(encoding="utf-8")
    checks, _ = evaluate(source, tree, show=True)
    for run, check in zip(json.loads(source)["runs"], checks, strict=True):
        print(
            Path(name).name, run["tool"]["driver"]["name"], check.status, check.matched
        )
        if not check.results:
            raise SystemExit("Expected a fixture location")
        for result in run["results"]:
            location = primary(result)
            print(json.dumps([location.get("uri"), location.get("uriBaseId")]))
