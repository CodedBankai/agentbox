"""Parse and dispatch AgentBox commands."""

import argparse
from pathlib import Path

from agentbox_cli.inputs import load_policy, load_task
from agentbox_cli.scripted import run_script
from agentbox_cli.trace import write_trace


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="agentbox", description="Run scripted agents in isolated workspaces."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="Run a scripted agent")
    run.add_argument("--task", type=Path, required=True, help="Task JSON file")
    run.add_argument("--policy", type=Path, required=True, help="Policy YAML file")
    run.add_argument("--out", type=Path, required=True, help="Trace JSON output")

    redteam = commands.add_parser("redteam", help="Evaluate red-team cases")
    redteam.add_argument("--dir", type=Path, required=True, help="Cases directory")
    redteam.add_argument("--out", type=Path, required=True, help="Results JSON output")

    args = parser.parse_args()
    if args.command == "run":
        path = args.task
        try:
            task = load_task(path)
            path = args.policy
            policy = load_policy(path)
        except (OSError, ValueError) as error:
            run.error(f"{path}: {error}")

        trace = run_script(task, policy)
        try:
            write_trace(args.out, trace)
        except OSError as error:
            run.exit(1, f"agentbox run: {args.out}: {error}\n")
        if trace["status"] == "stopped":
            return 130
        if trace["status"] == "error":
            reason = trace["steps"][-1]["reason"]
            run.exit(1, f"agentbox run: {reason}\n")
        return 0

    parser.exit(1, f"agentbox: {args.command} execution is pending implementation.\n")


if __name__ == "__main__":
    raise SystemExit(main())
