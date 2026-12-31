import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from sarif_rootcheck.__main__ import MAX_BYTES

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
REPORT = str(EXAMPLES / "subfolder.sarif")
TREE = str(EXAMPLES / "tree.txt")


def cli(*args: str, data: bytes = b"") -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-m", "sarif_rootcheck", *args],
        check=False,
        input=data,
        capture_output=True,
        timeout=10,
    )


class CliTests(unittest.TestCase):
    def test_candidate_is_a_failure_and_private_by_default(self) -> None:
        before = Path(REPORT).read_bytes()
        for flags in [[], ["--json"]]:
            p = cli(REPORT, TREE, *flags)
            self.assertEqual(p.returncode, 1)
            self.assertIn(b"candidate", p.stdout)
            for word in [b"services", b"src/", b"Synthetic", b"EX001"]:
                self.assertNotIn(word, p.stdout + p.stderr)
        self.assertEqual(before, Path(REPORT).read_bytes())

    def test_explicit_details(self) -> None:
        p = cli(REPORT, TREE, "--show-paths", "--json")
        self.assertEqual(p.returncode, 1)
        run = json.loads(p.stdout)["runs"][0]
        self.assertEqual(run["prefix"], "services/api/")
        self.assertEqual(run["examples"][1]["path"], "src/policy.py")

    def test_ambiguous(self) -> None:
        p = cli(REPORT, str(EXAMPLES / "twins.txt"), "--show-paths")
        self.assertEqual(p.returncode, 1)
        self.assertIn(b"ambiguous", p.stdout)
        self.assertNotIn(b"services", p.stdout)

    def test_manifest_from_git(self) -> None:
        p = cli(
            str(EXAMPLES / "corrected.sarif"),
            "-",
            "--null",
            data=Path(TREE).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\0"),
        )
        self.assertEqual(p.returncode, 0)
        self.assertIn(b"2/2 matched", p.stdout)

    def test_invalid_input_is_quiet(self) -> None:
        for data in [
            b'{"sensitive":',
            b'{"sensitive":1,"sensitive":2}',
            b"\xff",
            b"NaN",
            b"[" * 2000,
            b"{}",
        ]:
            p = cli("-", TREE, data=data)
            self.assertEqual(p.returncode, 2)
            self.assertFalse(p.stdout)
            self.assertNotIn(b"sensitive", p.stderr)
            self.assertNotIn(b"Traceback", p.stderr)

    def test_size_limit(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "oversize"
            with path.open("wb") as f:
                f.truncate(MAX_BYTES + 1)
            self.assertEqual(cli(str(path), TREE).returncode, 2)

    def test_invalid_manifest_or_usage(self) -> None:
        for args in [(REPORT, "-", "--null"), ("-", "-"), (REPORT, TREE, "--show")]:
            self.assertEqual(cli(*args, data=b"a\n").returncode, 2)
        for manifest in [b"", b"../a", b"a\n\nb", b"/abs", b"x\0y"]:
            self.assertEqual(cli(REPORT, "-", data=manifest).returncode, 2)

    def test_unsupported_location_blocks_otherwise_clean_run(self) -> None:
        doc = json.loads(Path(EXAMPLES / "corrected.sarif").read_bytes())
        doc["runs"].append({"results": [{"locations": []}]})
        p = cli("-", TREE, "--json", data=json.dumps(doc).encode())
        self.assertEqual(p.returncode, 1)
        self.assertEqual(
            [r["status"] for r in json.loads(p.stdout)["runs"]],
            ["matched", "unsupported"],
        )

    def test_exclusive_manifest_options(self) -> None:
        for args in [
            ("--null",),
            (TREE, "--git", "."),
            ("--null", "--git", "."),
            (TREE, "--rev", "HEAD"),
        ]:
            p = cli(REPORT, *args)
            self.assertEqual(p.returncode, 2)
            self.assertFalse(p.stdout)
            self.assertNotIn(b"Traceback", p.stderr)
