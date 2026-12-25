"""Conformance through the SDK client, in both supported protocol revisions."""

import json
import re
from pathlib import Path
from typing import Any

import anyio
import contract
import pytest
from mcp import Client, MCPError
from mcp.types import CallToolResult, TextContent

from starter_mcp import core
from starter_mcp.files import FileNoteStore
from starter_mcp.server import build_server

pytestmark = pytest.mark.anyio

MODES = ["2026-07-28", "legacy"]  # legacy: the handshake of 2025-11-25 and earlier


def text_of(result: CallToolResult) -> str:
    """Return the single text block of a result."""
    (block,) = result.content
    assert isinstance(block, TextContent)
    return block.text


@pytest.mark.parametrize("mode", MODES)
async def test_lists_and_identity(store: FileNoteStore, mode: str) -> None:
    """Every tool, resource template, and prompt is listed; the version is reported."""
    async with Client(build_server(store), mode=mode) as client:
        tools = (await client.list_tools()).tools
        templates = (await client.list_resource_templates()).resource_templates
        assert (await client.list_resources()).resources == []
        assert (await client.list_prompts()).prompts == []
    assert [tool.name for tool in tools] == ["starter_search_notes", "starter_get_note"]
    assert [template.uri_template for template in templates] == ["starter://notes/{note_id}"]


async def test_legacy_revision(store: FileNoteStore) -> None:
    """The previous protocol revision is still served."""
    async with Client(build_server(store), mode="legacy") as client:
        assert client.protocol_version == "2025-11-25"
        assert client.server_info
        assert client.server_info.version


async def test_tool_definitions_follow_the_rules(store: FileNoteStore) -> None:
    """Names, schemas, and annotations of every tool."""
    async with Client(build_server(store)) as client:
        tools = (await client.list_tools()).tools
    for tool in tools:
        assert re.fullmatch(r"starter_[a-z0-9_]{1,56}", tool.name)
        assert tool.description
        for part in ("Use it ", "Do not use it ", "Returns at most ", "Example: {"):
            assert part in tool.description, (tool.name, part)
        assert tool.input_schema["additionalProperties"] is False
        assert all("description" in item for item in tool.input_schema["properties"].values())
        assert tool.output_schema
        assert "outcome" in tool.output_schema["properties"]
        assert tool.annotations
        assert tool.annotations.read_only_hint is True


@pytest.mark.parametrize("mode", MODES)
async def test_valid_calls(store: FileNoteStore, mode: str) -> None:
    """Results are structured and repeated as text; pages and parts continue."""
    async with Client(build_server(store), mode=mode) as client:
        arguments: dict[str, Any] = {"query": "apple", "limit": 50, "response_format": "detailed"}
        first = await client.call_tool("starter_search_notes", arguments)
        assert first.structured_content is not None
        assert json.loads(text_of(first)) == first.structured_content
        assert first.structured_content["outcome"] == "more_available"
        assert first.structured_content["matches"][0]["excerpt"] == "The word apple is here."
        cursor = first.structured_content["next_cursor"]
        second = await client.call_tool("starter_search_notes", {**arguments, "cursor": cursor})
        assert second.structured_content is not None
        assert second.structured_content["outcome"] == "complete"
        assert len(second.structured_content["matches"]) == 10

        note = await client.call_tool("starter_get_note", {"note_id": "long"})
        assert note.structured_content is not None
        assert len(note.structured_content["text"]) == core.MAX_TEXT_CHARACTERS
        assert note.structured_content["next_start_character"] == core.MAX_TEXT_CHARACTERS


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(
    ("tool", "arguments", "code", "names"),
    [
        ("starter_search_notes", {}, "invalid_arguments", "query"),
        ("starter_search_notes", {"query": "a", "limit": 51}, "invalid_arguments", "51"),
        ("starter_search_notes", {"query": "a", "limt": 5}, "invalid_arguments", "limt"),
        ("starter_search_notes", {"query": " "}, "empty_query", "query"),
        ("starter_search_notes", {"query": "a", "cursor": "zz"}, "invalid_cursor", "zz"),
        ("starter_get_note", {"note_id": "nope"}, "unknown_note", "nope"),
        ("starter_get_note", {"note_id": "../x"}, "unknown_note", "../x"),
        ("starter_get_note", {"note_id": "long", "start_character": -1}, "invalid_arguments", "-1"),
        (
            "starter_get_note",
            {"note_id": "long", "start_character": 99_999},
            "start_out_of_range",
            "99999",
        ),
    ],
)
async def test_invalid_calls(  # noqa: PLR0913, PLR0917  # one argument per column of the table
    store: FileNoteStore, mode: str, tool: str, arguments: dict[str, Any], code: str, names: str
) -> None:
    """The model gets a result it can act on, not a protocol error."""
    async with Client(build_server(store), mode=mode) as client:
        result = await client.call_tool(tool, arguments)
    assert result.is_error
    assert text_of(result).startswith(f"{code}: ")
    assert names in text_of(result)


