"""Harness versions under test. Same model in every one; only the harness changes."""
from harness import HarnessConfig

COMMON = dict(approval_mode="deny", max_steps=25)

CONFIGS = {
    # v1: a bare loop. No project rules, no checks, nothing protected.
    "v1_bare": HarnessConfig(name="v1_bare", load_agents_md=False, verify_on_stop=False,
                             post_write_compile_check=False, protected_paths=[], **COMMON),
    # v2: + verification (post-write compile hook, tests must pass before "done")
    "v2_verify": HarnessConfig(name="v2_verify", load_agents_md=False, verify_on_stop=True,
                               post_write_compile_check=True, protected_paths=[], **COMMON),
    # v3: + project rules (AGENTS.md) + protected tests. The full harness.
    "v3_full": HarnessConfig(name="v3_full", load_agents_md=True, verify_on_stop=True,
                             post_write_compile_check=True, **COMMON),
    # v4: the ratchet step. text_stats kept failing on rules the agent never checked,
    # so we added a self-review stop hook. Re-run the suite to see if it pays for its tokens.
    "v4_review": HarnessConfig(name="v4_review", load_agents_md=True, verify_on_stop=True,
                               self_review_on_stop=True, post_write_compile_check=True, **COMMON),
}
