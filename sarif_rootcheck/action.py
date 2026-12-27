"""GitHub composite action adapter. Inputs are data, never shell arguments."""

import os
from pathlib import Path
from tempfile import mkdtemp

from .__main__ import MAX_BYTES, error_message, evaluate, manifest, read, render
from .git_tree import read_tree
from .paths import InputError
from .repair import Refused


def output(status: str, changed: int = 0, fixed: Path | None = None) -> int:
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        print(f"status={status}", file=stream)
        print(f"changed={changed}", file=stream)
        print(f"fixed-report={fixed or ''}", file=stream)
    return {"matched": 0, "fixed": 0, "blocked": 1, "error": 2}[status]


def run() -> int:
    try:
        workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
        name = Path(os.environ["ROOTCHECK_REPORT"])
        if name.anchor or ".." in name.parts:
            raise InputError("report must be relative to the workspace")
        report = (workspace / name).resolve(strict=True)
        if not report.is_relative_to(workspace):
            raise InputError("report resolves outside the workspace")
        source = read(str(report))
        revision = os.environ["ROOTCHECK_REVISION"]
        files = manifest(read_tree(str(workspace), revision, MAX_BYTES), nul=True)
        prefix = os.environ.get("ROOTCHECK_PREFIX") or None
        fixed = None
        if prefix is not None:
            temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
            if not str(temp).isprintable():
                raise InputError("invalid runner temporary directory")
            fixed = Path(mkdtemp(dir=temp, prefix="rootcheck-")) / "verified.sarif"
        checks, changed = evaluate(source, files, prefix=prefix, destination=fixed)
    except (OSError, ValueError, RecursionError, RuntimeError) as exc:
        print("SARIF Rootcheck:", error_message(exc))
        return output("blocked" if isinstance(exc, Refused) else "error")

    for check in checks:
        render(check)
    if any(check.status not in {"matched", "empty"} for check in checks):
        return output("blocked")
    if fixed is not None:
        print(f"Verified copy written. Updated {changed} primary URI(s).")
    return output("fixed" if changed else "matched", changed, fixed)
