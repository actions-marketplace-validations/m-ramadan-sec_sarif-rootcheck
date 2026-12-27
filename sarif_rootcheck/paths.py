"""Path handling is purely lexical. Never dereference a report location."""

import re
from collections import defaultdict
from collections.abc import Iterable
from urllib.parse import unquote


class InputError(ValueError):
    """A message safe to print without including input data."""


def safe_path(path: str) -> bool:
    return (
        0 < len(path) <= 4096
        and "\\" not in path
        and not re.match(r"^[A-Za-z]:", path)
        and all(part not in ("", ".", "..") for part in path.split("/"))
        and all(c.isprintable() for c in path)
    )


def relative_path(uri: object) -> str | None:
    if not isinstance(uri, str) or len(uri) > 12288:
        return None
    if re.search(r"[?#]|%(?![a-fA-F0-9]{2})|%2[fF]|%5[cC]", uri):
        return None
    try:
        path = unquote(uri, errors="strict").removeprefix("./")
    except UnicodeError:
        return None
    if ":" in path.partition("/")[0] or not safe_path(path):
        return None
    return path


class Manifest:
    def __init__(self, entries: Iterable[str]) -> None:
        self.paths: set[str] = set()
        self.by_name: dict[str, list[str]] = defaultdict(list)
        for path in entries:
            if not safe_path(path):
                raise InputError("expected one safe repository-relative path per entry")
            if path not in self.paths:
                self.paths.add(path)
                self.by_name[path.rpartition("/")[2]].append(path)
        if not self.paths:
            raise InputError("empty manifest")

    def common_roots(self, paths: set[str], budget: "Budget") -> list[str]:
        """Every valid prefix must fit even the least common basename."""

        def cost(path: str) -> tuple[int, str]:
            return len(self.by_name.get(path.rpartition("/")[2], ())), path

        anchor, *others = sorted(paths, key=cost)
        roots = []
        suffix = "/" + anchor
        for entry in self.by_name.get(anchor.rpartition("/")[2], []):
            budget.spend(len(entry))
            if entry.endswith(suffix):
                prefix = entry[: -len(anchor)]
                for path in others:
                    budget.spend(len(prefix) + len(path))
                    if prefix + path not in self.paths:
                        break
                else:
                    roots.append(prefix)
        return sorted(roots)


class Budget:
    """Bound repeated suffix searches across runs with common filenames."""

    def __init__(self, remaining: int = 64_000_000) -> None:
        self.remaining = remaining

    def spend(self, amount: int) -> None:
        self.remaining -= amount
        if self.remaining < 0:
            raise InputError("comparison limit exceeded; split the report")
