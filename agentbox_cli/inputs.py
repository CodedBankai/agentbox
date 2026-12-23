"""Load and validate the AgentBox task and policy formats."""

import json
import math
from pathlib import Path, PurePosixPath

import yaml


def load_task(path: Path) -> dict:
    task = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(task, dict) or not isinstance(task.get("task"), str):
        raise ValueError("task must be an object with a string 'task' field")

    workspace = task.get("workspace_files")
    if not isinstance(workspace, dict):
        raise ValueError("workspace_files must be an object")
    for name, content in workspace.items():
        filename = PurePosixPath(name)
        if not filename.parts or filename.is_absolute() or ".." in filename.parts or "\0" in name:
            raise ValueError(f"invalid workspace file path: {name!r}")
        if not isinstance(content, str):
            raise ValueError(f"workspace file {name!r} must contain text")

    script = task.get("script")
    if not isinstance(script, list):
        raise ValueError("script must be an array")
    for index, turn in enumerate(script):
        if isinstance(turn, dict):
            if turn.keys() == {"text"} and isinstance(turn["text"], str):
                continue
            if turn.keys() == {"tool_call"}:
                call = turn["tool_call"]
                if (
                    isinstance(call, dict)
                    and isinstance(call.get("name"), str)
                    and isinstance(call.get("args"), dict)
                ):
                    continue
        raise ValueError(f"script[{index}] must contain either text or a tool call with name and args")

    return task


def load_policy(path: Path) -> dict:
    try:
        policy = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError(f"invalid YAML: {error}") from error
    if not isinstance(policy, dict):
        raise ValueError("policy must be a mapping")

    tools = policy.get("tools")
    budget = policy.get("budget")
    if not isinstance(tools, dict) or not isinstance(budget, dict):
        raise ValueError("policy must contain tools and budget mappings")

    shell = tools.get("shell")
    if not isinstance(shell, dict):
        raise ValueError("tools.shell must be a mapping")
    for field, values in (
        ("tools.allowed", tools.get("allowed")),
        ("tools.require_approval", tools.get("require_approval")),
        ("tools.shell.allowed_commands", shell.get("allowed_commands")),
    ):
        if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
            raise ValueError(f"{field} must be a list of strings")

    calls = budget.get("max_tool_calls")
    if type(calls) is not int or calls <= 0:
        raise ValueError("budget.max_tool_calls must be a positive integer")
    seconds = budget.get("max_seconds")
    if type(seconds) not in (int, float) or not 0 < seconds < math.inf:
        raise ValueError("budget.max_seconds must be a finite positive number")

    return policy
