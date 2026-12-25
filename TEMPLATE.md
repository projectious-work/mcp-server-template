# Template for a new MCP server

A small working MCP server in Python. It searches a folder of Markdown notes.
Keep the frame, replace the notes. It meets the rules for MCP servers
(`ANI-053` to `ANI-071`) of the
[projectious.work standards](https://github.com/projectious-work/standards)
before you write the first line.

## Start a new server

You need [uv](https://docs.astral.sh/uv/) and git.

1. Create a repository from this template and clone it.
2. Give it your service name, for example `billing`. This renames the package,
   the tools, and the environment variable:

   ```sh
   uv run python scripts/rename.py billing
   uv sync
   sh scripts/check.sh
   ```

3. Install the standards ([how](https://github.com/projectious-work/standards#use-in-a-repository)).
4. Choose a licence. `LICENSE` is the one of the template.
5. Replace the example in the order of the skill `s-mcp-server`. The table says where.
6. Rewrite `README.md`, then delete this file.

| Step of `ANI-071` | File | What you do |
|---|---|---|
| 1, 3 | `src/starter_mcp/core.py`, `tests/test_core.py` | Write your use cases and their tests. No MCP here. |
| 3 | `src/starter_mcp/files.py` | Replace the file store with your data source. |
| 4 | `evals/tasks.toml`, `evals/notes/` | Write realistic tasks with one checkable answer each. |
| 5, 6 | `src/starter_mcp/server.py` | Define your tools and resources. |
| 5, 9 | `tests/fixtures/mcp/`, `docs/tools.md` | Never edit. Run `uv run python scripts/contract.py` and review the difference. |
| 7 | `tests/test_server.py`, `tests/test_stdio.py` | Adapt the calls, valid and invalid. |
| 7 | `tests/corpus/injection.toml` | Keep it while your tools return text that others wrote. |
| 8 | `evals/run.py` | Run the evaluation. |

`src/starter_mcp/strict_tool.py` stays as it is: it refuses unknown arguments,
limits the time of a call, and turns failures into results that name the next step.

Not included, because the example only reads: tools that change something. They
also need a command line interface over the same use cases, authorization, and
recovery (skill `s-agent-interfaces`). A remote server needs a threat model
first (`ANI-048`).
