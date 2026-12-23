"""Local browser interface for the AgentBox CLI."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from flask import Flask, jsonify, render_template, request


APP_ROOT = Path(__file__).resolve().parent
AGENTBOX = APP_ROOT / "agentbox"
app = Flask(__name__, template_folder="web/templates", static_folder="web/static")
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024


@app.before_request
def require_local_host():
    if request.host.partition(":")[0] not in {"localhost", "127.0.0.1"}:
        return jsonify(error="Open AgentBox through localhost."), 400


@app.get("/")
def index():
    return render_template("index.html")


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify(error="The combined upload must be under 2 MB."), 413


@app.post("/run")
def run():
    if request.headers.get("X-AgentBox-UI") != "1":
        return jsonify(error="Submit the files from the local AgentBox page."), 403

    task = request.files.get("task")
    policy = request.files.get("policy")
    if not task or not policy:
        return jsonify(error="Choose both a task JSON file and a policy YAML file."), 400

    with TemporaryDirectory(prefix="agentbox-ui-") as directory:
        root = Path(directory)
        task_path = root / "task.json"
        policy_path = root / "policy.yaml"
        trace_path = root / "trace.json"
        task.save(task_path)
        policy.save(policy_path)

        try:
            result = subprocess.run(
                [
                    sys.executable, AGENTBOX, "run", "--task", task_path, "--policy", policy_path,
                    "--out", trace_path,
                ],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env={**os.environ, "TMPDIR": directory},
            )
        except OSError as error:
            return jsonify(error=f"Could not launch AgentBox: {error}"), 500

        if not trace_path.is_file():
            message = result.stderr.strip() or "AgentBox did not write a trace."
            return jsonify(error=message), 400 if result.returncode == 2 else 500

        raw_trace = trace_path.read_text(encoding="utf-8")
        return jsonify(trace=json.loads(raw_trace), raw_trace=raw_trace)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
