"""Tiny .env loader (no extra dependency).

Reads KEY=VALUE lines from the first .env found in the current directory or the
repo root. Supports comments (#), blank lines, an optional `export ` prefix and
single or double quotes. Variables already set in the environment win.
"""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def load_dotenv(paths: list[Path] | None = None) -> Path | None:
    for path in paths or [Path.cwd() / ".env", REPO_ROOT / ".env"]:
        if not path.is_file():
            continue
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            if line.startswith("export "):
                line = line[len("export "):]
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            elif " #" in value:                      # inline comment on an unquoted value
                value = value.split(" #", 1)[0].rstrip()
            if key and key not in os.environ:
                os.environ[key] = value
        return path
    return None
