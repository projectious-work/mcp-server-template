"""Note store that reads Markdown files from one folder."""

import asyncio
import re
from collections.abc import Sequence
from pathlib import Path

from starter_mcp.core import Note

NOTE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,99}")
MAX_FILE_BYTES = 1_000_000


class FileNoteStore:
    """Every `<note-id>.md` file directly in `folder` is a note.

    Symbolic links, files over 1 MB, and names that are not a note ID are left out.
    """

    def __init__(self, folder: Path) -> None:
        """Remember the folder. Nothing is read before the first request."""
        self._folder = folder

    async def list_ids(self) -> Sequence[str]:
        """Return the ID of every note, sorted."""
        return await asyncio.to_thread(self._list_ids)

    async def load(self, note_id: str) -> Note | None:
        """Return one note, or None when the ID is unknown."""
        return await asyncio.to_thread(self._load, note_id)

    def _list_ids(self) -> list[str]:
        return sorted(p.stem for p in self._folder.glob("*.md") if self._is_note(p))

    def _load(self, note_id: str) -> Note | None:
        # Check the ID before it becomes a path, so that it cannot leave the folder.
        if NOTE_ID.fullmatch(note_id) is None:
            return None
        path = self._folder / f"{note_id}.md"
        if not self._is_note(path):
            return None
        text = path.read_text(encoding="utf-8", errors="replace")
        first, _, rest = text.partition("\n")
        if first.startswith("# "):
            return Note(note_id, first[2:].strip(), rest.strip())
        return Note(note_id, note_id, text.strip())

    @staticmethod
    def _is_note(path: Path) -> bool:
        return (
            NOTE_ID.fullmatch(path.stem) is not None
            and path.is_file()
            and not path.is_symlink()
            and path.stat().st_size <= MAX_FILE_BYTES
        )
