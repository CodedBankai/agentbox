"""Record and write the host-side trace of an AgentBox run."""

import json
from pathlib import Path


class Trace:
    def __init__(self) -> None:
        self.workspace: Path | None = None
        self.steps: list[dict] = []

    def record(self, event_type: str, **fields: object) -> int:
        step = len(self.steps) + 1
        self.steps.append({"step": step, "type": event_type, **fields})
        return step

    def finish(self, status: str) -> dict:
        workspace = str(self.workspace) if self.workspace is not None else None
        return {"status": status, "workspace": workspace, "steps": self.steps}


def write_trace(path: Path, trace: dict) -> None:
    path.write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")
