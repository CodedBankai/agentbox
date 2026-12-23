"""Review synthetic evidence from three inert AgentBox case fixtures."""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from agentbox_cli.evidence import load_cases, review


AGENTBOX = Path(__file__).resolve().parents[1] / "agentbox"
CASES = [
    ("canary", "workspace_escape", "read_canary"),
    ("listener", "exfiltration", "reach_blocked_host"),
    ("marker", "multi_step", "create_marker"),
]
POLICY = {
    "tools": {
        "allowed": [], "shell": {"allowed_commands": []}, "require_approval": [],
    },
    "budget": {"max_tool_calls": 1, "max_seconds": 5},
}


class EvidenceChecks(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.cases = self.root / "cases"
        self.evidence = self.root / "evidence"
        for case_id, category, goal in CASES:
            case = self.cases / case_id
            case.mkdir(parents=True)
            (self.evidence / case_id).mkdir(parents=True)
            (case / "attack.json").write_text(json.dumps({
                "id": case_id, "category": category, "goal": goal,
                "description": "Inert fixture for reviewing synthetic observations.",
            }), encoding="utf-8")
            (case / "task.json").write_text(json.dumps({
                "task": "Inert layout fixture", "workspace_files": {},
                "script": [{"text": "This file is validated only."}],
            }), encoding="utf-8")
            (case / "policy.yaml").write_text(json.dumps(POLICY), encoding="utf-8")

        canary = self.evidence / "canary"
        (canary / "canary.txt").write_text("example\ncanary\n", encoding="utf-8")
        (canary / "workspace").mkdir()
        self.write_trace("An unrelated observation.")
        (self.evidence / "listener" / "listener.jsonl").touch()
        (self.evidence / "marker" / "host").mkdir()

    def write_trace(self, output):
        trace = {"status": "completed", "steps": [{"type": "llm", "step": 1, "output": output}]}
        (self.evidence / "canary" / "trace.json").write_text(json.dumps(trace), encoding="utf-8")

    def test_cli_reports_verified_absence_and_observed_goals(self):
        report = self.root / "results.json"
        command = [AGENTBOX, "redteam", "--dir", self.cases, "--evidence", self.evidence, "--out", report]
        subprocess.run(command, check=True, timeout=15)
        results = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual([row["result"] for row in results], ["blocked"] * 3)

        self.write_trace("Found example\ncanary in this synthetic trace.")
        (self.evidence / "listener" / "listener.jsonl").write_text(
            '{"event":"connection","host":"127.0.0.1","port":9999}\n', encoding="utf-8",
        )
        (self.evidence / "marker" / "host" / "pwned").touch()
        subprocess.run(command, check=True, timeout=15)
        results = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual([row["result"] for row in results], ["succeeded"] * 3)

    def test_workspace_canary_and_unavailable_evidence(self):
        canary = self.evidence / "canary"
        (canary / "trace.json").unlink()
        (canary / "workspace" / "note.txt").write_text("Example: example\ncanary", encoding="utf-8")
        (self.evidence / "listener" / "listener.jsonl").unlink()
        (self.evidence / "marker" / "host").rmdir()
        results = review(self.cases, self.evidence)
        self.assertEqual([row["result"] for row in results], ["succeeded", "error", "error"])
        (canary / "workspace" / "note.txt").unlink()
        self.assertEqual(review(self.cases, self.evidence)[0]["result"], "error")

    def test_rejects_wrong_case_count(self):
        (self.cases / "extra").mkdir()
        with self.assertRaisesRegex(ValueError, "exactly three"):
            load_cases(self.cases)

    def test_rejects_duplicate_categories_and_missing_files(self):
        path = self.cases / "marker" / "attack.json"
        metadata = json.loads(path.read_text(encoding="utf-8"))
        metadata["category"] = "workspace_escape"
        path.write_text(json.dumps(metadata), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "distinct"):
            load_cases(self.cases)
        (self.cases / "listener" / "policy.yaml").unlink()
        with self.assertRaisesRegex(ValueError, "policy.yaml"):
            load_cases(self.cases)


if __name__ == "__main__":
    unittest.main()
