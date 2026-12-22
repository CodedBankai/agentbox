"""Record and write the host-side trace of an AgentBox run."""

import json
from pathlib import Path


class Trace:
    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace
        self.steps: list[dict] = []

    def record(self, event_type: str, **fields: object) -> None:
        self.steps.append({"step": len(self.steps) + 1, "type": event_type, **fields})

    def finish(self, status: str) -> dict:
        return {"status": status, "workspace": str(self.workspace), "steps": self.steps}


def write_trace(path: Path, trace: dict) -> None:
    path.write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")
