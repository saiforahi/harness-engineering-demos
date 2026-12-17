"""Context management: detect a filling window and compact history into a handover."""
from __future__ import annotations

import json

HANDOVER_PROMPT = """You are summarizing an AI coding agent's session so a fresh session can continue.
Write a compact handover with these headings:
GOAL, FILES CHANGED (and how), CURRENT STATE (what passes / fails), DECISIONS & CONSTRAINTS, NEXT STEPS.
Be specific: file names, function names, exact failing test names. No pleasantries.

SESSION TRANSCRIPT:
{transcript}"""


def should_compact(last_input_tokens: int, cfg) -> bool:
    return last_input_tokens > cfg.compact_at * cfg.context_limit


def _render(messages: list[dict], max_result_chars: int = 1500) -> str:
    lines = []
    for m in messages:
        content = m["content"]
        if isinstance(content, str):
            lines.append(f"[{m['role']}] {content}")
            continue
        for b in content:
            if b["type"] == "text":
                lines.append(f"[{m['role']}] {b['text']}")
            elif b["type"] == "tool_use":
                lines.append(f"[tool call] {b['name']} {json.dumps(b['input'])[:500]}")
            elif b["type"] == "tool_result":
                lines.append(f"[tool result] {str(b['content'])[:max_result_chars]}")
    return "\n".join(lines)


def compact(model, task: str, messages: list[dict]) -> tuple[list[dict], int, int]:
    summary, tin, tout = model.summarize(HANDOVER_PROMPT.format(transcript=_render(messages)))
    new_messages = [{"role": "user", "content": (
        f"{task}\n\n<handover>\n{summary}\n</handover>\n"
        "Your earlier context was compacted into the handover above. "
        "Re-read any file before editing it.")}]
    return new_messages, tin, tout
