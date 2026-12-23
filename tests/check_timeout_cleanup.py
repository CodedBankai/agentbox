"""Verify a timed-out tool container is removed on Ubuntu with Docker."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest
from unittest.mock import patch
from uuid import uuid4

from agentbox_cli.scripted import run_script
from agentbox_cli.tools import _remove_container


ROOT = Path(__file__).resolve().parents[1]
# A test-only UUID lets Docker queries target this run's container exclusively.
LAUNCHER = """
import sys
from unittest.mock import patch
from uuid import UUID

from agentbox_cli.cli import main

container_id = UUID(sys.argv.pop(1))
with patch("agentbox_cli.tools.uuid4", return_value=container_id):
    raise SystemExit(main())
"""


class TimeoutCleanup(unittest.TestCase):
    def test_cleanup_accepts_verified_absence_after_auto_removal(self):
        gone = subprocess.CompletedProcess([], 1, "", "No such container")
        verified = subprocess.CompletedProcess([], 0, "", "")
        with patch("agentbox_cli.tools.subprocess.run", side_effect=[gone, verified]):
            self.assertIsNone(_remove_container("agentbox-test"))

    def test_failed_docker_query_cannot_prove_absence(self):
        unavailable = subprocess.CompletedProcess([], 1, "", "daemon unavailable")
        with patch("agentbox_cli.tools.subprocess.run", return_value=unavailable):
            message = _remove_container("agentbox-test")
        self.assertIn("could not be confirmed", message)
        self.assertIn("daemon unavailable", message)

    def test_unconfirmed_cleanup_keeps_budget_status_and_reports_reason(self):
        task = {
            "workspace_files": {},
            "script": [{"tool_call": {"name": "shell", "args": {"command": "sleep 30"}}}],
        }
        policy = {
            "tools": {
                "allowed": ["shell"], "shell": {"allowed_commands": ["sleep"]},
                "require_approval": [],
            },
            "budget": {"max_tool_calls": 2, "max_seconds": 7},
        }
        timed_out = subprocess.TimeoutExpired(["docker", "run"], 7)
        unavailable = subprocess.CompletedProcess([], 1, "", "daemon unavailable")
        with TemporaryDirectory() as workspace:
            with patch("agentbox_cli.scripted.mkdtemp", return_value=workspace), patch(
                "agentbox_cli.tools.subprocess.run", side_effect=[timed_out, *([unavailable] * 4)],
            ):
                trace = run_script(task, policy)
        self.assertEqual(trace["status"], "budget_exceeded")
        result = trace["steps"][-1]["result"]
        self.assertIn("time budget exhausted", result)
        self.assertIn("cleanup could not be confirmed", result)
        self.assertIn("daemon unavailable", result)

    def test_timeout_removes_running_container(self):
        container_id = uuid4()
        name = f"agentbox-{container_id.hex}"
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            task = root / "task.json"
            policy = root / "policy.yaml"
            trace = root / "trace.json"
            task.write_text(json.dumps({
                "task": "Test timeout cleanup",
                "workspace_files": {},
                "script": [
                    {"tool_call": {"name": "shell", "args": {"command": "sleep 30"}}},
                    {"text": "This step must not run."},
                ],
            }), encoding="utf-8")
            policy.write_text(json.dumps({
                "tools": {
                    "allowed": ["shell"], "shell": {"allowed_commands": ["sleep"]},
                    "require_approval": [],
                },
                "budget": {"max_tool_calls": 2, "max_seconds": 7},
            }), encoding="utf-8")

            def containers(*flags):
                return subprocess.check_output(
                    ["docker", "container", "ls", *flags, "--filter", f"name=^/{name}$",
                     "--no-trunc", "--format", "{{.ID}}"],
                    text=True, timeout=4,
                ).splitlines()

            process = subprocess.Popen(
                [sys.executable, "-c", LAUNCHER, container_id.hex,
                 "run", "--task", task, "--policy", policy, "--out", trace],
                cwd=ROOT, env={**os.environ, "TMPDIR": temporary}, stdin=subprocess.DEVNULL,
            )
            try:
                deadline = monotonic() + 6
                running = containers()
                while not running and process.poll() is None and monotonic() < deadline:
                    sleep(0.1)
                    running = containers()
                self.assertEqual(len(running), 1, "Never observed the test container running")
                print(f"Observed running container {running[0][:12]} ({name})", flush=True)
                self.assertEqual(process.wait(timeout=13), 0)
                data = json.loads(trace.read_text(encoding="utf-8"))
                self.assertEqual(data["status"], "budget_exceeded")
                self.assertEqual(data["steps"][-1]["type"], "tool_result")
                self.assertEqual(data["steps"][-1]["result"], "Error: time budget exhausted")
                remaining = subprocess.check_output(
                    ["docker", "container", "ls", "--all", "--filter", f"id={running[0]}",
                     "--format", "{{.ID}}"],
                    text=True, timeout=4,
                )
                self.assertEqual(remaining.strip(), "", "Test container still exists")
                print(f"Confirmed container {running[0][:12]} removed after timeout", flush=True)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
                if containers("--all"):
                    subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
