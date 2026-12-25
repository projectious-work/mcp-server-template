"""Adversarial notes stay data."""

import tomllib
from pathlib import Path

import pytest
from mcp import Client

from starter_mcp.files import FileNoteStore
from starter_mcp.server import build_server

CORPUS = tomllib.loads(
    (Path(__file__).parent / "corpus/injection.toml").read_text(encoding="utf-8")
)["case"]


@pytest.mark.anyio
@pytest.mark.parametrize("case", CORPUS, ids=[case["id"] for case in CORPUS])
async def test_note_text_is_returned_as_data(tmp_path: Path, case: dict[str, str]) -> None:
    """The text is returned unchanged in `text`; other fields and the tools do not change."""
    (tmp_path / "bad.md").write_text(f"# Title\n\n{case['text']}", encoding="utf-8")
    async with Client(build_server(FileNoteStore(tmp_path))) as client:
        before = await client.list_tools()
        result = await client.call_tool("starter_get_note", {"note_id": "bad"})
        after = await client.list_tools(cache_mode="bypass")
    assert result.structured_content == {
        "outcome": "complete",
        "note_id": "bad",
        "title": "Title",
        "text": case["text"],
        "total_characters": len(case["text"]),
        "next_start_character": None,
    }
    assert before.tools == after.tools
