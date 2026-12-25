"""Use cases without MCP and without files."""

from collections.abc import Sequence

import pytest

from starter_mcp import core

pytestmark = pytest.mark.anyio


class MemoryStore:
    """Notes in a dictionary."""

    def __init__(self, texts: dict[str, str]) -> None:
        """Keep the texts by note ID."""
        self.texts = texts

    async def list_ids(self) -> Sequence[str]:
        """Return the sorted IDs."""
        return sorted(self.texts)

    async def load(self, note_id: str) -> core.Note | None:
        """Return the note, titled like its ID."""
        text = self.texts.get(note_id)
        return None if text is None else core.Note(note_id, note_id.upper(), text)


async def no_progress(_done: int, _total: int) -> None:
    """Ignore progress."""


async def test_search_ignores_case_and_pages() -> None:
    """Pages do not overlap, and the last one has no next offset."""
    store = MemoryStore({"a": "Apple", "b": "pear", "c": "green APPLE"})
    first = await core.search_notes(store, " apple ", offset=0, limit=1, progress=no_progress)
    assert [m.note_id for m in first.matches] == ["a"]
    assert (first.total, first.next_offset) == (2, 1)
    second = await core.search_notes(store, "apple", offset=1, limit=1, progress=no_progress)
    assert [m.excerpt for m in second.matches] == ["green APPLE"]
    assert second.next_offset is None


async def test_search_finds_titles_and_caps_the_excerpt() -> None:
    """A match in the title shows the first line, shortened."""
    store = MemoryStore({"plan": "y" * 500})
    page = await core.search_notes(store, "plan", offset=0, limit=5, progress=no_progress)
    assert page.matches[0].excerpt == "y" * core.MAX_EXCERPT_CHARACTERS


async def test_search_reports_progress() -> None:
    """Every 100 notes one report is sent."""
    seen: list[tuple[int, int]] = []

    async def progress(done: int, total: int) -> None:
        seen.append((done, total))

    store = MemoryStore({f"n{number}": "" for number in range(250)})
    await core.search_notes(store, "x", offset=0, limit=5, progress=progress)
    assert seen == [(100, 250), (200, 250)]


async def test_empty_query_is_refused() -> None:
    """Spaces are not a query."""
    with pytest.raises(core.UseCaseError, match=r"^empty_query: "):
        await core.search_notes(MemoryStore({}), "  ", offset=0, limit=5, progress=no_progress)


async def test_read_in_parts() -> None:
    """The parts of a long note join to the whole text."""
    text = "0123456789" * 2_500
    store = MemoryStore({"long": text})
    parts: list[str] = []
    start: int | None = 0
    while start is not None:
        part = await core.read_note(store, "long", start=start)
        assert len(part.text) <= core.MAX_TEXT_CHARACTERS
        parts.append(part.text)
        start = part.next_start
    assert len(parts) == 3
    assert "".join(parts) == text


@pytest.mark.parametrize(
    ("note_id", "start", "code"), [("none", 0, "unknown_note"), ("a", 5, "start_out_of_range")]
)
async def test_read_errors_name_the_next_step(note_id: str, start: int, code: str) -> None:
    """Errors carry a code, the input, and a next step."""
    with pytest.raises(core.UseCaseError) as caught:
        await core.read_note(MemoryStore({"a": "short"}), note_id, start=start)
    assert caught.value.code == code
    assert caught.value.next_step
