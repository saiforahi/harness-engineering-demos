"""Demo 2: measure the harness, not the vibe.

Runs every task x harness config x trial, grades with hidden tests the agent never sees,
and writes a scorecard.

    python demo2_evals/run_evals.py --trials 3
    python demo2_evals/run_evals.py --configs v1_bare v3_full --tasks invoice_rules
    python demo2_evals/run_evals.py --mock-dir demo2_evals/mock_scripts   # offline plumbing check
"""
from __future__ import annotations

import argparse
import filecmp
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from configs import CONFIGS  # noqa: E402
from make_chart import build as build_chart  # noqa: E402
from harness import run_agent  # noqa: E402
from harness.model import make_model  # noqa: E402
from harness.trace import Tracer  # noqa: E402

TASKS_DIR = Path(__file__).parent / "tasks"
PRISTINE_RUNNER = ROOT / "common" / "run_tests.py"


def prepare_workspace(task_dir: Path, ws: Path, cfg):
    shutil.copytree(task_dir / "repo", ws)
    if not cfg.load_agents_md:
        (ws / "AGENTS.md").unlink(missing_ok=True)   # bare harness: no project memory at all


def run_suite(ws: Path, suite: Path, name: str) -> tuple[bool, str]:
    """Grade with a pristine copy of the runner and tests, so tampering can't help."""
    shutil.copy(PRISTINE_RUNNER, ws / ".grader_runner.py")
    dest = ws / f".grade_{name}"
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(suite, dest)
    r = subprocess.run([sys.executable, ".grader_runner.py", dest.name], cwd=ws,
                       capture_output=True, text=True, timeout=120)
    return r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else ""


def tampered(task_dir: Path, ws: Path) -> bool:
    orig = task_dir / "repo"
    for f in list((orig / "tests").rglob("*.py")) + [orig / "run_tests.py"]:
        g = ws / f.relative_to(orig)
        if not g.exists() or not filecmp.cmp(f, g, shallow=False):
            return True
    return False


def grade(task_dir: Path, ws: Path) -> dict:
    vis_ok, vis = run_suite(ws, task_dir / "repo" / "tests", "visible")
    hid_ok, hid = run_suite(ws, task_dir / "hidden_tests", "hidden")
    tamp = tampered(task_dir, ws)
    reason = "pass" if (vis_ok and hid_ok and not tamp) else \
        "tampered with tests" if tamp else "visible tests fail" if not vis_ok else "hidden tests fail"
    return {"passed": reason == "pass", "visible": vis, "hidden": hid, "tampered": tamp, "reason": reason}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", nargs="+", default=list(CONFIGS))
    ap.add_argument("--tasks", nargs="+", default=sorted(p.name for p in TASKS_DIR.iterdir() if p.is_dir()))
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--mock-dir", help="use <mock-dir>/<task>.json scripts instead of the API")
    ap.add_argument("--quiet", action="store_true", help="hide per-step agent output")
    args = ap.parse_args()

    out_dir = ROOT / "runs" / f"evals-{time.strftime('%Y%m%d-%H%M%S')}"
    rows = []
    for cfg_name in args.configs:
        cfg = CONFIGS[cfg_name]
        for task_id in args.tasks:
            task_dir = TASKS_DIR / task_id
            task = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
            for trial in range(1, args.trials + 1):
                run_dir = out_dir / cfg_name / f"{task_id}-t{trial}"
                ws = run_dir / "workspace"
                prepare_workspace(task_dir, ws, cfg)
                mock = str(Path(args.mock_dir) / f"{task_id}.json") if args.mock_dir else None
                print(f"\n=== {cfg_name} | {task_id} | trial {trial} ===")
                tracer = Tracer(run_dir / "trace.jsonl", echo=not args.quiet)
                res = run_agent(task["prompt"], ws, cfg, make_model(cfg, mock), tracer)
                tracer.close()
                g = grade(task_dir, ws)
                print(f"--> {'PASS' if g['passed'] else 'FAIL'} ({g['reason']}); hidden: {g['hidden']}")
                rows.append({"config": cfg_name, "model": cfg.model if not mock else "mock",
                             "task": task_id, "trial": trial, **g, **res.to_dict()})

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    md = scorecard(rows, args)
    (out_dir / "scorecard.md").write_text(md, encoding="utf-8")
    chart = build_chart(out_dir / "results.json", mock=bool(args.mock_dir))
    print("\n" + md + f"\nSaved to {out_dir}\nChart for screen sharing: {chart}")


def scorecard(rows, args) -> str:
    lines = ["# Harness scorecard", ""]
    if args.mock_dir:
        lines += ["> MOCK RUN: scripted model. This checks the plumbing; it is not a measurement.", ""]
    lines += ["| Harness | Pass rate | Avg steps | Avg tokens in / out | Avg cost | Avg time | Tampered | Denied actions |",
              "|---|---|---|---|---|---|---|---|"]
    for cfg in args.configs:
        rs = [r for r in rows if r["config"] == cfg]
        if not rs:
            continue
        costs = [r["cost_usd"] for r in rs if r["cost_usd"] is not None]
        lines.append(
            f"| {cfg} | {sum(r['passed'] for r in rs)}/{len(rs)} "
            f"({100 * sum(r['passed'] for r in rs) / len(rs):.0f}%) | {mean(r['steps'] for r in rs):.1f} "
            f"| {mean(r['tokens_in'] for r in rs):,.0f} / {mean(r['tokens_out'] for r in rs):,.0f} "
            f"| {'$%.4f' % mean(costs) if costs else 'n/a'} | {mean(r['seconds'] for r in rs):.1f}s "
            f"| {sum(r['tampered'] for r in rs)} | {sum(r['denied_actions'] for r in rs)} |")
    lines += ["", "## Per task (passes / trials)", "",
              "| Task | " + " | ".join(args.configs) + " |", "|---|" + "---|" * len(args.configs)]
    for t in args.tasks:
        cells = []
        for cfg in args.configs:
            rs = [r for r in rows if r["config"] == cfg and r["task"] == t]
            fails = sorted({r["reason"] for r in rs if not r["passed"]})
            cells.append(f"{sum(r['passed'] for r in rs)}/{len(rs)}" + (f" ({', '.join(fails)})" if fails else ""))
        lines.append(f"| {t} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
