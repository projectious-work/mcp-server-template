"""Starts the server on stdio."""

import os
import sys
from pathlib import Path

from starter_mcp.files import FileNoteStore
from starter_mcp.server import build_server

FOLDER_VARIABLE = "STARTER_NOTES_DIR"
EXIT_USAGE = 2


def main() -> None:
    """Read the configuration and serve until stdin closes."""
    value = os.environ.get(FOLDER_VARIABLE, "")
    folder = Path(value)
    if not value or not folder.is_dir():
        print(
            f"starter-mcp: {FOLDER_VARIABLE} is {value!r}, not an existing folder. "
            "Set it to the folder that holds the notes.",
            file=sys.stderr,
        )
        sys.exit(EXIT_USAGE)
    build_server(FileNoteStore(folder)).run("stdio")


if __name__ == "__main__":
    main()
