"""Command-line interface for sarif-rootcheck."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, NoReturn

from .analysis import Check, analyze
from .git_tree import read_tree
from .paths import InputError, Manifest

MAX_BYTES = 16 * 1024 * 1024
ADVICE = {
    "candidate": "Verify the scan directory and regenerate with repository-relative paths.",
    "ambiguous": "Several directories fit. Check the scanner working directory.",
    "unresolved": "No single prefix fits. Check the revision and generated files.",
    "unsupported": "Review results without a supported relative primary URI.",
    "mixed": "Existing matches or multiple base IDs make one prefix unsafe.",
    "insufficient": "Need at least two distinct paths to infer a directory.",
    "empty": "No results to check.",
    "matched": "All supported primary paths are in the manifest.",
}


def read(name: str) -> str:
    if name == "-":
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        path = Path(name)
        if not path.is_file():
            raise InputError("expected a regular input file")
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise InputError("input exceeds 16 MiB")
    return data.decode("utf-8")


def manifest(data: str, nul: bool) -> Manifest:
    if data.count("\0" if nul else "\n") > 300_000:
        raise InputError("manifest entry limit exceeded")
    if nul:
        if not data.endswith("\0"):
            raise InputError("expected a NUL-terminated manifest")
        entries = data[:-1].split("\0")
    else:
        entries = data.replace("\r\n", "\n").removesuffix("\n").split("\n")
    return Manifest(entries)


def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    record = dict(pairs)
    if len(record) != len(pairs):
        raise InputError("duplicate JSON key")
    return record


def invalid_number(_: str) -> NoReturn:
    raise InputError("invalid JSON number")


def encode(value: object) -> str:
    # Escape terminal controls, non-ASCII text and legacy CI command markers.
    return json.dumps(value, ensure_ascii=True, sort_keys=True).replace("#", "\\u0023")


def render(check: Check) -> None:
    print(
        f"run {check.run}  {check.status}  |  {check.matched}/{check.results} matched"
        f"  {check.missing} missing  {check.unsupported} unsupported"
    )
    if check.with_base_id:
        print(
            f"  Treating {check.with_base_id} URI(s) with base IDs as repository-relative."
        )
    if check.candidate_count:
        noun = "prefix" if check.candidate_count == 1 else "prefixes"
        print(
            f"  {check.candidate_count} possible {noun} for {check.distinct_paths} distinct paths"
        )
    if check.status == "candidate":
        print(
            "  Prefix:",
            encode(check.prefix)
            if check.prefix
            else "hidden (use --show-paths locally)",
        )
    for sample in check.examples:
        label = " " + encode(sample["path"]) if "path" in sample else ""
        print(f"  result {sample['result']}  {sample['reason']}{label}")
    print("  " + ADVICE[check.status])


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="sarif-rootcheck",
        description="Check relative primary SARIF paths against a repository file list.",
        allow_abbrev=False,
    )
    parser.add_argument("report", help="SARIF 2.1.0 file, or - for stdin")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "manifest", nargs="?", help="UTF-8 paths, one per line, or - for stdin"
    )
    source.add_argument(
        "--git", metavar="ROOT", help="read paths from a trusted local Git checkout"
    )
    parser.add_argument(
        "--rev",
        metavar="ID",
        help="with --git, use a full local commit or tree ID (default HEAD)",
    )
    parser.add_argument(
        "--null", action="store_true", help="read a NUL-terminated manifest from Git"
    )
    parser.add_argument(
        "--json", action="store_true", help="write machine-readable output"
    )
    parser.add_argument(
        "--show-paths",
        action="store_true",
        help="include a unique prefix and example paths in output",
    )
    args = parser.parse_args()
    if args.git is not None and args.null:
        parser.error("--null is only for a supplied manifest")
    if args.rev is not None and args.git is None:
        parser.error("--rev requires --git")
    if args.report == args.manifest == "-":
        parser.error("only one input may use stdin")
    try:
        document = json.loads(
            read(args.report), object_pairs_hook=unique, parse_constant=invalid_number
        )
        if args.git is not None:
            revision = "HEAD" if args.rev is None else args.rev
            files = manifest(read_tree(args.git, revision, MAX_BYTES), nul=True)
        else:
            files = manifest(read(args.manifest), args.null)
        checks = analyze(document, files, args.show_paths)
    except (OSError, ValueError, RecursionError) as exc:
        reason = (
            str(exc)
            if isinstance(exc, InputError)
            else "cannot read UTF-8 inputs or parse JSON"
        )
        print("sarif-rootcheck:", reason, file=sys.stderr)
        return 2

    if args.json:
        print(encode({"schema": 1, "runs": [asdict(c) for c in checks]}))
    else:
        for check in checks:
            render(check)
    return int(any(c.status not in {"matched", "empty"} for c in checks))


if __name__ == "__main__":
    sys.exit(main())
