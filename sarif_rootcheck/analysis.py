"""Check runs independently so one tool cannot lend evidence to another."""

from dataclasses import dataclass, replace
from typing import Any

from .paths import Budget, InputError, Manifest, relative_path


def obj(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InputError("expected a SARIF object")
    return value


def array(value: object) -> list[Any]:
    if not isinstance(value, list):
        raise InputError("expected a SARIF array")
    return value


def primary(result: object) -> dict[str, Any]:
    locations = array(obj(result).get("locations", []))
    if not locations:
        return {}
    physical = obj(obj(locations[0]).get("physicalLocation", {}))
    return obj(physical.get("artifactLocation", {}))


@dataclass(frozen=True)
class Check:
    run: int
    results: int
    matched: int
    missing: int
    unsupported: int
    with_base_id: int
    distinct_paths: int
    status: str
    candidate_count: int
    prefix: str | None
    examples: list[dict[str, object]]
    source_hint: str | None = None


def check_run(
    run: int, results: list[Any], files: Manifest, budget: Budget, show: bool
) -> Check:
    matched = missing = unsupported = with_base_id = 0
    paths: set[str] = set()
    bases: set[str | None] = set()
    examples: list[dict[str, object]] = []
    for index, result in enumerate(results):
        location = primary(result)
        base = location.get("uriBaseId")
        if "uriBaseId" in location:
            if not isinstance(base, str) or not base:
                raise InputError("invalid uriBaseId")
            with_base_id += 1
        bases.add(base)
        path = relative_path(location.get("uri"))
        if path is None:
            unsupported += 1
        else:
            paths.add(path)
            if path in files.paths:
                matched += 1
                continue
            missing += 1
        if len(examples) < 5:
            example: dict[str, object] = {
                "result": index,
                "reason": "unsupported" if path is None else "missing",
            }
            if show and path is not None:
                example["path"] = path
            examples.append(example)

    roots: list[str] = []
    if not results:
        status = "empty"
    elif unsupported:
        status = "unsupported"
    elif not missing:
        status = "matched"
    elif matched or len(bases) > 1:
        status = "mixed"
    elif len(paths) < 2:
        status = "insufficient"
    else:
        roots = files.common_roots(paths, budget)
        status = (
            "unresolved"
            if not roots
            else "candidate"
            if len(roots) == 1
            else "ambiguous"
        )
    return Check(
        run,
        len(results),
        matched,
        missing,
        unsupported,
        with_base_id,
        len(paths),
        status,
        len(roots),
        roots[0] if show and len(roots) == 1 else None,
        examples,
    )


def analyze(document: object, files: Manifest, show: bool = False) -> list[Check]:
    report = obj(document)
    runs = array(report.get("runs"))
    if report.get("version") != "2.1.0" or not runs:
        raise InputError("expected SARIF 2.1.0 with at least one run")
    if len(runs) > 1000:
        raise InputError("too many runs; split the report")
    budget = Budget()
    checks = []
    for index, item in enumerate(runs):
        run = obj(item)
        check = check_run(index, array(run.get("results")), files, budget, show)
        checks.append(replace(check, source_hint=source_hint(run, check.status)))
    return checks


# Do not interpolate untrusted tool names, paths or invocation data in CI logs.
def source_hint(run: dict[str, Any], status: str) -> str | None:
    if status in {"matched", "empty"}:
        return None
    tool = run.get("tool")
    driver = tool.get("driver") if isinstance(tool, dict) else None
    name = driver.get("name") if isinstance(driver, dict) else None
    scanner = name.casefold().strip() if isinstance(name, str) else ""
    if status == "unsupported":
        return "Inspect the SARIF location format and URI base before changing the scan root."
    if scanner in {"semgrep", "semgrep oss"}:
        return "Semgrep: check the scan step's working-directory. Run from the checkout root and keep the intended target filters."
    if scanner == "codeql":
        return "CodeQL: check database create --source-root. Use the checkout root, rebuild the database and regenerate SARIF."
    if scanner == "trivy":
        return "Trivy: check the filesystem target and working-directory. Run trivy fs . from the checkout root with the intended exclusions."
    return "Compare the scanner working directory and upload checkout root at the same revision."
