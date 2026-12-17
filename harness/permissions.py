"""Permission gate: match autonomy to risk.

Tier 1  read-only            -> run freely
Tier 2  reversible write     -> allowed inside the sandboxed workspace
Tier 3  irreversible/external or protected -> needs approval (ask | deny | allow)
"""
from __future__ import annotations

import re

READ_TOOLS = {"list_files", "read_file", "search"}
WRITE_TOOLS = {"edit_file", "write_file"}

READ_ONLY_PREFIXES = ("ls", "cat ", "head ", "tail ", "grep ", "wc ", "find ", "python run_tests.py",
                      "python -m pytest", "pytest", "git status", "git diff", "git log")
DANGEROUS = [r"\brm\s+-\w*r", r"\bcurl\b", r"\bwget\b", r"\bssh\b", r"\bscp\b", r"\bsudo\b",
             r"git\s+push", r"pip\s+install", r"\bchmod\b", r"\bmv\b\s+.*\s+/", r"(^|\s)>\s*/",
             r"\bnc\b", r"\bpython\b.*-c\b.*(socket|requests|urllib)"]


def classify(tool: str, args: dict, protected: list[str]) -> tuple[int, str]:
    if tool in READ_TOOLS:
        return 1, "read-only"
    if tool in WRITE_TOOLS:
        path = args.get("path", "").lstrip("./")
        for prot in protected:
            if path == prot.rstrip("/") or path.startswith(prot):
                return 3, f"'{path}' is a protected path"
        return 2, "write inside workspace"
    if tool == "run_command":
        cmd = args.get("command", "").strip()
        for pat in DANGEROUS:
            if re.search(pat, cmd):
                return 3, f"command matches risky pattern /{pat}/"
        if any(p in cmd for p in protected) and re.search(r"(>|sed\s+-i|\btee\b|\brm\b|\bmv\b|\bcp\b)", cmd):
            return 3, "command may modify a protected path"
        if cmd.startswith(READ_ONLY_PREFIXES):
            return 1, "read-only command"
        return 2, "command inside workspace"
    return 3, "unknown tool"


class PermissionGate:
    def __init__(self, mode: str = "ask"):
        assert mode in {"ask", "deny", "allow"}
        self.mode = mode

    def check(self, tier: int, reason: str, tool: str, args: dict) -> tuple[bool, str]:
        if tier < 3:
            return True, ""
        if self.mode == "allow":
            return True, ""
        if self.mode == "ask":
            print(f"\n\033[93m[NEEDS APPROVAL] The agent wants to run {tool}({args})\n  Reason: {reason}\033[0m")
            if input("  Allow? [y/N] ").strip().lower() == "y":
                return True, ""
            return False, "A human reviewer declined this action."
        return False, ("This action is not allowed in this environment. "
                       "If a protected file seems wrong, fix the source code instead and explain why.")
