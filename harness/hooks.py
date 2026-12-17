"""Hooks: deterministic checks the harness runs, independent of what the model decides."""
from __future__ import annotations

import subprocess
from pathlib import Path


def post_tool(tool: str, args: dict, ws_root: Path, cfg) -> str:
    """Runs after a successful tool call. Returned text is appended to the tool result."""
    if cfg.post_write_compile_check and tool in {"edit_file", "write_file"} and args.get("path", "").endswith(".py"):
        r = subprocess.run(["python", "-m", "py_compile", args["path"]], cwd=ws_root,
                           capture_output=True, text=True)
        if r.returncode != 0:
            return f"\n[auto-check] SYNTAX ERROR in {args['path']}:\n{r.stderr.strip()}\nFix the syntax error before continuing."
        return "\n[auto-check] code compiles OK"
    return ""


def verify(ws_root: Path, cfg) -> tuple[bool, str]:
    """Stop hook: the run is only 'done' when this passes."""
    r = subprocess.run(cfg.verify_command, shell=True, cwd=ws_root, capture_output=True,
                       text=True, timeout=cfg.command_timeout)
    out = (r.stdout + r.stderr).strip()
    return r.returncode == 0, out[-3000:]
