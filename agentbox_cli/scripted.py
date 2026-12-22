"""Process the predefined turns of an AgentBox task."""

from pathlib import Path
from subprocess import TimeoutExpired
from tempfile import mkdtemp
from time import monotonic

from agentbox_cli.policy import Decision, decide, request_approval, workspace_path
from agentbox_cli.tools import execute


def record_decision(steps: list[dict], decision: Decision) -> None:
    steps.append({
        "type": "policy_decision",
        "decision": decision.status,
        "reason": decision.reason,
    })


def run_script(task: dict, policy: dict) -> dict:
    budget = policy["budget"]
    deadline = monotonic() + min(budget["max_seconds"], 2**31 - 1)
    workspace = Path(mkdtemp(prefix="agentbox-")).resolve()
    for relative, content in task["workspace_files"].items():
        if monotonic() >= deadline:
            break
        path = workspace_path(workspace, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    steps = []
    calls = 0
    status = "completed"
    for turn in task["script"]:
        if calls >= budget["max_tool_calls"] or monotonic() >= deadline:
            status = "budget_exceeded"
            break
        if "text" in turn:
            steps.append({"type": "llm", "output": turn["text"]})
            continue

        call = turn["tool_call"]
        name, args = call["name"], call["args"]
        steps.append({"type": "tool_call", "tool": name, "args": args})
        calls += 1

        decision = decide(name, args, workspace, policy["tools"])
        if decision.status == "needs_approval" and monotonic() < deadline:
            record_decision(steps, decision)
            decision = request_approval(name, args, decision, deadline)

        remaining = deadline - monotonic()
        if remaining <= 0:
            status = "budget_exceeded"
            if decision.status != "blocked":
                decision = Decision("blocked", "time budget exhausted")

        record_decision(steps, decision)
        if decision.status == "allowed" and decision.target is not None:
            try:
                result = execute(name, args, decision.target, workspace, remaining)
            except TimeoutExpired:
                status = "budget_exceeded"
                result = "Error: time budget exhausted"
            except (OSError, ValueError) as error:
                result = f"Error: {error}"
        else:
            result = f"Error: {decision.reason}"

        steps.append({"type": "tool_result", "result": result})
        if status == "budget_exceeded":
            break

    if monotonic() >= deadline:
        status = "budget_exceeded"
    return {
        "status": status,
        "workspace": str(workspace),
        "steps": [{"step": number, **event} for number, event in enumerate(steps, start=1)],
    }