async def test_cursor_belongs_to_its_query(store: FileNoteStore) -> None:
    """A cursor of another query is refused."""
    async with Client(build_server(store)) as client:
        page = await client.call_tool("starter_search_notes", {"query": "apple", "limit": 5})
        assert page.structured_content is not None
        cursor = page.structured_content["next_cursor"]
        other = await client.call_tool("starter_search_notes", {"query": "x", "cursor": cursor})
    assert text_of(other).startswith("invalid_cursor: ")


async def test_resource(store: FileNoteStore) -> None:
    """A note is readable by URI, capped, and an unknown one is an error."""
    async with Client(build_server(store)) as client:
        (content,) = (await client.read_resource("starter://notes/long")).contents
        assert "[Cut." in content.model_dump()["text"]
        with pytest.raises(MCPError, match="unknown_note"):
            await client.read_resource("starter://notes/nope")


class SlowStore:
    """A store whose notes never arrive."""

    def __init__(self) -> None:
        """Count started and cancelled reads."""
        self.started = anyio.Event()
        self.cancelled = anyio.Event()

    async def list_ids(self) -> list[str]:
        """Return one ID."""
        return ["a"]

    async def load(self, note_id: str) -> core.Note | None:
        """Wait until cancelled."""
        self.started.set()
        try:
            await anyio.sleep_forever()
        finally:
            self.cancelled.set()
        return None


async def test_progress_and_cancellation(tmp_path: Path) -> None:
    """Progress reaches the caller; a cancelled call stops its work."""
    for number in range(101):
        (tmp_path / f"n{number}.md").write_text("x", encoding="utf-8")
    seen: list[float] = []

    async def on_progress(progress: float, total: float | None, message: str | None) -> None:
        assert (total, message) == (101, None)
        seen.append(progress)

    async with Client(build_server(FileNoteStore(tmp_path))) as client:
        await client.call_tool(
            "starter_search_notes", {"query": "x"}, progress_callback=on_progress
        )
    assert seen == [100]

    slow = SlowStore()
    async with Client(build_server(slow)) as client, anyio.create_task_group() as group:
        group.start_soon(client.call_tool, "starter_get_note", {"note_id": "a"})
        with anyio.fail_after(5):
            await slow.started.wait()
            group.cancel_scope.cancel()
    assert slow.cancelled.is_set()


async def test_timeout_is_a_result(monkeypatch: pytest.MonkeyPatch) -> None:
    """A call over its time limit ends with an error result."""
    server = build_server(SlowStore())
    tool = server._tool_manager.get_tool("starter_get_note")
    monkeypatch.setattr(tool, "timeout_seconds", 0.05)
    async with Client(server) as client:
        result = await client.call_tool("starter_get_note", {"note_id": "a"})
    assert result.is_error
    assert text_of(result).startswith("timeout: ")


async def test_crash_text_stays_on_the_server(
    store: FileNoteStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An unexpected exception does not reach the client."""

    async def crash(_note_id: str) -> core.Note | None:
        raise RuntimeError("password=hunter2")

    monkeypatch.setattr(store, "load", crash)
    async with Client(build_server(store)) as client:
        result = await client.call_tool("starter_get_note", {"note_id": "long"})
    assert result.is_error
    assert "hunter2" not in text_of(result)


def test_contract_files_are_current() -> None:
    """The golden fixtures and the tool reference match the server."""
    for path, text in contract.expected_files().items():
        assert (contract.ROOT / path).read_text(encoding="utf-8") == text, path
