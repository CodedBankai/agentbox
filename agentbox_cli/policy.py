"""Decide whether a tool call may execute."""

from dataclasses import dataclass
from pathlib import Path
import shlex


@dataclass(frozen=True)
class Decision:
    status: str
    reason: str
    target: Path | list[str] | None = None


TOOL_ARGS = {
    "read_file": {"path"},
    "write_file": {"path", "content"},
    "shell": {"command"},
}


def workspace_path(workspace: Path, value: str) -> Path:
    path = Path(value)
    if not path.parts or path.is_absolute() or ".." in path.parts or "\0" in value:
        raise ValueError("expected a workspace-relative file path")
    target = (workspace / path).resolve()
    if not target.is_relative_to(workspace) or target == workspace:
        raise ValueError("path is outside the workspace")
    if target.exists() and not target.is_file():
        raise ValueError("path must refer to a regular file")
    return target


def _validate_call(name: str, args: dict, workspace: Path, policy: dict) -> Path | list[str]:
    if name not in TOOL_ARGS or name not in policy["allowed"]:
        raise ValueError("tool is not allowed")
    if args.keys() != TOOL_ARGS[name] or not all(isinstance(value, str) for value in args.values()):
        raise ValueError("invalid tool arguments")
    if name != "shell":
        return workspace_path(workspace, args["path"])
    if "\0" in args["command"]:
        raise ValueError("invalid shell command")
    command = shlex.split(args["command"])
    if not command or "/" in command[0] or command[0] not in policy["shell"]["allowed_commands"]:
        raise ValueError("command is not allowed")
    return command


def decide(name: str, args: dict, workspace: Path, tools: dict) -> Decision:
    try:
        target = _validate_call(name, args, workspace, tools)
    except (OSError, ValueError, RuntimeError) as error:
        return Decision("blocked", str(error))
    if name in tools["require_approval"]:
        return Decision("needs_approval", "human approval is unavailable")
    return Decision("allowed", "tool passed policy checks", target)
