# starter-mcp

MCP server that searches a folder of Markdown notes. It only reads.

This repository is a template: [TEMPLATE.md](TEMPLATE.md) says how to make a new
server from it.

## Use the server

Check out a release tag and install exactly the versions of `uv.lock`:

```sh
uv sync --locked --no-dev
```

Register it in your MCP client. `STARTER_NOTES_DIR` is the folder with the notes:

```json
{
  "mcpServers": {
    "starter": {
      "command": "uv",
      "args": ["run", "--locked", "--no-dev", "--directory", "/path/to/starter-mcp", "starter-mcp"],
      "env": { "STARTER_NOTES_DIR": "${STARTER_NOTES_DIR}" }
    }
  }
}
```

Tools and resources: [docs/tools.md](docs/tools.md). Protocol revisions:
`2026-07-28` and `2025-11-25`, both tested.

## Work on it

| Command | What it does |
|---|---|
| `sh scripts/check.sh` | The local gate: lockfile, format, lint, types, contract, tests. |
| `uv run python scripts/contract.py` | Writes the fixtures and the tool reference. |
| `uv run python evals/run.py` | A model solves the tasks with this server only. Needs the `claude` command, signed in. Run it before each release and after a change to a tool name, description, or schema. |
