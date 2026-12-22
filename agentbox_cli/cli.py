"""Parse and dispatch AgentBox commands."""

import argparse
from pathlib import Path

from agentbox_cli.inputs import load_policy, load_task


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
        for path, load in ((args.task, load_task), (args.policy, load_policy)):
            try:
                load(path)
            except (OSError, ValueError) as error:
                run.error(f"{path}: {error}")
    parser.exit(1, f"agentbox: {args.command} execution is pending implementation.\n")


if __name__ == "__main__":
    raise SystemExit(main())
