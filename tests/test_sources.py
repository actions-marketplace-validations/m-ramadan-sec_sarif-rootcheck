import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sarif_rootcheck.__main__ import evaluate, manifest
from sarif_rootcheck.git_tree import checkout_root
from sarif_rootcheck.paths import InputError


class SourceTests(unittest.TestCase):
    def test_driver_hints_are_independent_and_do_not_echo_metadata(self) -> None:
        runs = [
            {
                "tool": {"driver": {"name": name}},
                "results": [
                    {
                        "locations": [
                            {"physicalLocation": {"artifactLocation": {"uri": path}}}
                        ]
                    }
                    for path in ("alpha.py", "beta.py")
                ],
            }
            for name in ["Semgrep OSS", "CodeQL", "Trivy", "bad\n::warning::private"]
        ]
        doc = json.dumps({"version": "2.1.0", "runs": runs})
        for root in ["services/api/", ""]:
            checks, _ = evaluate(
                doc, manifest(f"{root}alpha.py\n{root}beta.py\n", False)
            )
            for check, expected in zip(
                checks, ["Semgrep", "CodeQL", "Trivy", "scanner"], strict=True
            ):
                self.assertEqual(check.status, "candidate" if root else "matched")
                self.assertIsNone(check.prefix)
                if root:
                    self.assertIn(expected, check.source_hint or "")
                    self.assertNotIn("private", check.source_hint or "")
                else:
                    self.assertIsNone(check.source_hint)

    def test_missing_checkout(self) -> None:
        with (
            TemporaryDirectory() as d,
            patch("pathlib.Path.cwd", return_value=Path(d)),
            self.assertRaises(InputError),
        ):
            checkout_root()

    def test_nearest_checkout_from_subdirectory(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            inner = root / "nested"
            child = inner / "child"
            child.mkdir(parents=True)
            (inner / ".git").touch()
            with patch("pathlib.Path.cwd", return_value=child):
                self.assertEqual(checkout_root(), str(inner))

    def test_real_cli_from_nested_directory(self) -> None:
        root = Path(__file__).resolve().parents[1]
        if not (root / ".git").exists():
            self.skipTest("requires a repository checkout")
        p = subprocess.run(
            [sys.executable, "-m", "sarif_rootcheck", "checkout.sarif", "--json"],
            check=False,
            cwd=root / "examples",
            env=dict(os.environ, PYTHONPATH=str(root)),
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(p.returncode, 1)
        self.assertEqual(json.loads(p.stdout)["runs"][0]["status"], "candidate")
