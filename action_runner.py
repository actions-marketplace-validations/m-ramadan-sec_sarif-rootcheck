"""Load only the action's bundled package under isolated Python."""

import sys
from pathlib import Path


def main() -> int:
    if sys.version_info < (3, 11):  # noqa: UP036 - invoked directly without pip
        sys.exit("SARIF Rootcheck requires Python 3.11 or newer")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from sarif_rootcheck.action import run

    return run()


if __name__ == "__main__":
    sys.exit(main())
