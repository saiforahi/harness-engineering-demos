"""Tracing: one JSON line per event, plus a readable console view."""
from __future__ import annotations

import json
import time
from pathlib import Path

COLORS = {"model": "\033[96m", "tool": "\033[92m", "deny": "\033[91m", "verify": "\033[95m", "review": "\033[95m",
          "compact": "\033[93m", "end": "\033[1m"}
RESET = "\033[0m"


class Tracer:
    def __init__(self, path: str | Path, echo: bool = True):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(self.path, "w", encoding="utf-8")
        self.echo = echo
        self.t0 = time.time()

    def event(self, kind: str, **data):
        rec = {"t": round(time.time() - self.t0, 2), "kind": kind, **data}
        self.f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self.f.flush()
        if self.echo:
            self._print(kind, data)

    def _print(self, kind, d):
        c = COLORS.get(kind, "")
        if kind == "model":
            text = (d.get("text") or "").strip().replace("\n", " ")
            action = "wants to use a tool" if d["stop_reason"] == "tool_use" else "says it is finished"
            print(f"{c}[step {d['step']}] AI {action}   (tokens in={d['in']} out={d['out']}){RESET}"
                  + (f"\n    AI: \"{text[:160]}\"" if text else ""))
        elif kind in ("tool", "deny"):
            args = json.dumps(d["args"], ensure_ascii=False)
            label = "BLOCKED" if kind == "deny" else {1: "OK, read", 2: "OK, change", 3: "APPROVED"}[d["tier"]]
            print(f"{c}  -> {d['tool']} [{label}] {args[:120]}{RESET}")
            first = d["output"].splitlines()[0] if d["output"] else ""
            print(f"     {'ERROR: ' if d.get('is_error') else ''}{first[:140]}")
            for line in d["output"].splitlines():
                if line.startswith("[auto-check]"):
                    print(f"\033[93m     {line}{RESET}")
        elif kind == "verify":
            print(f"{c}[check before done] {'PASSED: tests pass' if d['ok'] else 'FAILED: tests fail, not done yet'}{RESET}")
        elif kind == "review":
            print(f"{c}[check before done] self-review requested{RESET}")
        elif kind == "compact":
            print(f"{c}[context] compacted history at {d['in']} input tokens{RESET}")
        elif kind == "end":
            print(f"{c}== {d['status'].upper()} after {d['steps']} steps (tokens in={d['in']} out={d['out']}) =={RESET}")

    def close(self):
        self.f.close()
