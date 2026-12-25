"""The file store reads its folder and nothing else."""

from pathlib import Path

import pytest

from starter_mcp import files
from starter_mcp.files import FileNoteStore

pytestmark = pytest.mark.anyio


async def test_title_and_text(tmp_path: Path) -> None:
    """The first heading is the title; without one the ID is."""
    (tmp_path / "a.md").write_text("# Title\n\nText\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("Text only", encoding="utf-8")
    store = FileNoteStore(tmp_path)
    a, b = await store.load("a"), await store.load("b")
    assert a is not None
    assert b is not None
    assert (a.title, a.text) == ("Title", "Text")
    assert (b.title, b.text) == ("b", "Text only")


@pytest.mark.parametrize("note_id", ["../secret", "/etc/passwd", "a/b", "", ".", "A", "a\n", "x.y"])
async def test_ids_never_leave_the_folder(tmp_path: Path, note_id: str) -> None:
    """An ID that is not a plain name is unknown."""
    (tmp_path / "secret.md").write_text("secret", encoding="utf-8")
    inner = tmp_path / "notes"
    inner.mkdir()
    assert await FileNoteStore(inner).load(note_id) is None


async def test_links_large_files_and_odd_names_are_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only regular files of a sensible size with a valid name are notes."""
    monkeypatch.setattr(files, "MAX_FILE_BYTES", 10)
    outside = tmp_path / "outside.md"
    outside.write_text("secret", encoding="utf-8")
    notes = tmp_path / "notes"
    notes.mkdir()
    (notes / "good.md").write_text("ok", encoding="utf-8")
    (notes / "large.md").write_text("x" * 11, encoding="utf-8")
    (notes / "Odd Name.md").write_text("ok", encoding="utf-8")
    (notes / "link.md").symlink_to(outside)
    store = FileNoteStore(notes)
    assert await store.list_ids() == ["good"]
    assert await store.load("link") is None
