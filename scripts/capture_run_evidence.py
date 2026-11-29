"""Capture the evidence of a b4l_demo_job run into evidence/run_<run_id>/ (committed next to the code).

Writes, for the latest successful run (or --run-id):
- job_run.json: tasks, states, timings and parameters;
- pipeline_update.json: per-flow output rows and expectation results from the Lakeflow event log;
- table_checks.json: bronze table types, Auto Loader source files and rescued rows, row counts, the generator's
  data-quality report;
- notebooks/<task>.md: each notebook task's printed and displayed outputs, exported from the run;
- README.md: a summary with links.

The run owner's email, the workspace URL, workspace id, warehouse id and app service principal ids are replaced
with placeholders, because the repo is public. Needs only the Databricks CLI (authenticated profile) and the Python standard library.

    python3 scripts/capture_run_evidence.py --profile fevm-serverless-stable-yqq46w
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from b4l import schemas  # noqa: E402

GOLD_TABLES = ("court_utilization_hourly", "daily_kpis", "player_features", "slot_features", "sponsor_metrics",
               "slot_price_recommendations", "player_scores", "booking_cancellation_risk", "static_vs_dynamic_revenue",
               "slot_demand_curves")
MAX_TABLE_ROWS = 25


class Cli:
    def __init__(self, profile: str):
        self.profile = profile
        self.redactions: dict[str, str] = {}

    def run(self, *args: str) -> dict | list:
        out = subprocess.run(["databricks", *args, "-p", self.profile, "-o", "json"], check=True,
                             capture_output=True, text=True).stdout
        return json.loads(out)

    def api(self, method: str, path: str, body: dict | None = None) -> dict:
        cmd = ["databricks", "api", method, path, "-p", self.profile]
        if body is not None:
            cmd += ["--json", json.dumps(body)]
        return json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout)

    def sql(self, warehouse_id: str, statement: str) -> list[dict]:
        r = self.api("post", "/api/2.0/sql/statements",
                     {"warehouse_id": warehouse_id, "statement": statement, "wait_timeout": "50s"})
        if r["status"]["state"] != "SUCCEEDED":
            raise RuntimeError(f"SQL failed: {r['status']}\n{statement}")
        cols = [c["name"] for c in r["manifest"]["schema"]["columns"]]
        return [dict(zip(cols, row)) for row in r["result"].get("data_array", [])]

    def redact(self, text: str) -> str:
        for secret, placeholder in self.redactions.items():
            text = text.replace(secret, placeholder)
        return text


def ms_to_iso(ms: int | None) -> str | None:
    return None if ms is None else datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec="seconds")


def param(run: dict, name: str) -> str:
    return next(p.get("value", p.get("default")) for p in run["job_parameters"] if p["name"] == name)


def latest_successful_run(cli: Cli, job_name: str) -> int:
    # Bundle development mode prefixes the name, e.g. "[dev first_last] b4l_demo_job".
    job = next(j for j in cli.run("jobs", "list") if j["settings"]["name"].endswith(job_name))
    for r in cli.run("jobs", "list-runs", "--job-id", str(job["job_id"]), "--limit", "20"):
        if r["state"].get("result_state") == "SUCCESS":
            return r["run_id"]
    raise RuntimeError(f"No successful run of {job_name}")


def notebook_model(cli: Cli, task_run_id: int) -> dict:
    view = cli.api("get", f"/api/2.0/jobs/runs/export?run_id={task_run_id}&views_to_export=CODE")["views"][0]
    m = re.search(r"__DATABRICKS_NOTEBOOK_MODEL = '([^']+)'", view["content"])
    return json.loads(urllib.parse.unquote(base64.b64decode(m.group(1)).decode("utf-8")))


def md_table(columns: list[str], rows: list[list], max_rows: int | None = MAX_TABLE_ROWS) -> str:
    def cell(v):
        return str(v).replace("|", "\\|").replace("\n", " ")
    shown = rows if max_rows is None else rows[:max_rows]
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in shown]
    if len(rows) > len(shown):
        lines.append(f"\n*{len(rows) - len(shown)} more rows not shown.*")
    return "\n".join(lines)


def render_result(item: dict) -> str:
    kind = item.get("type")
    if kind in ("ansi", "text"):
        data = item.get("data") or ""
        return f"```text\n{data.rstrip()}\n```" if data.strip() else ""
    if kind == "table":
        columns = [c["name"] for c in item.get("schema", [])]
        return md_table(columns, item.get("data") or [])
    if kind == "error":
        return f"```text\nERROR: {(item.get('summary') or item.get('data') or '')[:2000]}\n```"
    if kind in ("html", "htmlSandbox", "image", "mimeBundle"):
        return "*Rich output (chart or HTML) not captured as text.*"
    return ""


def render_notebook(cli: Cli, task: dict, model: dict) -> str:
    out = [f"# {task['task_key']}", "",
           f"Notebook `{task['notebook_task']['notebook_path'].split('/')[-1]}` · task run `{task['run_id']}` · "
           f"{task['state'].get('result_state')} · {ms_to_iso(task.get('start_time'))} to {ms_to_iso(task.get('end_time'))}",
           "", "Outputs exported from the job run. The code is in the repo; each heading quotes the cell's first line.", ""]
    for i, c in enumerate(sorted(model["commands"], key=lambda c: c.get("position", 0)), 1):
        code = c.get("command", "")
        if code.lstrip().startswith("%md"):
            text = code.lstrip()[3:].strip()
            out += [text, ""]
            continue
        results = c.get("results") or {}
        items = results.get("data") if results.get("type") == "listResults" else [results] if results else []
        rendered = [r for r in (render_result(x) for x in items or []) if r]
        first = next((ln for ln in code.splitlines() if ln.strip() and not ln.startswith("#")), "").strip()
        if not rendered:
            continue
        out += [f"### Cell {i}: `{first[:100]}`", "", *rendered, ""]
    return cli.redact("\n".join(out))


def pipeline_evidence(cli: Cli, warehouse_id: str, pipeline_id: str, task: dict) -> dict:
    start, end = ms_to_iso(task["start_time"]), ms_to_iso(task["end_time"])
    update = cli.sql(warehouse_id, f"""
        SELECT origin.update_id AS update_id FROM event_log('{pipeline_id}')
        WHERE event_type = 'create_update' AND timestamp BETWEEN '{start}' AND '{end}'
        ORDER BY timestamp DESC LIMIT 1""")[0]["update_id"]
    state = cli.sql(warehouse_id, f"""
        SELECT details:update_progress.state AS state FROM event_log('{pipeline_id}')
        WHERE event_type = 'update_progress' AND origin.update_id = '{update}' ORDER BY timestamp DESC LIMIT 1""")
    events = cli.sql(warehouse_id, f"""
        SELECT origin.flow_name AS flow, details:flow_progress.metrics AS metrics,
               details:flow_progress.data_quality AS dq
        FROM event_log('{pipeline_id}')
        WHERE event_type = 'flow_progress' AND origin.update_id = '{update}'
          AND (details:flow_progress.metrics.num_output_rows IS NOT NULL OR details:flow_progress.data_quality IS NOT NULL)""")
    flows: dict[str, dict] = {}
    for e in events:
        f = flows.setdefault(e["flow"], {"output_rows": 0, "dropped_records": 0, "sources": set(), "expectations": {}})
        m = json.loads(e["metrics"]) if e["metrics"] else {}
        f["output_rows"] += int(m.get("num_output_rows") or 0)
        f["sources"] |= {s["source_name"] for s in m.get("source_metrics", [])}
        dq = json.loads(e["dq"]) if e["dq"] else {}
        f["dropped_records"] += int(dq.get("dropped_records") or 0)
        for x in dq.get("expectations", []):
            agg = f["expectations"].setdefault(x["name"], {"passed_records": 0, "failed_records": 0})
            agg["passed_records"] += x["passed_records"]
            agg["failed_records"] += x["failed_records"]
    for f in flows.values():
        f["sources"] = sorted(f["sources"])
    return {"pipeline_id": pipeline_id, "update_id": update, "state": state[0]["state"] if state else None,
            "full_refresh": task["pipeline_task"].get("full_refresh"),
            "flows": dict(sorted(flows.items()))}


def table_checks(cli: Cli, warehouse_id: str, catalog: str, prefix: str) -> dict:
    bronze, gold = f"`{catalog}`.`{prefix}_bronze`", f"`{catalog}`.`{prefix}_gold`"
    types = {r["table_name"]: r["table_type"] for r in cli.sql(warehouse_id, f"""
        SELECT table_name, table_type FROM `{catalog}`.information_schema.tables
        WHERE table_schema = '{prefix}_bronze' AND table_name NOT LIKE '\\_\\_%'""")}
    landed = cli.sql(warehouse_id, " UNION ALL ".join(
        f"SELECT '{t}' AS table_name, count(*) AS row_count, count(DISTINCT _source_file) AS source_files, "
        f"count_if(_rescued_data IS NOT NULL) AS rescued_rows FROM {bronze}.`{t}`" for t in schemas.LANDED_TABLES))
    sample_file = cli.sql(warehouse_id, f"SELECT any_value(_source_file) AS f FROM {bronze}.bookings")[0]["f"]
    gold_counts = cli.sql(warehouse_id, " UNION ALL ".join(
        f"SELECT '{t}' AS table_name, count(*) AS row_count FROM {gold}.`{t}`" for t in GOLD_TABLES))
    quarantine = cli.sql(warehouse_id, f"SELECT count(*) AS n FROM `{catalog}`.`{prefix}_silver`.bookings_quarantine")
    dq = cli.sql(warehouse_id, f"SELECT * FROM {bronze}.data_quality_report ORDER BY category, check_name")
    return {
        "bronze_table_types": dict(sorted(types.items())),
        "landed_tables": [{**r, "table_type": types.get(r["table_name"])} for r in landed],
        "example_source_file": sample_file,
        "gold_row_counts": gold_counts,
        "silver_bookings_quarantined": int(quarantine[0]["n"]),
        "generator_data_quality_report": dq,
    }


def summary(run: dict, pipe: dict, checks: dict, notebooks: list[str]) -> str:
    rows = [[t["task_key"], t["state"].get("result_state"), ms_to_iso(t.get("start_time")),
             f"{(t['end_time'] - t['start_time']) / 1000:.0f} s"]
            for t in sorted(run["tasks"], key=lambda t: t["start_time"])]
    landed = [[r["table_name"], r["table_type"], r["row_count"], r["source_files"], r["rescued_rows"]]
              for r in checks["landed_tables"]]
    flows = []
    for name, f in pipe["flows"].items():
        exp = "; ".join(f"{k}: {v['passed_records']} passed, {v['failed_records']} failed"
                        for k, v in f["expectations"].items())
        flows.append([name.split(".", 1)[-1], f["output_rows"], f["dropped_records"], exp or "-"])
    dq = checks["generator_data_quality_report"]
    dq_passed = sum(1 for r in dq if str(r.get("passed")).lower() == "true")
    lines = [
        f"# Run evidence: b4l_demo_job run {run['run_id']}", "",
        f"Captured by [`scripts/capture_run_evidence.py`](../../scripts/capture_run_evidence.py) on "
        f"{datetime.now(timezone.utc).date().isoformat()}. The run owner's email, the workspace URL, workspace id, "
        "warehouse id and app service principal ids are replaced with placeholders.", "",
        f"- **Job run:** `{run['run_id']}` · {run['state'].get('result_state')} · {ms_to_iso(run['start_time'])} · "
        f"{run['run_duration'] / 60000:.1f} min · seed `{param(run, 'seed')}` · as-of `{param(run, 'as_of_date')}`",
        f"- **Lakeflow pipeline update:** `{pipe['update_id']}` · {pipe['state']} · full refresh {pipe['full_refresh']}",
        f"- **Generator data-quality gate:** {dq_passed} of {len(dq)} checks passed",
        f"- **Silver bookings quarantined:** {checks['silver_bookings_quarantined']}",
        f"- **Example Auto Loader source file:** `{checks['example_source_file']}`", "",
        "## Job tasks", "", md_table(["Task", "Result", "Start (UTC)", "Duration"], rows, None), "",
        "## Bronze: Auto Loader ingestion of the landed exports", "",
        md_table(["Table", "Type", "Rows", "Source files", "Rescued rows"], landed, None), "",
        "## Lakeflow pipeline flows (event log)", "",
        md_table(["Flow", "Output rows", "Dropped", "Expectations"], flows, None), "",
        "## Gold row counts", "",
        md_table(["Table", "Rows"], [[r["table_name"], r["row_count"]] for r in checks["gold_row_counts"]], None), "",
        "## Notebook outputs", "", *[f"- [{n}](notebooks/{n}.md)" for n in notebooks], "",
        "Raw data: [job_run.json](job_run.json), [pipeline_update.json](pipeline_update.json), "
        "[table_checks.json](table_checks.json).", "",
    ]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--profile", default="fevm-serverless-stable-yqq46w")
    ap.add_argument("--job-name", default="b4l_demo_job")
    ap.add_argument("--run-id", type=int)
    ap.add_argument("--out", default=str(ROOT / "evidence"))
    args = ap.parse_args()

    cli = Cli(args.profile)
    run_id = args.run_id or latest_successful_run(cli, args.job_name)
    run = cli.run("jobs", "get-run", str(run_id))
    me = cli.run("current-user", "me")["userName"]
    host = urllib.parse.urlparse(run["run_page_url"]).netloc
    workspace_id = urllib.parse.parse_qs(urllib.parse.urlparse(run["run_page_url"]).query)["o"][0]
    warehouse_id = param(run, "warehouse_id")
    cli.redactions = {me: "<user@example.com>", host: "<workspace-host>", workspace_id: "<workspace-id>",
                      warehouse_id: "<warehouse-id>"}
    for app_param in ("staff_app_name", "sponsor_app_name"):
        app = param(run, app_param)
        sp = cli.run("apps", "get", app).get("service_principal_client_id")
        if sp:
            cli.redactions[sp] = f"<{app}-service-principal>"
    catalog, prefix = param(run, "catalog"), param(run, "schema_prefix")

    out = Path(args.out) / f"run_{run_id}"
    (out / "notebooks").mkdir(parents=True, exist_ok=True)

    def write_json(name: str, obj) -> None:
        (out / name).write_text(cli.redact(json.dumps(obj, indent=2, default=str)) + "\n")

    tasks = sorted(run["tasks"], key=lambda t: t["start_time"])
    write_json("job_run.json", {
        "job_id": run["job_id"], "run_id": run["run_id"], "run_page_url": run["run_page_url"],
        "creator_user_name": run.get("creator_user_name"), "state": run["state"],
        "start_time": ms_to_iso(run["start_time"]), "end_time": ms_to_iso(run["end_time"]),
        "run_duration_s": run["run_duration"] / 1000, "job_parameters": run["job_parameters"],
        "tasks": [{"task_key": t["task_key"], "run_id": t["run_id"], "result_state": t["state"].get("result_state"),
                   "depends_on": [d["task_key"] for d in t.get("depends_on", [])],
                   "type": next(k for k in t if k.endswith("_task")),
                   "start_time": ms_to_iso(t["start_time"]), "end_time": ms_to_iso(t["end_time"]),
                   "duration_s": (t["end_time"] - t["start_time"]) / 1000} for t in tasks],
    })

    pipe_task = next(t for t in tasks if "pipeline_task" in t)
    pipe = pipeline_evidence(cli, warehouse_id, pipe_task["pipeline_task"]["pipeline_id"], pipe_task)
    write_json("pipeline_update.json", pipe)
    checks = table_checks(cli, warehouse_id, catalog, prefix)
    write_json("table_checks.json", checks)

    notebooks = []
    for t in tasks:
        if "notebook_task" not in t:
            continue
        (out / "notebooks" / f"{t['task_key']}.md").write_text(render_notebook(cli, t, notebook_model(cli, t["run_id"])))
        notebooks.append(t["task_key"])
        print(f"exported {t['task_key']}")

    (out / "README.md").write_text(cli.redact(summary(run, pipe, checks, notebooks)))
    leftovers = [p for p in out.rglob("*") if p.is_file() and any(s in p.read_text() for s in cli.redactions)]
    if leftovers:
        raise RuntimeError(f"Unredacted values left in {leftovers}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
