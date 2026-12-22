"""Execute the three AgentBox tools within a run's workspace."""

import os
from pathlib import Path
import shlex
import subprocess
from uuid import uuid4

IMAGE = "python:3.12-slim"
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


def check_call(name: str, args: dict, workspace: Path, policy: dict) -> Path | list[str]:
    if name not in TOOL_ARGS or name not in policy["allowed"]:
        raise ValueError("tool is not allowed")
    if args.keys() != TOOL_ARGS[name] or not all(isinstance(value, str) for value in args.values()):
        raise ValueError("invalid tool arguments")
    if name != "shell":
        return workspace_path(workspace, args["path"])
    command = shlex.split(args["command"])
    if not command or "/" in command[0] or command[0] not in policy["shell"]["allowed_commands"]:
        raise ValueError("command is not allowed")
    return command


def run_command(workspace: Path, command: list[str], timeout: float) -> str:
    name = f"agentbox-{uuid4().hex}"
    try:
        result = subprocess.run(
            [
                "docker", "run", "--rm", "--pull=never", "--name", name,
                "--network=none", "--read-only", "--cap-drop=ALL",
                "--security-opt=no-new-privileges", "--pids-limit=64",
                "--memory=256m", "--cpus=1", "--user", f"{os.getuid()}:{os.getgid()}",
                "--mount", f"type=bind,source={workspace},target=/workspace",
                "--workdir=/workspace", "--entrypoint", command[0], IMAGE, *command[1:],
            ],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        subprocess.run(
            ["docker", "rm", "-f", name], capture_output=True, timeout=5, check=False,
        )
        raise
    if result.returncode:
        return f"Error: command exited with status {result.returncode}\n{result.stdout}"
    return result.stdout


def execute(name: str, args: dict, target: Path | list[str], workspace: Path, timeout: float) -> str:
    if name == "read_file":
        return target.read_text(encoding="utf-8")
    if name == "write_file":
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(args["content"], encoding="utf-8")
        return "File written."
    return run_command(workspace, target, timeout)
