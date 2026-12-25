"""Use cases of the server. This module knows nothing about MCP or files."""

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

MAX_MATCHES = 50
MAX_TITLE_CHARACTERS = 120
MAX_EXCERPT_CHARACTERS = 200
MAX_TEXT_CHARACTERS = 10_000
PROGRESS_INTERVAL = 100

type Progress = Callable[[int, int], Awaitable[None]]


class UseCaseError(Exception):
    """A failure the caller can correct.

    Attributes:
        code: Stable outcome code.
        cause: What went wrong, with the offending input.
        next_step: What the caller can do about it.
    """

    def __init__(self, code: str, cause: str, next_step: str) -> None:
        """Store the three parts and join them into the message."""
        super().__init__(f"{code}: {cause} {next_step}")
        self.code = code
        self.cause = cause
        self.next_step = next_step


@dataclass(frozen=True)
class Note:
    """One note as the store holds it."""

    note_id: str
    title: str
    text: str


@dataclass(frozen=True)
class Match:
    """One search hit."""

    note_id: str
    title: str
    excerpt: str


@dataclass(frozen=True)
class MatchPage:
    """One page of search hits; `next_offset` is None on the last page."""

    matches: tuple[Match, ...]
    total: int
    next_offset: int | None


@dataclass(frozen=True)
class NoteText:
    """A part of a note; `next_start` is None when the text ends here."""

    note_id: str
    title: str
    text: str
    total_characters: int
    next_start: int | None


class NoteStore(Protocol):
    """Where notes come from."""

    async def list_ids(self) -> Sequence[str]:
        """Return the ID of every note, sorted."""
        ...

    async def load(self, note_id: str) -> Note | None:
        """Return one note, or None when the ID is unknown."""
        ...


async def search_notes(
    store: NoteStore, query: str, *, offset: int, limit: int, progress: Progress
) -> MatchPage:
    """Find the notes whose title or text contains `query`, ignoring case."""
    needle = query.strip().casefold()
    if not needle:
        raise UseCaseError("empty_query", "query has no text.", "Send at least one word.")
    note_ids = await store.list_ids()
    matches: list[Match] = []
    for done, note_id in enumerate(note_ids):
        if done and done % PROGRESS_INTERVAL == 0:
            await progress(done, len(note_ids))
        note = await store.load(note_id)
        if note and needle in f"{note.title}\n{note.text}".casefold():
            title = note.title[:MAX_TITLE_CHARACTERS]
            matches.append(Match(note.note_id, title, _excerpt(note.text, needle)))
    end = offset + limit
    return MatchPage(
        matches=tuple(matches[offset:end]),
        total=len(matches),
        next_offset=end if end < len(matches) else None,
    )


async def read_note(store: NoteStore, note_id: str, *, start: int) -> NoteText:
    """Return the text of one note from character `start`, up to the size cap."""
    note = await store.load(note_id)
    if note is None:
        raise UseCaseError(
            "unknown_note", f"No note has the ID {note_id!r}.", "Search the notes for a valid ID."
        )
    if start and start >= len(note.text):
        raise UseCaseError(
            "start_out_of_range",
            f"start_character {start} is past the end; the note has {len(note.text)} characters.",
            "Use 0 or the next_start_character of an earlier result.",
        )
    end = start + MAX_TEXT_CHARACTERS
    return NoteText(
        note_id=note.note_id,
        title=note.title[:MAX_TITLE_CHARACTERS],
        text=note.text[start:end],
        total_characters=len(note.text),
        next_start=end if end < len(note.text) else None,
    )


def _excerpt(text: str, needle: str) -> str:
    """Return the line that contains `needle`, or the first line, shortened."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    hit = next((line for line in lines if needle in line.casefold()), lines[0] if lines else "")
    return hit[:MAX_EXCERPT_CHARACTERS]
