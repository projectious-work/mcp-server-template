"""The renamed template passes its own gate. rename.py deletes this file."""

import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_renamed_copy_passes_the_gate(tmp_path: Path) -> None:
    """Copy the repository, rename it, and run its checks."""
    copy = tmp_path / "copy"
    ignore = shutil.ignore_patterns(".git", ".venv", ".*_cache", "__pycache__")
    shutil.copytree(ROOT, copy, ignore=ignore)
    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}

    def do(*command: str) -> str:
        done = subprocess.run(  # noqa: S603  # fixed commands, no shell
            command, cwd=copy, env=env, capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, done.stdout + done.stderr
        return done.stdout

    do("git", "init", "-q")
    do("uv", "run", "python", "scripts/rename.py", "billing")
    do("uv", "sync", "-q")
    do("sh", "scripts/check.sh")
    do("git", "add", "--all")
    assert "starter" not in do("git", "ls-files").lower()
    found = subprocess.run(
        ["git", "grep", "--cached", "-il", "starter"],  # noqa: S607
        cwd=copy,
        capture_output=True,
        text=True,
        check=False,
    )
    assert found.stdout == ""
