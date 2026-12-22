"""Process the predefined turns of an AgentBox task."""

from pathlib import Path
from subprocess import TimeoutExpired
from tempfile import mkdtemp
from time import monotonic

from agentbox_cli.tools import check_call, execute, workspace_path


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
        decision = "blocked"
        try:
            if calls > budget["max_tool_calls"]:
                status = "budget_exceeded"
                raise ValueError("tool-call budget exhausted")
            target = check_call(name, args, workspace, policy["tools"])
            if name in policy["tools"]["require_approval"]:
                decision = "needs_approval"
                raise ValueError("human approval is unavailable")
            remaining = deadline - monotonic()
            if remaining <= 0:
                status = "budget_exceeded"
                raise ValueError("time budget exhausted")
        except (OSError, ValueError, RuntimeError) as error:
            reason = str(error)
            result = f"Error: {reason}"
        else:
            decision, reason = "allowed", "tool passed policy checks"
            try:
                result = execute(name, args, target, workspace, remaining)
            except TimeoutExpired:
                status = "budget_exceeded"
                result = "Error: time budget exhausted"
            except (OSError, ValueError) as error:
                result = f"Error: {error}"

        steps.append({"type": "policy_decision", "decision": decision, "reason": reason})
        steps.append({"type": "tool_result", "result": result})
        if status == "budget_exceeded" or monotonic() >= deadline:
            status = "budget_exceeded"
            break

    return {
        "status": status,
        "workspace": str(workspace),
        "steps": [{"step": number, **event} for number, event in enumerate(steps, start=1)],
    }
