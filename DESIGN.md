# Architecture

AgentBox is a Python command-line runner with a scripted model. The CLI loads
`task.json` and `policy.yaml`, validates their shape, and gives each run a
temporary workspace seeded from `workspace_files`. The runner consumes the
script in order. A text turn is recorded as an `llm` event. A tool turn is
recorded, checked against policy and budgets, and executed in Docker if
approved. The runner records the policy decision and tool result before
advancing. Tool failures are visible in the trace and the script can continue.

The host writes the run status and numbered events to the requested JSON
output. Decision and result events carry the step number of their tool call.
The optional Flask interface uses the same CLI with fixed subprocess arguments.
It accepts task and policy uploads, displays the result as an expandable trace
table, and offers the original JSON for download. Web runs are non-interactive
and their temporary files are removed after the response.

The runner holds its budget, workspace, and trace per run. Three independent CLI
processes can run concurrently using different trace output paths. A shared
policy file can be used by all three.

# Isolation

Each tool invocation gets a disposable Docker container and a single writable
bind mount for its run's workspace at `/workspace`. Docker disables networking,
uses a read-only root filesystem, drops capabilities, and forbids acquiring
new privileges. The tool runs with the ordinary launcher user's UID and GID.
CPU, memory, and process limits constrain each container. The Docker socket and
the host's policy and trace files are kept outside the mount.

Files persist between tool calls through the workspace mount. The host checks
workspace-relative paths and resolves them before dispatching file operations
to the container. Other runs' workspaces are never mounted in the container.
Docker removes normally exited containers. On a tool timeout or interrupt the
controller force-removes the named container and checks Docker for its absence
within a bounded cleanup window. The CLI keeps the workspace for inspection
and reports its path in the trace.

# Policy enforcement

The host reads the trusted policy from the CLI's `--policy` argument. For each
attempt, it verifies the requested tool is one of the three supported tools
and is in the policy allowlist. It checks required argument names and types
and validates the workspace path or shell executable. The shell command is
split into arguments and passed directly to Docker as one executable and its
arguments. There is no command-string evaluation by a host shell.

After validation, approval-required calls are recorded as `needs_approval`.
The CLI accepts an explicit yes from an interactive terminal before the
deadline. A decline, unavailable terminal, or expired deadline prevents
dispatch. A denied call still consumes one attempted call.

The runner uses a per-run call counter and a monotonic wall-clock deadline.
The remaining time bounds approval waits and Docker tool execution. The
trace uses `completed` for script exhaustion, `budget_exceeded` for a budget
cutoff, `stopped` for an interrupt, and `error` for run-level failures.

# Known weaknesses

Docker is the operating-system isolation boundary. The host kernel, Docker
daemon, and sandbox image are trusted. The shell allowlist governs the initial
executable, and AgentBox does not independently authorize or trace that
program's subprocesses.

The executor captures tool output in host memory and does not have a host-side
output byte limit or a workspace disk quota. Large output or workspace files
can consume host resources. Container cleanup after interruption or timeout is
best effort if the Docker daemon does not respond. A timed-out run logs a diagnostic when removal cannot be confirmed.

The standalone defensive tests verify
their outcomes against workspace changes and trace events. Those checks cover
tool denial, approval, workspace policy edits, and budget accounting. A separate evidence review validates the three-case layout and scores
supplied observations for the canary, listener, and marker goals. Review
depends on complete, trusted artifacts. The runner does not execute submitted
attack fixtures or collect their observations.

# What I would do next

1. Bound captured output and workspace disk usage to protect the host from
   excessive resource consumption.
2. Reproduce the exact grader environment on a clean Ubuntu 24.04 VM, run
   setup unattended, and verify that representative CLI runs work offline.
3. Expand isolation and lifecycle regression checks, including Docker failures
   during setup and cleanup, and document the observed behavior.
