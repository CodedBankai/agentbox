"""Process the predefined turns of an AgentBox task."""


def run_script(script: list[dict]) -> dict:
    steps = []
    for turn in script:
        if "text" in turn:
            steps.append({"type": "llm", "output": turn["text"]})
            continue

        call = turn["tool_call"]
        steps.append({"type": "tool_call", "tool": call["name"], "args": call["args"]})
        reason = "Tool execution is not implemented yet."
        steps.append({"type": "policy_decision", "decision": "blocked", "reason": reason})
        steps.append({"type": "tool_result", "result": reason})

    return {
        "status": "completed",
        "steps": [{"step": number, **event} for number, event in enumerate(steps, start=1)],
    }
