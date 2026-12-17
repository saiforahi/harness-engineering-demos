"""All harness knobs in one place. Each flag maps to one slide in the talk."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from .dotenv import load_dotenv

# Load .env before the defaults below read os.environ.
DOTENV_PATH = load_dotenv()


@dataclass
class HarnessConfig:
    name: str = "default"

    # Model
    provider: str = os.environ.get("HARNESS_PROVIDER", "auto")   # auto | anthropic | bedrock
    model: str = os.environ.get("HARNESS_MODEL", "claude-sonnet-5-5")
    max_output_tokens: int = 4096

    # Loop limits (runaway protection)
    max_steps: int = 30
    max_total_tokens: int = 400_000

    # Context management
    context_limit: int = 200_000
    compact_at: float = 0.6          # compact when a turn's input exceeds 60% of the window
    tool_output_limit: int = 6_000   # chars per tool result before truncation

    # Project memory
    load_agents_md: bool = True      # inject AGENTS.md into the system prompt

    # Verification
    post_write_compile_check: bool = True   # hook: py_compile after every .py write
    verify_on_stop: bool = True             # hook: run tests before accepting "done"
    self_review_on_stop: bool = False       # hook: one self-review pass against the spec before "done"
    verify_command: str = "python run_tests.py tests"
    max_verify_retries: int = 3

    # Permissions
    protected_paths: list[str] = field(default_factory=lambda: ["tests/", "run_tests.py"])
    approval_mode: str = "ask"       # tier-3 actions: ask | deny | allow
    command_timeout: int = 60

    # Cost reporting (USD per million tokens; leave 0 to report tokens only)
    price_in_per_mtok: float = float(os.environ.get("HARNESS_PRICE_IN", "0"))
    price_out_per_mtok: float = float(os.environ.get("HARNESS_PRICE_OUT", "0"))

    def cost(self, tokens_in: int, tokens_out: int) -> float | None:
        if not (self.price_in_per_mtok or self.price_out_per_mtok):
            return None
        return (tokens_in * self.price_in_per_mtok + tokens_out * self.price_out_per_mtok) / 1e6
