"""Run the documented Git pipeline with a synthetic tree, without any commit."""

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sarif_rootcheck.git_tree import read_tree
from sarif_rootcheck.paths import InputError

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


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
            self.assertEqual(read_tree(tmp, tree, 2048).encode(), paths)

    def test_git_matches_pipeline_and_ignores_working_files(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            for name in (EXAMPLES / "tree.txt").read_text().splitlines():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            tree = subprocess.check_output(
                ["git", "write-tree"], cwd=root, text=True
            ).strip()
            # A second complete copy would otherwise turn this into an ambiguity.
            (root / "services/web/src/policy.py").touch()
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            cmd = [
                sys.executable,
                "-m",
                "sarif_rootcheck",
                "-",
                "--git",
                tmp,
                "--rev",
                tree,
                "--json",
            ]
            p = subprocess.run(
                cmd,
                input=(EXAMPLES / "subfolder.sarif").read_bytes(),
                capture_output=True,
                timeout=10,
                check=False,
            )
            self.assertEqual(p.returncode, 1, p.stderr)
            self.assertEqual(json.loads(p.stdout)["runs"][0]["status"], "candidate")
            self.assertNotIn(b"services", p.stdout + p.stderr)
            self.assertNotIn(tmp.encode(), p.stdout + p.stderr)
            with self.assertRaisesRegex(InputError, "size limit"):
                read_tree(tmp, tree, 8)

    def test_no_commit_or_unknown_object(self) -> None:
        with TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
            for revision in ["HEAD", "0" * 40]:
                with self.assertRaisesRegex(InputError, "cannot list"):
                    read_tree(tmp, revision, 2048)

    def test_require_checkout_root_and_simple_revision(self) -> None:
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(InputError, "checkout"):
                read_tree(tmp, "HEAD", 100)
            for revision in ["--help", "HEAD~1", "HEAD:src", "", "deadbeef"]:
                with self.assertRaisesRegex(InputError, "object ID"):
                    read_tree(tmp, revision, 100)
            (Path(tmp) / ".git").mkdir()
            with (
                patch("subprocess.Popen", side_effect=FileNotFoundError),
                self.assertRaisesRegex(InputError, "install Git"),
            ):
                read_tree(tmp, "HEAD", 100)
