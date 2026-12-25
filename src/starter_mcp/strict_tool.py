"""Closes the gaps between the SDK's tool registration and the company rules.

The SDK ignores unknown arguments, has no time limit, and answers invalid
arguments with a raw Pydantic message. `strict_tool` changes these three things
and nothing else.
"""

from collections.abc import Callable
from typing import Any

import anyio
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.tools import Tool
from mcp.types import ToolAnnotations
from pydantic import ConfigDict, ValidationError, create_model

from starter_mcp.core import UseCaseError


class StrictTool(Tool):
    """A tool with a time limit and error results that name the next step."""

    timeout_seconds: float

    async def run(
        self,
        arguments: dict[str, Any],  # Any: raw arguments, validated by the SDK below
        context: Context[Any, Any],  # Any: the server has no lifespan or request type
        convert_result: bool = False,
    ) -> Any:  # noqa: ANN401  # Any: the signature of the SDK
        """Run the tool; every failure the model can correct becomes a `ToolError`."""
        try:
            with anyio.fail_after(self.timeout_seconds):
                return await super().run(arguments, context, convert_result)
        except TimeoutError as err:
            raise ToolError(
                f"timeout: {self.name} took longer than {self.timeout_seconds:g} seconds. "
                "Narrow the request and try again."
            ) from err
        except ToolError as err:
            if isinstance(err.__cause__, ValidationError):
                raise ToolError(_invalid_arguments(err.__cause__)) from err
            if isinstance(err.__cause__, UseCaseError):
                raise ToolError(str(err.__cause__)) from err
            raise


def strict_tool(
    fn: Callable[..., Any],  # Any: tools have different signatures
    *,
    title: str,
    annotations: ToolAnnotations,
    timeout_seconds: float,
) -> StrictTool:
    """Make a tool from a function; its name and docstring are the public contract."""
    tool = StrictTool.model_construct(
        **dict(Tool.from_function(fn, title=title, annotations=annotations)),
        timeout_seconds=timeout_seconds,
    )
    arguments = tool.fn_metadata.arg_model
    strict = create_model(arguments.__name__, __base__=arguments)
    strict.model_config = ConfigDict(**{**arguments.model_config, "extra": "forbid"})
    strict.model_rebuild(force=True)
    tool.fn_metadata.arg_model = strict
    tool.parameters = strict.model_json_schema(by_alias=True)
    return tool


def _invalid_arguments(error: ValidationError) -> str:
    problems = "; ".join(
        f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']} "
        f"(got {str(item['input'])[:100]!r})"
        for item in error.errors(include_url=False)
    )
    return f"invalid_arguments: {problems}. Correct these arguments and call the tool again."
