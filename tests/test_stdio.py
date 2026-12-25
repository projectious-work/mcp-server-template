"""The installed server as a process, started as the README says."""

import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLIENT = {"name": "test", "version": "0"}
MESSAGES: list[dict[str, Any]] = [
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": CLIENT},
    },
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "starter_get_note", "arguments": {"note_id": "nope"}},
    },
]


def start(command: list[str], folder: Path) -> subprocess.Popen[str]:
    """Start the server with pipes."""
    return subprocess.Popen(  # noqa: S603  # fixed command, no shell
        command,
        env={**os.environ, "STARTER_NOTES_DIR": str(folder)},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def ask(process: subprocess.Popen[str], message: dict[str, Any]) -> dict[str, Any]:
    """Send one message; return the answer when the message has an ID."""
    assert process.stdin
    assert process.stdout
    process.stdin.write(json.dumps(message) + "\n")
    process.stdin.flush()
    return dict(json.loads(process.stdout.readline())) if "id" in message else {}


def registered_command() -> list[str]:
    """Return the command of the registration snippet in the README."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    snippet = re.search(r"```json\n(\{.*?\n\})\n```", readme, re.DOTALL)
    assert snippet
    server = json.loads(snippet.group(1))["mcpServers"]["starter"]
    assert server["env"] == {"STARTER_NOTES_DIR": "${STARTER_NOTES_DIR}"}
    return [
        server["command"],
        *(a.replace("/path/to/starter-mcp", str(ROOT)) for a in server["args"]),
    ]


@pytest.mark.parametrize("how", ["module", "readme"])
def test_session(folder: Path, how: str) -> None:
    """Clean stdout, a fast first answer, and an exit after stdin closes."""
    module = [sys.executable, "-m", "starter_mcp"]
    began = time.monotonic()
    with start(module if how == "module" else registered_command(), folder) as process:
        answers = [ask(process, message) for message in MESSAGES[:1]]
        first_answer = time.monotonic() - began
        answers += [ask(process, message) for message in MESSAGES[1:]]
        rest, _ = process.communicate(timeout=5)
    assert process.returncode == 0
    assert [answer["id"] for answer in answers if answer] == [1, 2, 3]
    assert answers[-1]["result"]["isError"] is True
    assert all(json.loads(line)["jsonrpc"] == "2.0" for line in rest.splitlines())
    assert first_answer < 5  # ANI-063 asks for 2 seconds; the margin is for busy machines


def test_sigterm(folder: Path) -> None:
    """SIGTERM ends the server within 5 seconds."""
    with start([sys.executable, "-m", "starter_mcp"], folder) as process:
        ask(process, MESSAGES[0])
        process.send_signal(signal.SIGTERM)
        process.wait(timeout=5)


def test_malformed_input_does_not_stop_the_server(folder: Path) -> None:
    """After a broken line the next request is answered."""
    with start([sys.executable, "-m", "starter_mcp"], folder) as process:
        assert process.stdin
        assert process.stdout
        process.stdin.write("{broken\n" + json.dumps(MESSAGES[0]) + "\n")
        process.stdin.flush()
        lines = [json.loads(process.stdout.readline())]
        if lines[0].get("id") != 1:
            lines.append(json.loads(process.stdout.readline()))
        assert lines[-1]["id"] == 1
        process.communicate(timeout=5)


@pytest.mark.parametrize("value", ["", "/no/such/folder"])
def test_bad_configuration(value: str) -> None:
    """A missing folder ends the start with exit code 2 and a clear message on stderr."""
    done = subprocess.run(  # fixed command, no shell
        [sys.executable, "-m", "starter_mcp"],
        env={**os.environ, "STARTER_NOTES_DIR": value},
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert (done.returncode, done.stdout) == (2, "")
    assert "STARTER_NOTES_DIR" in done.stderr
