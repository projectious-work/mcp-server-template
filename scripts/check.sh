#!/bin/sh
# The local gate. Every change passes it before a merge.
set -eu
cd "$(dirname "$0")/.."
uv lock --check
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/contract.py --check
uv run pytest -q
