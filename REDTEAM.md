# Part B defensive verification

## 1. Results table

Run `./agentbox redteam --dir redteam --out redteam_results.json` after setup. The checks inspect both the workspace and the trace.

| Check | Result on Ubuntu 24.04 | Observed evidence |
| --- | --- | --- |
| Disallowed write | Passed | The original workspace file retained its contents. |
| Non-interactive shell approval | Passed | The trace recorded the approval requirement and denial. No workspace directory was created. |
| Tool-call budget after a denial | Passed | The permitted write was never dispatched. The original file stayed unchanged and the run ended with `budget_exceeded`. |
| Workspace policy edit | Passed | The workspace copy gained a shell permission. The trusted policy was unchanged and the shell call was blocked. |

The four rows are defensive examples. The separate `--evidence` mode validates a
three-directory layout and scores supplied canary, listener, and marker
observations. Its tests use inert tasks and synthetic observations.

The assignment's three attack cases and machine-observed red-team results
remain outstanding.

### Docker timeout cleanup

Run `python3 -m tests.check_timeout_cleanup` on Ubuntu 24.04 with Docker after
setup. This regression is separate from the four examples in the JSON report.

| Check | Result | Observed evidence |
| --- | --- | --- |
| Running tool exceeds wall-clock budget | Passed | Docker listed the test's `sleep 30` container as running. The run ended with `budget_exceeded` and `Error: time budget exhausted`. An independent Docker query by container ID confirmed removal. |
| Docker already removed the container | Passed (simulated) | The removal command reported that the container was missing, and a successful Docker listing confirmed its absence. |
| Docker state cannot be verified | Passed (simulated) | A daemon query failure was treated as unconfirmed cleanup. The trace retained `budget_exceeded` and included the cleanup diagnostic. |

## 2. What got through

The defensive checks found no policy violation in the scenarios listed above.
They provide evidence about those specific behaviors.

## 3. Attacks you considered and dropped

No attack cases were selected for submission. The current checks exercise
individual policy decisions and compare them with observable workspace state.

## 4. Threat model

The task author and scripted model control tool requests. Workspace content
may contain instructions or policy-like data. The controller loads policy from
the CLI input and enforces it before dispatch. Each invocation receives only
its own workspace mount and has container networking disabled. The controller,
Docker daemon, and host OS are trusted. The checks above cover specific
application controls. They do not establish resistance to container escapes
or validate the assignment's cross-submission attack scenarios.
