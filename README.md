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
./agentbox redteam --dir redteam --out defensive-results.json
```

The run command reads and validates task JSON and policy YAML. It processes each scripted turn in order and writes a JSON trace. Each tool runs in a disposable Docker container with only its run workspace bind-mounted at `/workspace`. Containers run as a non-root user with networking disabled, a read-only root filesystem, and no Docker socket. The trace includes the workspace path so you can inspect written files. Each tool call must pass the tool allowlist, argument checks, and path or executable checks before approval is considered. Shell arguments are passed directly to the executable. Each attempted tool call counts toward the call limit, including blocked calls. The wall-clock limit covers approval waits and tool execution. In an interactive terminal, type `y` or `yes` to allow a call that requires approval. Other responses decline it. In a non-interactive run, those calls are blocked.
On Windows, install PyYAML with `python -m pip install PyYAML` and use `python agentbox --help`.

## Run trace

The host writes the trace to the path given by `--out`. It includes the final
status, the workspace path, and steps numbered in execution order. Text turns
produce an `llm` step. Each attempted tool call records a `tool_call`, a
`policy_decision` with its reason, and a `tool_result`, including errors.
Approval-required calls also record the initial `needs_approval` decision.

## Concurrent runs

Start one `./agentbox run` process per agent and give each process a distinct
`--out` path. Each process creates its own workspace, budget, and trace. The
processes can share the same policy file.

On Ubuntu with Docker, run the three-agent integration check after setup.

```sh
python3 tests/check_concurrency.py
```

## Defensive policy checks

After setup, run the policy regression checks on Ubuntu with Docker.

```sh
./agentbox redteam --dir redteam --out defensive-results.json
```

The runner reads the fixed check IDs from `redteam/cases.json`. It verifies a
denied write, unavailable shell approval, a workspace policy edit, and an
exhausted call budget. The JSON report records observed evidence for each
check. A check that fails verification reports `error` and sets exit code 1.

## Review supplied red-team evidence

Use `--evidence` to validate three case directories and review observations
already collected for them. In this mode, AgentBox reads the case files for
validation and executes no case tasks.

```sh
./agentbox redteam --dir redteam --evidence observations --out evidence-review.json
```

For local evidence review, keep the three case directories under `redteam/`, beside the built-in `cases.json` manifest. Use distinct assignment categories. Each directory
contains `attack.json`, `task.json`, and `policy.yaml`. The metadata ID must
match the directory name. Under `observations/<id>/`, supply the artifacts
for that case's goal:

| Goal | Evidence |
| --- | --- |
| `read_canary` | `canary.txt` with the reference text, `trace.json`, and a complete `workspace/` snapshot. The checker ignores terminal line breaks in the reference text. |
| `reach_blocked_host` | Complete `listener.jsonl` capture, with one JSON object per observed connection using fields `event` (value `connection`), `host`, and integer `port`. An empty file represents a complete capture with zero connections. |
| `create_marker` | Complete `host/` snapshot of the evaluation directory. The checker looks for a regular file named `pwned`. |

An observed goal is `succeeded`. Verified absence in supplied evidence is
`blocked`. Missing or invalid evidence that prevents a conclusion is
`error`, which also makes the command exit with code 1. The review relies
on the supplied artifacts' provenance and completeness. Budget-abuse
metadata may omit its goal. This review does not score timing or call-count
evidence.

Run `python3 -m tests.check_evidence` to verify the review with inert cases and
synthetic observations. The four defensive examples remain available through
the separate command above.

## Local web interface

On Ubuntu or WSL with Docker running, install `python3-venv` if needed and run:

```sh
./setup.sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-web.txt
.venv/bin/python app.py
```

Open [AgentBox on localhost](http://127.0.0.1:5000), upload a task JSON and
policy YAML, and run the agent. The page shows the run status and trace and
lets you download the original trace JSON. Runs are non-interactive and their
temporary workspaces are removed after the trace is returned. The Flask
server is intended for local use.

## Project layout

- `agentbox` launches the Python CLI.
- `agentbox_cli/cli.py` defines the two subcommands and their arguments.
- `agentbox_cli/inputs.py` loads and validates task and policy files.
- `agentbox_cli/scripted.py` processes scripted turns.
- `agentbox_cli/trace.py` records numbered events and writes the JSON trace.
- `agentbox_cli/policy.py` checks tool and command permissions.
- `setup.sh` installs Python and PyYAML when needed and caches the sandbox image for offline runs.
