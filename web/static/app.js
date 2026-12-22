const form = document.querySelector("#run-form");
const runButton = document.querySelector("#run-button");
const download = document.querySelector("#download");
const status = document.querySelector("#status");
const message = document.querySelector("#message");
const steps = document.querySelector("#steps");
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

function describe(step) {
  switch (step.type) {
    case "llm":
      return ["Model output", step.output];
    case "tool_call":
      return [`Tool request: ${step.tool}`, JSON.stringify(step.args, null, 2)];
    case "policy_decision":
      return [`Policy: ${step.decision.replaceAll("_", " ")}`, step.reason];
    case "tool_result":
      return ["Tool result", step.result];
    default:
      return [step.type, step.reason ?? ""];
  }
}

function showTrace(trace) {
  setStatus(labels[trace.status] ?? trace.status, trace.status);
  message.textContent = trace.steps.length === 0 ? "The run recorded no steps." : "";
  for (const step of trace.steps) {
    const [title, detail] = describe(step);
    const item = document.createElement("li");
    item.value = step.step;
    const heading = document.createElement("strong");
    heading.textContent = title;
    if (step.decision === "blocked") heading.className = "decision-blocked";
    const content = document.createElement("pre");
    content.textContent = detail;
    item.append(heading, content);
    steps.append(item);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  latestTrace = "";
  steps.replaceChildren();
  download.disabled = true;
  runButton.disabled = true;
  setStatus("Running");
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
    message.textContent = error.message;
  } finally {
    runButton.disabled = false;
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
