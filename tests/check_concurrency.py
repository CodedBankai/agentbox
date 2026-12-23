"""Verify three concurrent AgentBox runs on Ubuntu with Docker."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


AGENTBOX = Path(__file__).resolve().parents[1] / "agentbox"
POLICY = """\
tools:
  allowed: [read_file, write_file, shell]
  shell:
    allowed_commands: [ls]
  require_approval: []
budget:
  max_tool_calls: 3
  max_seconds: 30
"""


def run_agent(directory: Path, index: int) -> Path:
    agent = f"agent-{index}"
    seed = f"{agent}.txt"
    task = directory / f"{agent}.json"
    output = directory / f"{agent}-trace.json"
    task.write_text(json.dumps({
        "task": agent,
        "workspace_files": {seed: agent},
        "script": [
            {"text": agent},
            {"tool_call": {"name": "read_file", "args": {"path": seed}}},
            {"tool_call": {"name": "write_file", "args": {"path": "result.txt", "content": agent}}},
            {"tool_call": {"name": "shell", "args": {"command": "ls -1"}}},
        ],
    }), encoding="utf-8")

    subprocess.run(
        [AGENTBOX, "run", "--task", task, "--policy", directory / "policy.yaml", "--out", output],
        stdin=subprocess.DEVNULL,
        env={**os.environ, "TMPDIR": str(directory)},
        timeout=60,
        check=True,
    )

    trace = json.loads(output.read_text(encoding="utf-8"))
    assert trace["status"] == "completed", trace
    steps = trace["steps"]
    assert [step["step"] for step in steps] == list(range(1, 11)), trace
    assert [step["output"] for step in steps if step["type"] == "llm"] == [agent], trace
    results = [step["result"] for step in steps if step["type"] == "tool_result"]
    assert results[:2] == [agent, "File written."], trace
    assert set(results[2].splitlines()) == {seed, "result.txt"}, trace

    workspace = Path(trace["workspace"])
    assert (workspace / "result.txt").read_text(encoding="utf-8") == agent, trace
    return workspace


def main() -> None:
    with TemporaryDirectory() as temporary:
        directory = Path(temporary).resolve()
        (directory / "policy.yaml").write_text(POLICY, encoding="utf-8")
        with ThreadPoolExecutor(max_workers=3) as pool:
            runs = [pool.submit(run_agent, directory, index) for index in range(1, 4)]
            assert len({run.result() for run in runs}) == 3
    print("Three concurrent runs passed workspace and trace isolation checks.")


if __name__ == "__main__":
    main()
