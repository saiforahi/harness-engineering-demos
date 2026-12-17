"""Tool registry. Tool names, descriptions and error messages are prompts too.

Design rules used here:
  * clear, specific names and descriptions that say WHEN to use the tool
  * compact output with truncation hints instead of dumping everything
  * errors that tell the model how to recover
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

TOOL_SCHEMAS = [
    {
        "name": "list_files",
        "description": "List files under a directory of the workspace (default: workspace root). "
                       "Use this first to orient yourself in an unfamiliar project.",
        "input_schema": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Directory relative to the workspace root.", "default": "."},
        }},
    },
    {
        "name": "read_file",
        "description": "Read a text file with line numbers. For large files pass start_line/end_line "
                       "instead of reading everything.",
        "input_schema": {"type": "object", "properties": {
            "path": {"type": "string"},
            "start_line": {"type": "integer", "minimum": 1},
            "end_line": {"type": "integer", "minimum": 1},
        }, "required": ["path"]},
    },
    {
        "name": "search",
        "description": "Search file contents with a Python regex. Returns file:line: text, max 50 matches. "
                       "Use to find where a symbol is defined or used before opening files.",
        "input_schema": {"type": "object", "properties": {
            "pattern": {"type": "string"},
            "path": {"type": "string", "default": "."},
        }, "required": ["pattern"]},
    },
    {
        "name": "edit_file",
        "description": "Replace one exact, unique occurrence of old_str with new_str in a file. "
                       "Preferred for small changes. Read the file first so old_str matches exactly.",
        "input_schema": {"type": "object", "properties": {
            "path": {"type": "string"},
            "old_str": {"type": "string"},
            "new_str": {"type": "string"},
        }, "required": ["path", "old_str", "new_str"]},
    },
    {
        "name": "write_file",
        "description": "Create a file or overwrite it completely. Use edit_file for small changes.",
        "input_schema": {"type": "object", "properties": {
            "path": {"type": "string"},
            "content": {"type": "string"},
        }, "required": ["path", "content"]},
    },
    {
        "name": "run_command",
        "description": "Run a shell command in the workspace root (timeout applies). Use it to run tests, "
                       "e.g. `python run_tests.py tests`. Network and destructive commands need approval.",
        "input_schema": {"type": "object", "properties": {
            "command": {"type": "string"},
        }, "required": ["command"]},
    },
]

SKIP_DIRS = {".git", "__pycache__", ".hidden_tests", ".harness"}


class ToolError(Exception):
    pass


class Workspace:
    def __init__(self, root: str | Path, output_limit: int = 6000, command_timeout: int = 60):
        self.root = Path(root).resolve()
        self.output_limit = output_limit
        self.command_timeout = command_timeout

    # --- sandboxing: every path must stay inside the workspace -----------------
    def resolve(self, path: str) -> Path:
        p = (self.root / path).resolve()
        if p != self.root and self.root not in p.parents:
            raise ToolError(f"Path '{path}' is outside the workspace. Use paths relative to the workspace root.")
        return p

    def rel(self, p: Path) -> str:
        return str(p.relative_to(self.root)) or "."

    def truncate(self, text: str) -> str:
        if len(text) <= self.output_limit:
            return text
        head = text[: self.output_limit]
        return (head + f"\n\n[truncated: {len(text) - self.output_limit} more characters. "
                "Narrow the request, e.g. read_file with start_line/end_line or a more specific search.]")

    # --- tools -----------------------------------------------------------------
    def list_files(self, path: str = ".") -> str:
        base = self.resolve(path)
        if not base.is_dir():
            raise ToolError(f"'{path}' is not a directory. Try list_files with path='.'")
        out = []
        for p in sorted(base.rglob("*")):
            if any(part in SKIP_DIRS for part in p.relative_to(self.root).parts):
                continue
            if p.is_file():
                out.append(self.rel(p))
        return "\n".join(out) or "(empty directory)"

    def read_file(self, path: str, start_line: int | None = None, end_line: int | None = None) -> str:
        p = self.resolve(path)
        if not p.is_file():
            siblings = ", ".join(sorted(x.name for x in p.parent.iterdir())) if p.parent.is_dir() else "none"
            raise ToolError(f"File not found: '{path}'. Files in that directory: {siblings}")
        lines = p.read_text(encoding="utf-8").splitlines()
        s = (start_line or 1) - 1
        e = end_line or len(lines)
        body = "\n".join(f"{i + 1:4d}| {line}" for i, line in enumerate(lines[s:e], start=s))
        return f"{path} ({len(lines)} lines)\n{body}"

    def search(self, pattern: str, path: str = ".") -> str:
        try:
            rx = re.compile(pattern)
        except re.error as err:
            raise ToolError(f"Invalid regex: {err}. Escape special characters like ( ) [ ] .")
        hits = []
        for p in sorted(self.resolve(path).rglob("*")):
            if not p.is_file() or any(part in SKIP_DIRS for part in p.relative_to(self.root).parts):
                continue
            try:
                for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                    if rx.search(line):
                        hits.append(f"{self.rel(p)}:{n}: {line.strip()}")
                        if len(hits) >= 50:
                            return "\n".join(hits) + "\n[50 match limit reached: narrow the pattern or path]"
            except UnicodeDecodeError:
                continue
        return "\n".join(hits) or f"No matches for /{pattern}/."

    def edit_file(self, path: str, old_str: str, new_str: str) -> str:
        p = self.resolve(path)
        if not p.is_file():
            raise ToolError(f"File not found: '{path}'. Use write_file to create a new file.")
        text = p.read_text(encoding="utf-8")
        n = text.count(old_str)
        if n == 0:
            raise ToolError("old_str not found. Re-read the file and copy the text exactly, including indentation.")
        if n > 1:
            raise ToolError(f"old_str occurs {n} times. Include more surrounding lines so it is unique.")
        p.write_text(text.replace(old_str, new_str, 1), encoding="utf-8")
        return f"Edited {path}."

    def write_file(self, path: str, content: str) -> str:
        p = self.resolve(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"Wrote {path} ({len(content.splitlines())} lines)."

    def run_command(self, command: str) -> str:
        try:
            r = subprocess.run(command, shell=True, cwd=self.root, capture_output=True,
                               text=True, timeout=self.command_timeout)
        except subprocess.TimeoutExpired:
            raise ToolError(f"Command timed out after {self.command_timeout}s. Run a narrower command.")
        out = (r.stdout + ("\n" + r.stderr if r.stderr else "")).strip()
        return f"exit code {r.returncode}\n{out}"

    def call(self, name: str, args: dict) -> tuple[str, bool]:
        """Returns (output, is_error). Errors go back to the model as tool results."""
        fn = getattr(self, name, None)
        if name not in {t["name"] for t in TOOL_SCHEMAS} or fn is None:
            return f"Unknown tool '{name}'. Available: {', '.join(t['name'] for t in TOOL_SCHEMAS)}", True
        try:
            return self.truncate(fn(**args)), False
        except ToolError as err:
            return str(err), True
        except TypeError as err:
            return f"Bad arguments for {name}: {err}. Check the tool's input schema.", True
