"""Shared test data."""

from pathlib import Path

import pytest

from starter_mcp.files import FileNoteStore


@pytest.fixture
def anyio_backend() -> str:
    """Run async tests on asyncio, as the server does."""
    return "asyncio"


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A folder with 60 short notes and one long note."""
    for number in range(60):
        text = f"# Note {number}\n\nFirst line.\nThe word apple is here.\n"
        (tmp_path / f"note-{number:02}.md").write_text(text, encoding="utf-8")
    (tmp_path / "long.md").write_text("# Long\n\n" + "x" * 25_000, encoding="utf-8")
    return tmp_path


@pytest.fixture
def store(folder: Path) -> FileNoteStore:
    """The file store on `folder`."""
    return FileNoteStore(folder)
