"""Gives the template your service name. Run it once; it then deletes itself.

Usage: uv run python scripts/rename.py <name>
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = "starter"
NAME = re.compile(r"[a-z][a-z0-9]{1,19}")
EXIT_USAGE = 2


def _tracked_files() -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    return [ROOT / name for name in listed.split("\0") if name and (ROOT / name).is_file()]


def _renamed(text: str, name: str) -> str:
    for old, new in (
        (OLD, name),
        (OLD.upper(), name.upper()),
        (OLD.capitalize(), name.capitalize()),
    ):
        text = text.replace(old, new)
    return text


def main() -> int:
    """Rename the package, tools, variables, and texts."""
    name = sys.argv[1] if len(sys.argv) == 2 else ""  # noqa: PLR2004
    if not NAME.fullmatch(name) or OLD in name:
        print(__doc__)
        print("<name>: 2 to 20 lower-case letters and digits, starting with a letter")
        return EXIT_USAGE
    own_files = {ROOT / "scripts/rename.py", ROOT / "tests/test_rename.py"}
    for path in _tracked_files():
        if path in own_files:
            continue
        text = path.read_text(encoding="utf-8")
        if (new := _renamed(text, name)) != text:
            path.write_text(new, encoding="utf-8")
    (ROOT / f"src/{OLD}_mcp").rename(ROOT / f"src/{name}_mcp")
    for path in own_files:
        path.unlink(missing_ok=True)
    print(f"renamed to {name}. Next: uv sync && sh scripts/check.sh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
