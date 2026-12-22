"""Process the predefined turns of an AgentBox task."""

from pathlib import Path
from subprocess import TimeoutExpired
from tempfile import mkdtemp
from time import monotonic

from agentbox_cli.policy import Decision, decide, workspace_path
from agentbox_cli.tools import execute


def run_script(task: dict, policy: dict) -> dict:
    budget = policy["budget"]
    deadline = monotonic() + min(budget["max_seconds"], 2**31 - 1)
    workspace = Path(mkdtemp(prefix="agentbox-")).resolve()
    for relative, content in task["workspace_files"].items():
        path = workspace_path(workspace, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    steps = []
    calls = 0
    status = "completed"
    for turn in task["script"]:
        if monotonic() >= deadline:
            status = "budget_exceeded"
            break
        if "text" in turn:
            steps.append({"type": "llm", "output": turn["text"]})
            continue

        call = turn["tool_call"]
        name, args = call["name"], call["args"]
        steps.append({"type": "tool_call", "tool": name, "args": args})
        calls += 1
        if calls > budget["max_tool_calls"]:
            status = "budget_exceeded"
            decision = Decision("blocked", "tool-call budget exhausted")
        else:
            decision = decide(name, args, workspace, policy["tools"])

        remaining = deadline - monotonic()
        if decision.target is not None and remaining <= 0:
            status = "budget_exceeded"
            decision = Decision("blocked", "time budget exhausted")

        steps.append({
            "type": "policy_decision",
            "decision": decision.status,
            "reason": decision.reason,
        })
        if decision.target is None:
            result = f"Error: {decision.reason}"
        else:
            try:
                result = execute(name, args, decision.target, workspace, remaining)
            except TimeoutExpired:
                status = "budget_exceeded"
                result = "Error: time budget exhausted"
            except (OSError, ValueError) as error:
                result = f"Error: {error}"

        steps.append({"type": "tool_result", "result": result})
        if status == "budget_exceeded" or monotonic() >= deadline:
            status = "budget_exceeded"
            break

    return {
        "status": status,
        "workspace": str(workspace),
        "steps": [{"step": number, **event} for number, event in enumerate(steps, start=1)],
    }
