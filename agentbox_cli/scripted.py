"""Process the predefined turns of an AgentBox task."""

from pathlib import Path
from tempfile import mkdtemp
from time import monotonic

from agentbox_cli.policy import Decision, decide, request_approval, workspace_path
from agentbox_cli.tools import ToolTimeout, execute
from agentbox_cli.trace import Trace


def run_script(task: dict, policy: dict) -> dict:
    trace = Trace()
    try:
        status = _run(task, policy, trace)
    except KeyboardInterrupt:
        status = "stopped"
        trace.record("run_end", reason="run interrupted")
    except (OSError, ValueError) as error:
        status = "error"
        trace.record("run_end", reason=str(error))
    return trace.finish(status)


def _run(task: dict, policy: dict, trace: Trace) -> str:
    budget = policy["budget"]
    deadline = monotonic() + min(budget["max_seconds"], 2**31 - 1)
    workspace = Path(mkdtemp(prefix="agentbox-")).resolve()
    trace.workspace = workspace
    for relative, content in task["workspace_files"].items():
        if monotonic() >= deadline:
            break
        path = workspace_path(workspace, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


    calls = 0
    status = "completed"
    for turn in task["script"]:
        if calls >= budget["max_tool_calls"] or monotonic() >= deadline:
            status = "budget_exceeded"
            break
        if "text" in turn:
            trace.record("llm", output=turn["text"])
            continue

        call = turn["tool_call"]
        name, args = call["name"], call["args"]
        call_step = trace.record("tool_call", caller="scripted_agent", tool=name, args=args)
        calls += 1

        decision = decide(name, args, workspace, policy["tools"])
        if decision.status == "needs_approval" and monotonic() < deadline:
            trace.record("policy_decision", tool_call_step=call_step, decision=decision.status, reason=decision.reason)
            decision = request_approval(name, args, decision, deadline)

        remaining = deadline - monotonic()
        if remaining <= 0:
            status = "budget_exceeded"
            if decision.status != "blocked":
                decision = Decision("blocked", "time budget exhausted")

        trace.record("policy_decision", tool_call_step=call_step, decision=decision.status, reason=decision.reason)
        if decision.status == "allowed" and decision.target is not None:
            try:
                result = execute(name, args, decision.target, workspace, remaining)
            except ToolTimeout as error:
                status = "budget_exceeded"
                result = str(error)
            except (OSError, ValueError) as error:
                result = f"Error: {error}"
        else:
            result = f"Error: {decision.reason}"

        trace.record("tool_result", tool_call_step=call_step, result=result)
        if status == "budget_exceeded":
            break

    if monotonic() >= deadline:
        status = "budget_exceeded"
    return status
