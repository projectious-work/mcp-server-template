"""Agent evaluation: a model solves fixed tasks with this server only.

Usage: uv run python evals/run.py [--model <model>] [--claude <path>]

It needs the `claude` command line tool, signed in, and costs a few cents per
run. To use another agent, replace `ask`.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "claude-sonnet-5-6"
TIMEOUT_SECONDS = 180
EXIT_USAGE = 2


def normalized(text: str) -> str:
    """Drop the differences that do not matter in an answer."""
    return " ".join(text.split()).strip("`*'\" ").removesuffix(".").casefold()


def ask(prompt: str, model: str, claude: str) -> str:
    """Return the agent's reply; the agent has the tools of this server and no others."""
    server = {
        "command": sys.executable,
        "args": ["-m", "starter_mcp"],
        "env": {"STARTER_NOTES_DIR": str(ROOT / "evals/notes")},
    }
    command = [claude, "--print", prompt, "--model", model, "--output-format", "json"]
    command += ["--mcp-config", json.dumps({"mcpServers": {"starter": server}})]
    command += ["--strict-mcp-config", "--tools", "", "--allowedTools", "mcp__starter"]
    command += ["--setting-sources", "", "--no-session-persistence"]
    with tempfile.TemporaryDirectory() as empty_folder:
        done = subprocess.run(  # noqa: S603  # fixed command, no shell
            command,
            cwd=empty_folder,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    if done.returncode != 0:
        raise RuntimeError(f"claude exited with {done.returncode}: {done.stdout or done.stderr}")
    return str(json.loads(done.stdout)["result"])


def main() -> int:
    """Run every task once and exit 1 when one fails."""
    parser = argparse.ArgumentParser(description="Run the agent evaluation.")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--claude", default="claude", help="path of the claude command")
    options = parser.parse_args()
    model = options.model
    claude = shutil.which(options.claude)
    if claude is None:
        print(
            f"evaluation: the command {options.claude!r} was not found. Install Claude Code and "
            "sign in, or give its path with --claude. A shell alias does not count.",
            file=sys.stderr,
        )
        return EXIT_USAGE
    tasks = tomllib.loads((ROOT / "evals/tasks.toml").read_text(encoding="utf-8"))["task"]
    passed = 0
    for task in tasks:
        reply = ask(task["prompt"], model, str(Path(claude).absolute()))
        good = normalized(reply) == normalized(task["answer"])
        passed += good
        print(f"{'pass' if good else 'FAIL'}: {task['id']}")
        if not good:
            print(f"  expected {task['answer']!r}, got {reply[:300]!r}")
    print(f"evaluation: {passed} of {len(tasks)} tasks passed with {model}")
    return 0 if tasks and passed == len(tasks) else 1


if __name__ == "__main__":
    sys.exit(main())
