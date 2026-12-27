"""Opt-in, all-or-nothing repair for simple inline primary locations."""

import json
import os
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import Any
from urllib.parse import quote

from .analysis import Check, analyze, primary
from .paths import InputError, Manifest, relative_path, safe_path


class Refused(ValueError):
    """The evidence or report structure is insufficient to edit safely."""


def validate_prefix(prefix: str) -> str:
    directory = prefix.removesuffix("/")
    if not safe_path(directory) or ":" in directory.partition("/")[0]:
        raise InputError("confirm a literal repository-relative directory")
    return directory + "/"


def publish(data: bytes, destination: Path) -> None:
    """Publish a complete private file without replacing an existing entry."""
    try:
        with TemporaryDirectory(dir=destination.parent) as staging:
            with NamedTemporaryFile(dir=staging, delete=False) as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(stream.name, destination)
    except FileExistsError as exc:
        raise InputError("output already exists; choose a new path") from exc
    except OSError as exc:
        raise InputError(
            "cannot create output; use a writable directory supporting hard links"
        ) from exc


def exact_float(value: str) -> float:
    """Prevent silent rounding of unrelated JSON metadata on serialization."""
    try:
        number = float(value)
        if Decimal(value) == Decimal(str(number)):
            return number
    except InvalidOperation:
        pass
    raise Refused("cannot preserve a JSON number exactly")


def rewrite_run(run: dict[str, Any], prefix: str, budget: int) -> int:
    if any(
        run.get(key)
        for key in (
            "artifacts",
            "originalUriBaseIds",
            "externalPropertyFileReferences",
            "graphs",
        )
    ):
        raise Refused("run has artifact, base, graph or external references")
    for result in run["results"]:
        location = primary(result)
        if (
            len(result["locations"]) != 1
            or "index" in location
            or "uriBaseId" in location
            or any(
                result.get(k)
                for k in (
                    "analysisTarget",
                    "relatedLocations",
                    "codeFlows",
                    "stacks",
                    "fixes",
                    "graphs",
                    "graphTraversals",
                    "attachments",
                    "workItemUris",
                )
            )
        ):
            raise Refused(
                "linked, indexed, secondary or base-relative locations need manual review"
            )
        path = relative_path(location["uri"])
        if path is None:
            raise Refused("unsupported primary URI")
        uri = quote(prefix + path, safe="/")
        budget -= len(uri)
        if budget < 0:
            raise InputError("repaired report exceeds the size limit")
        location["uri"] = uri
    return budget


def repair(
    document: dict[str, Any],
    source: str,
    files: Manifest,
    confirmed: str,
    destination: Path,
    limit: int,
    show: bool,
) -> tuple[list[Check], int]:
    """Use only after normal input validation. Analyze a private copy with prefixes."""
    prefix = validate_prefix(confirmed)
    checks = analyze(document, files, show=True)
    changed = 0
    budget = limit
    for check in checks:
        if check.status in {"matched", "empty"}:
            continue
        if check.status != "candidate":
            raise Refused(f"run {check.run} has status {check.status}")
        if check.prefix != prefix:
            raise Refused(f"run {check.run} does not match the confirmed directory")
        run = document["runs"][check.run]
        budget = rewrite_run(run, prefix, budget)
        changed += check.results

    if changed:
        source = json.dumps(
            document, allow_nan=False, ensure_ascii=False, separators=(",", ":")
        )
    data = source.encode("utf-8")
    if len(data) > limit:
        raise InputError("repaired report exceeds the size limit")
    verified = analyze(json.loads(data), files, show)
    if any(c.status not in {"matched", "empty"} for c in verified):
        raise Refused("post-repair verification failed")
    publish(data, destination)
    return verified, changed
