"""mini-harness: a small, readable agent harness for teaching harness engineering.

Every reliability feature is a separate, switchable piece so you can turn it
on and off and measure the difference (see demo2_evals).
"""
from .config import HarnessConfig
from .agent import run_agent, RunResult

__all__ = ["HarnessConfig", "run_agent", "RunResult"]
