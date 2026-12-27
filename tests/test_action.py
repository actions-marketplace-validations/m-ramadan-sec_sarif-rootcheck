"""Exercise the entry point with a throwaway workspace and GitHub output file."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

PROJECT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("git"), "Git integration requires Git")
class ActionTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name).resolve()
        self.repo = self.temp / "workspace with spaces"
        self.repo.mkdir()
        self.report = self.repo / "test report.sarif"
        self.output = self.temp / "outputs"
        self.report.write_bytes((PROJECT / "examples" / "subfolder.sarif").read_bytes())
        for name in (PROJECT / "examples" / "tree.txt").read_text().splitlines():
            path = self.repo / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.touch()
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        subprocess.run(["git", "add", "services"], cwd=self.repo, check=True)
        self.tree = subprocess.check_output(
            ["git", "write-tree"], cwd=self.repo, text=True
        ).strip()
        (self.repo / "json.py").write_text("raise RuntimeError('workspace import')")

    def invoke(
        self, expected: int, prefix: str = "", report: str = "test report.sarif"
    ) -> dict[str, str]:
        self.output.write_text("")
        env = dict(os.environ)
        env.update(
            GITHUB_WORKSPACE=str(self.repo),
            RUNNER_TEMP=str(self.temp),
            ROOTCHECK_REPORT=report,
            ROOTCHECK_PREFIX=prefix,
            ROOTCHECK_REVISION=self.tree,
            GITHUB_OUTPUT=str(self.output),
            PYTHONPATH=str(self.repo),
        )
        p = subprocess.run(
            [sys.executable, "-I", "-S", str(PROJECT / "action_runner.py")],
            cwd=self.repo,
            env=env,
            check=False,
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(p.returncode, expected, p.stdout + p.stderr)
        for word in [
            b"services",
            b"Synthetic",
            b"EX001",
            b"Traceback",
            b"private",
            b"test report",
        ]:
            self.assertNotIn(word, p.stdout + p.stderr)
        lines = self.output.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 3)
        return dict(line.split("=", 1) for line in lines)

    def test_block_by_default(self) -> None:
        self.assertEqual(
            self.invoke(1), {"status": "blocked", "changed": "0", "fixed-report": ""}
        )
        self.assertFalse(list(self.temp.rglob("verified.sarif")))

    def test_fix_and_verify(self) -> None:
        before = self.report.read_bytes()
        result = self.invoke(0, "services/api/")
        self.assertEqual((result["status"], result["changed"]), ("fixed", "2"))
        fixed = Path(result["fixed-report"])
        self.assertTrue(fixed.is_relative_to(self.temp))
        self.assertFalse(fixed.is_relative_to(self.repo))
        self.assertEqual(
            json.loads(fixed.read_bytes()),
            json.loads((PROJECT / "examples" / "corrected.sarif").read_bytes()),
        )
        self.assertEqual(before, self.report.read_bytes())
        self.report.write_bytes(fixed.read_bytes())
        self.assertEqual(self.invoke(0)["status"], "matched")
        clean = self.invoke(0, "services/api")
        self.assertEqual(clean["changed"], "0")
        self.assertEqual(
            Path(clean["fixed-report"]).read_bytes(), self.report.read_bytes()
        )

    def test_unsafe_inputs(self) -> None:
        (self.temp / "outside.sarif").write_bytes(self.report.read_bytes())
        for report in ["../outside.sarif", str(self.report), "private.sarif"]:
            self.assertEqual(self.invoke(2, report=report)["status"], "error")
        for prefix in ["services/web", "private$(echo hello)"]:
            self.assertEqual(self.invoke(1, prefix)["status"], "blocked")
        self.assertEqual(self.invoke(2, "private\nstatus=matched")["status"], "error")
        self.assertFalse(list(self.temp.rglob("verified.sarif")))

    @unittest.skipUnless(os.name == "posix", "POSIX symbolic link")
    def test_escape_via_link(self) -> None:
        self.report.rename(self.temp / "outside.sarif")
        self.report.symlink_to(self.temp / "outside.sarif")
        self.assertEqual(self.invoke(2)["status"], "error")
