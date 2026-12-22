"""Execute the three AgentBox tools within a run's workspace."""

import os
from pathlib import Path
import subprocess
from uuid import uuid4

IMAGE = "python:3.12-slim"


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
