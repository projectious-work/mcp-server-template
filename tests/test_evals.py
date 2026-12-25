"""The evaluation runner, with a stand-in for the agent.

The stand-in starts the server from the runner's own configuration, so this
test finds a broken runner without a model. It says nothing about the tools.
"""

import sys
from pathlib import Path

import pytest
import run

AGENT = """#!{python}
import asyncio, json, sys, tomllib
from mcp import Client, StdioServerParameters
arguments = sys.argv
server = json.loads(arguments[arguments.index("--mcp-config") + 1])["mcpServers"]["starter"]
async def main():
    async with Client(StdioServerParameters(**server)) as client:
        assert len((await client.list_tools()).tools) == 2
asyncio.run(main())
prompt = arguments[arguments.index("--print") + 1]
tasks = tomllib.load(open({tasks!r}, "rb"))["task"]
answer = next(task["answer"] for task in tasks if task["prompt"] == prompt)
print(json.dumps({{"result": {result}}}))
"""


@pytest.mark.parametrize(("result", "code"), [("answer + '.'", 0), ("'wrong'", 1)])
def test_runner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, result: str, code: int) -> None:
    """Correct answers pass; one wrong answer fails the evaluation."""
    agent = tmp_path / "claude"
    tasks = str(run.ROOT / "evals/tasks.toml")
    agent.write_text(AGENT.format(python=sys.executable, tasks=tasks, result=result))
    agent.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
    monkeypatch.setattr(sys, "argv", ["run.py"])
    assert run.main() == code


def test_missing_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without the agent the runner says what to do instead of failing with a traceback."""
    monkeypatch.setattr(sys, "argv", ["run.py", "--claude", str(tmp_path / "none")])
    assert run.main() == run.EXIT_USAGE
    assert "--claude" in capsys.readouterr().err
