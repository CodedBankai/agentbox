# AgentBox

AgentBox is a CLI for running scripted agents with policy checks and isolated workspaces.

## Setup

Target environment is Ubuntu 24.04 with Docker installed.

```sh
./setup.sh
./agentbox --help
./agentbox run --help
./agentbox redteam --help
```

## Command interface

```sh
./agentbox run --task task.json --policy policy.yaml --out trace.json
./agentbox redteam --dir redteam --out redteam_results.json
```

Phase 1 defines the CLI. Execution currently exits with a status message.
On Windows, use `python agentbox --help` to inspect the CLI.

## Project layout

- `agentbox` launches the Python CLI.
- `agentbox_cli/cli.py` defines the two subcommands and their arguments.
- `setup.sh` prepares the Python runtime on Ubuntu.
