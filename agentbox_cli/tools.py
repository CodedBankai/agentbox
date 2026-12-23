"""Execute AgentBox tools in disposable Docker containers."""

import os
from pathlib import Path
import subprocess
from time import monotonic
from uuid import uuid4

IMAGE = "python:3.12-slim"

READ_FILE = """
from pathlib import Path
import sys

text = Path(sys.argv[1]).read_text(encoding="utf-8")
sys.stdout.buffer.write(text.encode("utf-8"))
"""

WRITE_FILE = """
from pathlib import Path
import sys

path = Path(sys.argv[1])
path.parent.mkdir(parents=True, exist_ok=True)
path.write_bytes(sys.stdin.buffer.read())
print("File written.", end="")
"""


class ToolTimeout(Exception):
    """The tool exceeded its run deadline."""


def _remove_container(name: str) -> str | None:
    deadline = monotonic() + 5

    def docker(*args: str) -> subprocess.CompletedProcess:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError("cleanup deadline expired")
        return subprocess.run(
            ["docker", *args], capture_output=True, text=True, errors="replace",
            timeout=min(2, remaining), check=False,
        )

    def diagnostic(result: subprocess.CompletedProcess) -> str:
        return result.stderr.strip() or f"Docker exited with status {result.returncode}"

    reason = "cleanup deadline expired"
    for _ in range(2):
        removal_problem = ""
        try:
            removal = docker("rm", "-f", name)
            if removal.returncode:
                removal_problem = diagnostic(removal)
        except (OSError, subprocess.TimeoutExpired) as error:
            removal_problem = str(error)

        try:
            observed = docker("container", "ls", "--all", "--filter", f"name=^/{name}$",
                              "--format", "{{.Names}}")
        except (OSError, subprocess.TimeoutExpired) as error:
            reason = str(error)
        else:
            if observed.returncode:
                reason = diagnostic(observed)
            elif name not in observed.stdout.splitlines():
                return None
            else:
                reason = "container is still present"
        if removal_problem:
            reason = f"{reason} (force removal: {removal_problem})"
        if monotonic() >= deadline:
            break

    return f"Docker cleanup could not be confirmed for {name}: {reason}"



def run_command(
    workspace: Path,
    command: list[str],
    timeout: float,
    content: str | None = None,
) -> str:
    name = f"agentbox-{uuid4().hex}"
    docker = [
        "docker", "run", "--rm", "--pull=never", "--name", name,
        "--network=none", "--read-only", "--cap-drop=ALL",
        "--security-opt=no-new-privileges", "--pids-limit=64",
        "--memory=256m", "--cpus=1", "--user", f"{os.getuid()}:{os.getgid()}",
        "--mount", f"type=bind,source={workspace},target=/workspace",
        "--workdir=/workspace",
    ]
    if content is not None:
        docker.append("--interactive")
    docker.extend(["--entrypoint", command[0], IMAGE, *command[1:]])

    try:
        result = subprocess.run(
            docker,
            input=content.encode("utf-8") if content is not None else None,
            stdin=subprocess.DEVNULL if content is None else None,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        cleanup_error = _remove_container(name)
        message = "Error: time budget exhausted"
        if cleanup_error:
            message += f"\n{cleanup_error}"
        raise ToolTimeout(message) from error
    except KeyboardInterrupt:
        _remove_container(name)
        raise

    output = result.stdout.decode("utf-8", errors="replace")
    if result.returncode:
        return f"Error: command exited with status {result.returncode}\n{output}"
    return output


def execute(name: str, args: dict, target: Path | list[str], workspace: Path, timeout: float) -> str:
    if name == "shell":
        return run_command(workspace, target, timeout)

    relative = target.relative_to(workspace).as_posix()
    if name == "read_file":
        return run_command(workspace, ["python3", "-I", "-c", READ_FILE, relative], timeout)
    return run_command(
        workspace, ["python3", "-I", "-c", WRITE_FILE, relative], timeout, args["content"],
    )
