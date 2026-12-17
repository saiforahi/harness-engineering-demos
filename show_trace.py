"""Replay a trace.jsonl in readable form:  python show_trace.py runs/<run>/trace.jsonl"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from harness.trace import Tracer  # noqa: E402

t = Tracer.__new__(Tracer)
for line in open(sys.argv[1], encoding="utf-8"):
    rec = json.loads(line)
    kind = rec.pop("kind")
    rec.pop("t", None)
    if kind == "start":
        print(f"config={rec['config']} model={rec['model']}\ntask: {rec['task']}\n")
    elif kind == "verify" and not rec["ok"]:
        t._print(kind, rec)
        print("     " + "\n     ".join(rec["output"].splitlines()[-6:]))
    else:
        t._print(kind, rec)
