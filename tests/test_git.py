"""Run the documented Git pipeline with a synthetic tree, without any commit."""

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


@unittest.skipUnless(shutil.which("git"), "Git integration requires Git")
class GitTest(unittest.TestCase):
    def test_binary_manifest(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args: str) -> bytes:
                return subprocess.check_output(["git", *args], cwd=root, timeout=10)

            git("init", "-q")
            for name in ["a b", "b#c", "café"]:
                (root / name).touch()
            git("add", "--", ".")
            tree = git("write-tree").decode().strip()
            paths = git("ls-tree", "-rz", "--full-tree", "--name-only", tree)
            results = [
                {
                    "locations": [
                        {"physicalLocation": {"artifactLocation": {"uri": uri}}}
                    ]
                }
                for uri in ["a%20b", "b%23c", "caf%C3%A9"]
            ]
            report = root / "fixture.sarif"
            report.write_text(
                json.dumps({"version": "2.1.0", "runs": [{"results": results}]}),
                encoding="utf-8",
            )
            p = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "sarif_rootcheck",
                    str(report),
                    "-",
                    "--null",
                    "--json",
                ],
                input=paths,
                capture_output=True,
                check=True,
                timeout=10,
            )
            self.assertEqual(json.loads(p.stdout)["runs"][0]["matched"], 3)
