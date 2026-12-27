import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

from sarif_rootcheck.__main__ import evaluate
from sarif_rootcheck.analysis import primary
from sarif_rootcheck.paths import InputError, Manifest
from sarif_rootcheck.repair import Refused

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SOURCE = (EXAMPLES / "subfolder.sarif").read_text(encoding="utf-8")
TREE = Manifest((EXAMPLES / "tree.txt").read_text().splitlines())


def artifact(result: dict[str, Any]) -> dict[str, Any]:
    return primary(result)


class RepairTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "fixed.sarif"
        self.source = self.root / "source.sarif"
        self.source.write_bytes(SOURCE.encode())

    def cli(self, *extra: str) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "sarif_rootcheck",
                str(self.source),
                str(EXAMPLES / "tree.txt"),
                "--json",
                *extra,
            ],
            check=False,
            capture_output=True,
            timeout=10,
        )

    def fix(self, prefix: str = "services/api/") -> subprocess.CompletedProcess[bytes]:
        return self.cli("--fix-output", str(self.output), "--confirm-prefix", prefix)

    def test_cli_round_trip(self) -> None:
        before = self.source.read_bytes()
        p = self.fix("services/api")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn(b"services", p.stdout)
        summary = json.loads(p.stdout)
        self.assertEqual(summary["fix"], {"status": "written", "changed": 2})
        self.assertEqual(summary["runs"][0]["status"], "matched")
        self.assertEqual(self.source.read_bytes(), before)
        self.assertEqual(
            json.loads(self.output.read_bytes()),
            json.loads((EXAMPLES / "corrected.sarif").read_bytes()),
        )
        if os.name == "posix":
            self.assertEqual(self.output.stat().st_mode & 0o077, 0)

    def test_no_overwrite(self) -> None:
        self.output.write_bytes(b"keep")
        self.assertEqual(self.fix().returncode, 2)
        self.assertEqual(self.output.read_bytes(), b"keep")
        self.output = self.source
        self.assertEqual(self.fix().returncode, 2)
        self.assertEqual(self.source.read_bytes(), SOURCE.encode())

    @unittest.skipUnless(os.name == "posix", "POSIX symbolic link")
    def test_no_write_through_symlink(self) -> None:
        self.output.symlink_to(self.source)
        self.assertEqual(self.fix().returncode, 2)
        self.assertTrue(self.output.is_symlink())
        self.assertEqual(self.source.read_bytes(), SOURCE.encode())

    def test_refusal_and_usage_never_write(self) -> None:
        p = self.fix("not-the-reviewed-prefix")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(json.loads(p.stdout)["fix"]["status"], "refused")
        self.assertNotIn(b"services", p.stdout + p.stderr)
        for prefix in ["", "../x", "/abs", "a//", "a\\b"]:
            self.assertEqual(self.fix(prefix).returncode, 2)
        for args in [
            ("--fix-output", str(self.output)),
            ("--confirm-prefix", "services/api"),
        ]:
            self.assertEqual(self.cli(*args).returncode, 2)
        self.assertFalse(self.output.exists())

    def test_no_partial_repairs(self) -> None:
        for uri in ["../bad", "unknown", "services/api/src/app.py", "src/policy.py"]:
            doc = json.loads(SOURCE)
            second = json.loads(SOURCE)["runs"][0]
            artifact(second["results"][0])["uri"] = uri
            doc["runs"].append(second)
            with self.subTest(uri=uri), self.assertRaises(Refused):
                evaluate(
                    json.dumps(doc),
                    TREE,
                    destination=self.output,
                    prefix="services/api",
                )
            self.assertFalse(self.output.exists())

    def test_ambiguity_cannot_be_overridden(self) -> None:
        twins = Manifest((EXAMPLES / "twins.txt").read_text().splitlines())
        with self.assertRaisesRegex(Refused, "ambiguous"):
            evaluate(SOURCE, twins, destination=self.output, prefix="services/api")
        self.assertFalse(self.output.exists())

    def test_linked_data(self) -> None:
        for key in [
            "uriBaseId",
            "index",
            "artifacts",
            "originalUriBaseIds",
            "codeFlows",
            "locations",
            "fixes",
            "relatedLocations",
            "analysisTarget",
        ]:
            doc = json.loads(SOURCE)
            run = doc["runs"][0]
            first = run["results"][0]
            if key in {"uriBaseId", "index"}:
                for item in run["results"]:
                    artifact(item)[key] = "BASE" if key == "uriBaseId" else 0
            elif key in {"artifacts", "originalUriBaseIds"}:
                run[key] = [{}]
            elif key == "locations":
                first[key].append({})
            else:
                first[key] = [{}]
            with self.subTest(key=key), self.assertRaises(Refused):
                evaluate(
                    json.dumps(doc),
                    TREE,
                    destination=self.output,
                    prefix="services/api",
                )
            self.assertFalse(self.output.exists())

    def test_encoding_and_metadata(self) -> None:
        doc = json.loads(SOURCE)
        first, second = doc["runs"][0]["results"]
        first["properties"] = {"score": 0.25, "message": "é"}
        second["partialFingerprints"] = {"sample": "preserved"}
        artifact(first)["uri"] = "./x%23%25"
        artifact(second)["uri"] = "space%20here"
        files = Manifest(["café #/x#%", "café #/space here"])
        evaluate(json.dumps(doc), files, destination=self.output, prefix="café #")
        artifact(first)["uri"] = "caf%C3%A9%20%23/x%23%25"
        artifact(second)["uri"] = "caf%C3%A9%20%23/space%20here"
        self.assertEqual(json.loads(self.output.read_bytes()), doc)

    def test_unchanged_copy(self) -> None:
        source = (EXAMPLES / "corrected.sarif").read_text()
        _, changed = evaluate(
            source, TREE, destination=self.output, prefix="services/api"
        )
        self.assertEqual(changed, 0)
        self.assertEqual(self.output.read_bytes(), source.encode())

    def test_failed_storage_and_budget_leave_no_files(self) -> None:
        with (
            patch("sarif_rootcheck.repair.os.link", side_effect=OSError),
            self.assertRaises(InputError),
        ):
            evaluate(SOURCE, TREE, destination=self.output, prefix="services/api")
        for limit in [5, 100]:
            with (
                patch("sarif_rootcheck.__main__.MAX_BYTES", limit),
                self.assertRaises(InputError),
            ):
                evaluate(SOURCE, TREE, destination=self.output, prefix="services/api")
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_precise_numbers_and_duplicate_keys(self) -> None:
        for value in ["0.1234567890123456789", "1e999", "1e-999"]:
            with self.assertRaises(Refused):
                evaluate(
                    '{"score":' + value + "," + SOURCE[1:],
                    TREE,
                    destination=self.output,
                    prefix="services/api",
                )
        with self.assertRaises(InputError):
            evaluate(
                '{"runs":[],' + SOURCE[1:],
                TREE,
                destination=self.output,
                prefix="services/api",
            )
        self.assertFalse(self.output.exists())

    def test_clean_and_repeated_findings_across_runs(self) -> None:
        doc = json.loads(SOURCE)
        results = doc["runs"][0]["results"]
        results.append(results[0])
        clean = json.loads((EXAMPLES / "corrected.sarif").read_bytes())["runs"][0]
        doc["runs"].extend([clean, {"results": []}])
        checks, changed = evaluate(
            json.dumps(doc), TREE, destination=self.output, prefix="services/api"
        )
        self.assertEqual(changed, 3)
        self.assertEqual([c.status for c in checks], ["matched", "matched", "empty"])
        self.assertEqual(json.loads(self.output.read_bytes())["runs"][1], clean)

    def test_different_prefixes_cannot_share_one_confirmation(self) -> None:
        doc = json.loads(SOURCE)
        second = json.loads(SOURCE)["runs"][0]
        for result, name in zip(second["results"], ["one.py", "two.py"], strict=True):
            artifact(result)["uri"] = name
        doc["runs"].append(second)
        tree = Manifest(TREE.paths | {"services/web/one.py", "services/web/two.py"})
        with self.assertRaisesRegex(Refused, "run 1"):
            evaluate(
                json.dumps(doc), tree, destination=self.output, prefix="services/api"
            )
        self.assertFalse(self.output.exists())
