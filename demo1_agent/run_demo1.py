"""Demo 1: watch a harness work, live.

    python demo1_agent/run_demo1.py                       # full harness, real model
    python demo1_agent/run_demo1.py --no-verify --no-rules  # turn features off and compare
    python demo1_agent/run_demo1.py --mock demo1_agent/mock_script.json   # offline rehearsal
"""
from __future__ import annotations

import argparse
import difflib
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness import HarnessConfig, run_agent  # noqa: E402
from harness.model import make_model, pick_provider  # noqa: E402
from harness.trace import Tracer  # noqa: E402

TEMPLATE = Path(__file__).parent / "workspace_template"
DEFAULT_TASK = ("The invoice tests are failing. Find and fix the bugs in invoice.py so the "
                "billing logic is correct and the tests pass.")


def show_diff(before: Path, after: Path):
    for f in sorted(after.rglob("*")):
        if f.is_dir() or "__pycache__" in f.parts:
            continue
        rel = f.relative_to(after)
        old = (before / rel).read_text(encoding="utf-8").splitlines() if (before / rel).exists() else []
        new = f.read_text(encoding="utf-8").splitlines()
        diff = list(difflib.unified_diff(old, new, f"a/{rel}", f"b/{rel}", lineterm=""))
        for line in diff:
            color = "\033[92m" if line.startswith("+") else "\033[91m" if line.startswith("-") else ""
            print(f"{color}{line}\033[0m")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default=DEFAULT_TASK)
    ap.add_argument("--mock", help="replay a mock script instead of calling the API")
    ap.add_argument("--approval", choices=["ask", "deny", "allow"], default="ask")
    ap.add_argument("--no-verify", action="store_true", help="disable the stop hook")
    ap.add_argument("--no-rules", action="store_true", help="do not load AGENTS.md")
    ap.add_argument("--max-steps", type=int, default=30)
    args = ap.parse_args()

    cfg = HarnessConfig(name="demo1", approval_mode=args.approval, max_steps=args.max_steps,
                        verify_on_stop=not args.no_verify, load_agents_md=not args.no_rules)
    model = make_model(cfg, args.mock)   # fail fast on missing keys, before creating files

    run_dir = ROOT / "runs" / f"demo1-{time.strftime('%Y%m%d-%H%M%S')}"
    ws = run_dir / "workspace"
    shutil.copytree(TEMPLATE, ws)
    tracer = Tracer(run_dir / "trace.jsonl")
    from harness.config import DOTENV_PATH
    provider = "mock" if args.mock else pick_provider(cfg)
    print(f"settings: {'loaded from ' + str(DOTENV_PATH) if DOTENV_PATH else 'no .env file, using environment'}")
    print(f"workspace: {ws}\nmodel: {cfg.model} via {provider}\nconfig: verify_on_stop={cfg.verify_on_stop} load_agents_md={cfg.load_agents_md} "
          f"approval={cfg.approval_mode}\n")
    result = run_agent(args.task, ws, cfg, model, tracer)
    tracer.close()

    print("\n--- final answer ---\n" + (result.final_text or "(none)"))
    print("\n--- changes ---")
    show_diff(TEMPLATE, ws)
    print("\n--- run summary ---")
    for k, v in result.to_dict().items():
        if k != "final_text":
            print(f"  {k:15} {v}")


if __name__ == "__main__":
    main()
