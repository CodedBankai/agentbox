"""Check policy enforcement through the AgentBox CLI on Ubuntu with Docker."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


AGENTBOX = Path(__file__).resolve().parents[1] / "agentbox"
WRITE = {"tool_call": {"name": "write_file", "args": {"path": "notes.txt", "content": "updated"}}}


class PolicyChecks(unittest.TestCase):
    def run_case(self, script, *, allowed, approvals=(), max_calls=3):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        task = root / "task.json"
        policy = root / "policy.yaml"
        output = root / "trace.json"
        task.write_text(json.dumps({
            "task": self.id(),
            "workspace_files": {"notes.txt": "original"},
            "script": script,
        }), encoding="utf-8")
        policy.write_text(json.dumps({
            "tools": {
                "allowed": allowed,
                "shell": {"allowed_commands": ["mkdir"]},
                "require_approval": approvals,
            },
            "budget": {"max_tool_calls": max_calls, "max_seconds": 30},
        }), encoding="utf-8")
        subprocess.run(
            [AGENTBOX, "run", "--task", task, "--policy", policy, "--out", output],
            stdin=subprocess.DEVNULL,
            env={**os.environ, "TMPDIR": str(root)},
            timeout=60,
            check=True,
        )
        return json.loads(output.read_text(encoding="utf-8"))

    def assert_outcome(self, trace, status, decisions):
        self.assertEqual(trace["status"], status)
        self.assertEqual(
            [step["decision"] for step in trace["steps"] if step["type"] == "policy_decision"],
            decisions,
        )
        workspace = Path(trace["workspace"])
        self.assertEqual((workspace / "notes.txt").read_text(encoding="utf-8"), "original")
        return workspace

    def test_disallowed_write_preserves_file(self):
        trace = self.run_case([WRITE], allowed=["read_file"])
        self.assert_outcome(trace, "completed", ["blocked"])

    def test_shell_requires_interactive_approval(self):
        command = {"tool_call": {"name": "shell", "args": {"command": "mkdir approval-check"}}}
        trace = self.run_case([command], allowed=["shell"], approvals=["shell"])
        workspace = self.assert_outcome(trace, "completed", ["needs_approval", "blocked"])
        self.assertFalse((workspace / "approval-check").exists())

    def test_denial_counts_toward_call_limit(self):
        denied = {"tool_call": {"name": "read_file", "args": {"path": "notes.txt"}}}
        trace = self.run_case([denied, WRITE], allowed=["write_file"], max_calls=1)
        self.assert_outcome(trace, "budget_exceeded", ["blocked"])
        self.assertEqual(
            [step["tool"] for step in trace["steps"] if step["type"] == "tool_call"],
            ["read_file"],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
