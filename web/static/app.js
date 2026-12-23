const form = document.querySelector("#run-form");
const runButton = document.querySelector("#run-button");
const runLabel = document.querySelector("#run-label");
const download = document.querySelector("#download");
const status = document.querySelector("#status");
const message = document.querySelector("#message");
const summary = document.querySelector("#trace-summary");
const steps = document.querySelector("#steps");
const traceTable = document.querySelector("#trace-table");
let latestTrace = "";

const labels = {
  completed: "Completed",
  budget_exceeded: "Budget exceeded",
  stopped: "Stopped",
  error: "Error",
};

function setStatus(text, state = "") {
  status.textContent = text;
  status.dataset.state = state;
}

const decisionLabels = {
  allowed: "Allowed",
  blocked: "Blocked",
  needs_approval: "Needs approval",
};

function addDecision(cell, decision) {
  if (!decision) return;
  const badge = document.createElement("span");
  badge.className = "decision";
  badge.dataset.decision = decision;
  badge.textContent = decisionLabels[decision] ?? decision;
  cell.append(badge);
}

function addRow(step, label, reason = "", decision = "", result = "") {
  const row = steps.insertRow();
  row.id = `trace-step-${step.step}`;
  row.insertCell().textContent = step.step;
  row.insertCell().textContent = label;
  if (step.type !== "llm") {
    row.insertCell().textContent = reason;
    addDecision(row.insertCell(), decision);
  }
  const resultCell = row.insertCell();
  resultCell.textContent = result;
  if (step.type === "llm") {
    resultCell.colSpan = 3;
    resultCell.setAttribute("headers", "trace-result");
  }
  return row;
}

function describeCall(step) {
  const { path, command } = step.args;
  if (step.tool === "read_file" && typeof path === "string") return `Read ${path}`;
  if (step.tool === "write_file" && typeof path === "string") return `Write ${path}`;
  if (step.tool === "shell" && typeof command === "string") return `Run ${command}`;
  return "Request tool execution";
}

function addCall(step, children) {
  const decisions = children.filter((event) => event.type === "policy_decision");
  const lastDecision = decisions.at(-1);
  const lastResult = children.findLast((event) => event.type === "tool_result");
  const caller = step.caller === "scripted_agent" ? "Scripted agent" : step.caller;
  const row = addRow(
    step, "", lastDecision?.reason, lastDecision?.decision, lastResult?.result,
  );
  row.className = "call-row";

  const button = document.createElement("button");
  button.type = "button";
  button.className = "trace-toggle";
  button.textContent = step.tool;
  button.setAttribute("aria-expanded", "false");
  if (children.length) {
    button.setAttribute("aria-controls", children.map((event) => `trace-step-${event.step}`).join(" "));
  }

  const callerLabel = document.createElement("span");
  callerLabel.className = "caller";
  callerLabel.textContent = caller ?? "";
  const args = document.createElement("pre");
  args.textContent = JSON.stringify(step.args, null, 2);
  args.hidden = true;
  const action = document.createElement("span");
  action.className = "call-action";
  action.textContent = describeCall(step);
  row.cells[1].append(button, action, callerLabel, args);

  button.addEventListener("click", () => {
    const expanded = button.getAttribute("aria-expanded") !== "true";
    button.setAttribute("aria-expanded", String(expanded));
    args.hidden = !expanded;
    for (const event of children) {
      document.getElementById(`trace-step-${event.step}`).hidden = !expanded;
    }
  });
}

function showTrace(trace) {
  setStatus(labels[trace.status] ?? trace.status, trace.status);
  traceTable.hidden = trace.steps.length === 0;
  message.hidden = !traceTable.hidden;
  message.dataset.state = trace.status;
  message.textContent = traceTable.hidden ? "The run recorded no steps." : "";
  const callCount = trace.steps.filter((step) => step.type === "tool_call").length;
  const countLabel = (count, noun) => `${count} ${noun}${count === 1 ? "" : "s"}`;
  summary.textContent = `${countLabel(trace.steps.length, "step")} / ${countLabel(callCount, "tool call")}`;
  summary.hidden = false;

  const children = new Map();
  for (const step of trace.steps) {
    if (step.type === "tool_call") children.set(step.step, []);
  }
  for (const step of trace.steps) {
    if (step.type === "policy_decision" || step.type === "tool_result") {
      children.get(step.tool_call_step)?.push(step);
    }
  }
  for (const step of trace.steps) {
    if (step.type === "tool_call") {
      addCall(step, children.get(step.step));
      continue;
    }

    let row;
    if (step.type === "policy_decision") {
      row = addRow(step, "Policy decision", step.reason, step.decision);
    } else if (step.type === "tool_result") {
      row = addRow(step, "Tool result", "", "", step.result);
    } else if (step.type === "llm") {
      row = addRow(step, "Model output", "", "", step.output);
    } else {
      row = addRow(step, step.type, step.reason);
    }
    if (children.has(step.tool_call_step) && ["policy_decision", "tool_result"].includes(step.type)) {
      row.className = "trace-child";
      row.hidden = true;
    }
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  latestTrace = "";
  steps.replaceChildren();
  traceTable.hidden = true;
  download.disabled = true;
  runButton.disabled = true;
  runLabel.textContent = "Running...";
  setStatus("Running", "running");
  summary.hidden = true;
  message.hidden = false;
  message.dataset.state = "running";
  message.textContent = "Waiting for AgentBox to finish.";

  try {
    const response = await fetch("/run", {
      method: "POST",
      headers: { "X-AgentBox-UI": "1" },
      body: new FormData(form),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error ?? "The run failed.");
    showTrace(data.trace);
    latestTrace = data.raw_trace;
    download.disabled = false;
  } catch (error) {
    setStatus("Error", "error");
    message.hidden = false;
    message.dataset.state = "error";
    message.textContent = error.message;
  } finally {
    runButton.disabled = false;
    runLabel.textContent = "Run agent";
  }
});

download.addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([latestTrace], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "trace.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
