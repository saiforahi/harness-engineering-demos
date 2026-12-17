"""The agent loop. The model decides; the harness does everything else."""
from __future__ import annotations

import time
from dataclasses import dataclass, asdict
from pathlib import Path

from . import context, hooks
from .permissions import PermissionGate, classify
from .tools import TOOL_SCHEMAS, Workspace
from .trace import Tracer

SYSTEM_BASE = """You are a careful software engineering agent working in a sandboxed workspace.
- Inspect before you edit: list files, read the relevant code and tests.
- Prefer edit_file for small changes. Keep changes minimal and focused on the task.
- Run the tests yourself with run_command before you finish.
- When the task is complete, reply with a short summary of what you changed and no tool calls."""

SELF_REVIEW = """[check before done] Before finishing, review your work against the spec.
List every rule stated in the task, the docstrings you touched, and AGENTS.md (if present).
For each rule, show evidence it is met: a test you ran, or a quick check with run_command
(e.g. python -c "..."). Fix anything that is not met, then finish with your summary."""


@dataclass
class RunResult:
    status: str                 # done | max_steps | token_budget | error
    steps: int
    tokens_in: int
    tokens_out: int
    cost_usd: float | None
    verified: bool | None       # result of the stop hook, None if disabled
    verify_retries: int
    denied_actions: int
    compactions: int
    seconds: float
    final_text: str
    trace_path: str

    def to_dict(self):
        return asdict(self)


def build_system(cfg, ws_root: Path) -> str:
    system = SYSTEM_BASE
    agents_md = ws_root / "AGENTS.md"
    if cfg.load_agents_md and agents_md.exists():
        system += f"\n\n<project_rules source=\"AGENTS.md\">\n{agents_md.read_text(encoding='utf-8')}\n</project_rules>"
    return system


def run_agent(task: str, workspace: str | Path, cfg, model, tracer: Tracer) -> RunResult:
    ws = Workspace(workspace, cfg.tool_output_limit, cfg.command_timeout)
    gate = PermissionGate(cfg.approval_mode)
    system = build_system(cfg, ws.root)
    messages: list[dict] = [{"role": "user", "content": task}]

    t0 = time.time()
    tin = tout = 0
    verified, retries, denied, compactions = None, 0, 0, 0
    reviewed = False
    status, final_text, step = "max_steps", "", 0

    tracer.event("start", config=cfg.name, model=cfg.model, task=task[:300])
    try:
        for step in range(1, cfg.max_steps + 1):
            if tin + tout > cfg.max_total_tokens:
                status = "token_budget"
                break

            # 1) MODEL: decide the next action
            resp = model.create(system, messages, TOOL_SCHEMAS)
            tin += resp.input_tokens
            tout += resp.output_tokens
            text = " ".join(b["text"] for b in resp.content if b["type"] == "text")
            tracer.event("model", step=step, stop_reason=resp.stop_reason,
                         **{"in": resp.input_tokens, "out": resp.output_tokens}, text=text)
            messages.append({"role": "assistant", "content": resp.content})
            tool_uses = [b for b in resp.content if b["type"] == "tool_use"]

            # 2) No tool calls = the model thinks it is done. Stop hook decides.
            if not tool_uses:
                final_text = text
                if cfg.self_review_on_stop and not reviewed:
                    reviewed = True
                    tracer.event("review")
                    messages.append({"role": "user", "content": SELF_REVIEW})
                    continue
                if cfg.verify_on_stop and cfg.verify_command:
                    ok, out = hooks.verify(ws.root, cfg)
                    tracer.event("verify", ok=ok, output=out[-1500:])
                    verified = ok
                    if not ok and retries < cfg.max_verify_retries:
                        retries += 1
                        messages.append({"role": "user", "content": (
                            f"[check before done] Tests failed (`{cfg.verify_command}`). "
                            f"You are not done yet. Output:\n{out}\nFix the cause and run the tests again.")})
                        continue
                status = "done"
                break

            # 3) HARNESS: permission check, execute, post-tool hooks, feed back
            results = []
            for tu in tool_uses:
                tier, reason = classify(tu["name"], tu["input"], cfg.protected_paths)
                allowed, why = gate.check(tier, reason, tu["name"], tu["input"])
                if not allowed:
                    denied += 1
                    out, is_err = f"Permission denied (tier {tier}: {reason}). {why}", True
                    tracer.event("deny", tool=tu["name"], args=tu["input"], tier=tier, output=out, is_error=True)
                else:
                    out, is_err = ws.call(tu["name"], tu["input"])
                    if not is_err:
                        out += hooks.post_tool(tu["name"], tu["input"], ws.root, cfg)
                    tracer.event("tool", tool=tu["name"], args=tu["input"], tier=tier,
                                 output=out[:2000], is_error=is_err)
                results.append({"type": "tool_result", "tool_use_id": tu["id"],
                                "content": out, "is_error": is_err})
            messages.append({"role": "user", "content": results})

            # 4) CONTEXT: compact before the window fills up
            if context.should_compact(resp.input_tokens, cfg):
                messages, cin, cout = context.compact(model, task, messages)
                tin, tout, compactions = tin + cin, tout + cout, compactions + 1
                tracer.event("compact", **{"in": resp.input_tokens})
    except Exception as err:  # keep the trace even when something breaks
        status, final_text = "error", f"{type(err).__name__}: {err}"
        tracer.event("error", error=final_text)

    result = RunResult(status, step, tin, tout, cfg.cost(tin, tout), verified, retries, denied,
                       compactions, round(time.time() - t0, 1), final_text, str(tracer.path))
    tracer.event("end", status=status, steps=step, **{"in": tin, "out": tout}, verified=verified)
    return result
