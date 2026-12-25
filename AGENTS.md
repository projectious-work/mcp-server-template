# AGENTS.md

MCP server in Python. `README.md` says how to run it.

- `src/starter_mcp/core.py` imports neither MCP nor file code. `server.py` only
  translates between MCP and the use cases.
- Print nothing to stdout; it carries the protocol.
- After a change to a tool, run `uv run python scripts/contract.py` and review
  the difference in `tests/fixtures/mcp/`. Then run the evaluation.
- `sh scripts/check.sh` passes before every merge.
