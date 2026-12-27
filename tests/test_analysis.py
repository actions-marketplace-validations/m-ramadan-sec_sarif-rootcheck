import unittest
from itertools import combinations

from sarif_rootcheck.analysis import Check, analyze
from sarif_rootcheck.paths import Budget, InputError, Manifest, relative_path


def result(uri: str, base: str | None = None) -> dict[str, object]:
    artifact = {"uri": uri}
    if base:
        artifact["uriBaseId"] = base
    return {"locations": [{"physicalLocation": {"artifactLocation": artifact}}]}


def report(*runs: list[dict[str, object]]) -> dict[str, object]:
    return {"version": "2.1.0", "runs": [{"results": r} for r in runs]}


class AnalysisTests(unittest.TestCase):
    files = Manifest(["a/x", "a/y", "b/x", "b/z", "root"])

    def check(self, *paths: str) -> Check:
        return analyze(report([result(p) for p in paths]), self.files, True)[0]

    def test_one_consistent_directory(self) -> None:
        check = self.check("x", "y", "x")
        self.assertEqual(
            (check.status, check.prefix, check.missing), ("candidate", "a/", 3)
        )
        self.assertEqual(check.distinct_paths, 2)

    def test_duplicate_findings_supply_no_extra_evidence(self) -> None:
        self.assertEqual(self.check(*(["y"] * 50)).status, "insufficient")
        self.assertEqual(len(self.check(*(["y"] * 50)).examples), 5)

    def test_multiple_roots(self) -> None:
        files = Manifest(["a/x", "a/y", "b/x", "b/y"])
        check = analyze(report([result("x"), result("y")]), files, True)[0]
        self.assertEqual(
            (check.status, check.candidate_count, check.prefix), ("ambiguous", 2, None)
        )

    def test_no_guess(self) -> None:
        self.assertEqual(self.check("y", "z").status, "unresolved")
        self.assertEqual(self.check("x", "y", "root").status, "mixed")
        self.assertEqual(self.check("x", "y", "../z").status, "unsupported")
        self.assertEqual(self.check("a/x", "./a/y").status, "matched")
        self.assertEqual(self.check().status, "empty")

    def test_base_and_run_boundaries(self) -> None:
        checks = analyze(
            report([result("x", "A"), result("y", "B")], [result("x")], [result("y")]),
            self.files,
        )
        self.assertEqual(
            [c.status for c in checks], ["mixed", "insufficient", "insufficient"]
        )
        self.assertEqual(checks[0].with_base_id, 2)

    def test_invalid_structure(self) -> None:
        for doc in [
            {},
            report(),
            report([{"locations": 3}]),
            {"version": "2.1.0", "runs": [{}]},
        ]:
            with self.assertRaises(InputError):
                analyze(doc, self.files)

    def test_uri_decoding(self) -> None:
        self.assertEqual(relative_path("./dir/a%20b%23%25"), "dir/a b#%")
        self.assertEqual(relative_path("%252e%252e/x"), "%2e%2e/x")
        for uri in [
            None,
            "",
            "/a",
            "//host/x",
            "C:/x",
            "file:///x",
            "a\\b",
            "./../x",
            "a/%2e%2e/x",
            "a%2Fb",
            "a%5cb",
            "%FF",
            "%",
            "%00",
            "x?y",
            "x#y",
            "x//z",
            "https:foo",
            "x\n",
            "\ud800",
            "a" * 4097,
        ]:
            with self.subTest(uri=uri):
                self.assertIsNone(relative_path(uri))

    def test_manifest_and_budget(self) -> None:
        for entries in [[], [""], ["/abs"], ["a/../b"]]:
            with self.assertRaises(InputError):
                Manifest(entries)
        with self.assertRaises(InputError):
            self.files.common_roots({"x", "y"}, Budget(1))

    def test_against_exhaustive_prefix_enumeration(self) -> None:
        pool = ["p/x", "q/x", "p/y", "q/y", "p/notx", "q/sub/z", "p/sub/z"]
        for size in range(1, len(pool) + 1):
            for entries in combinations(pool, size):
                files = Manifest(entries)
                for pair in combinations(["x", "y", "sub/z", "z", "t"], 2):
                    expected = sorted(
                        prefix
                        for prefix in ["p/", "q/", "p/sub/", "q/sub/"]
                        if all(prefix + path in entries for path in pair)
                    )
                    self.assertEqual(files.common_roots(set(pair), Budget()), expected)
