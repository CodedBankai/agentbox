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

The run command reads and validates task JSON and policy YAML. Valid inputs reach the execution placeholder.
On Windows, install PyYAML with `python -m pip install PyYAML` and use `python agentbox --help`.

## Project layout

- `agentbox` launches the Python CLI.
- `agentbox_cli/cli.py` defines the two subcommands and their arguments.
- `agentbox_cli/inputs.py` loads and validates task and policy files.
- `setup.sh` installs Python and PyYAML on Ubuntu when needed.
