"""Get a bounded file list from a trusted local Git checkout."""

import os
import re
import subprocess
from pathlib import Path
from threading import Timer

from .paths import InputError


def read_tree(root: str, revision: str, limit: int) -> str:
    """Only the caller selects the checkout and revision, never the report."""
    if not re.fullmatch(r"HEAD|[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", revision):
        raise InputError("expected HEAD or a full Git object ID")
    git_dir = Path(root).absolute() / ".git"
    if not root or not git_dir.exists():
        raise InputError("--git requires the root of a local Git checkout")

    # Avoid inherited repository overrides, lazy fetches and interactive prompts.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    command = [
        "git",
        f"--git-dir={git_dir}",
        "--no-replace-objects",
        "ls-tree",
        "-rz",
        "--full-tree",
        "--name-only",
        revision,
        "--",
    ]
    try:
        with subprocess.Popen(
            command,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as process:
            assert process.stdout is not None
            # Read at most one byte past the limit even on a very large tree.
            timer = Timer(30, process.kill)
            timer.start()
            try:
                data = process.stdout.read(limit + 1)
                if len(data) > limit:
                    raise InputError("Git manifest exceeds the input size limit")
                if process.wait() != 0:
                    raise InputError(
                        "cannot list the local Git tree; check the revision and checkout"
                    )
            finally:
                timer.cancel()
                if process.poll() is None:
                    process.kill()
    except OSError as exc:
        raise InputError("cannot run Git; install Git or supply a manifest") from exc
    return data.decode("utf-8")


def checkout_root() -> str:
    """Discover the nearest checkout from the caller's directory, never the report."""
    current = Path.cwd()
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return str(candidate)
    raise InputError("no checkout found here; supply --git ROOT or a manifest")
