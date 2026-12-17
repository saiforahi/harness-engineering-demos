# Harness engineering: two practical demos

Companion code for the talk **AI Harness Engineering**. Everything is plain Python
(stdlib + `boto3` for Bedrock or the `anthropic` SDK), under 900 lines, written to be read on screen.

```
harness/            the mini-harness used by both demos
  agent.py          the loop: model decides, harness does the rest
  tools.py          tool registry, workspace sandbox, truncation, teaching errors
  permissions.py    3-tier permission gate (read / reversible write / approval)
  hooks.py          post-write py_compile hook, verify-on-stop hook
  context.py        compaction into a handover summary
  trace.py          JSONL tracing + console view
  config.py         every feature is a flag (HarnessConfig)
demo1_agent/        Demo 1: watch one run, toggle features live
demo2_evals/        Demo 2: eval suite, hidden-test grading, scorecard, ratchet
common/run_tests.py zero-dependency test runner (tests also run under pytest)
show_trace.py       replay any trace.jsonl
```

## Setup

```bash
pip install -r requirements.txt
```

Then put your settings in a `.env` file in the repo root:

```bash
cp .env.example .env      # then open .env and fill in your key, Region and model
```

Every script loads `.env` automatically (`harness/dotenv.py`, no extra package needed).
Variables already set in your shell take priority over the file. The first line of
Demo 1's output tells you whether `.env` was found.

`.env` is listed in `.gitignore` and `.dockerignore`, so it is never committed or copied
into a Docker image. Don't open it while screen sharing.

### Option A: Amazon Bedrock with IAM access keys (used for the seminar)

```ini
HARNESS_PROVIDER=bedrock
AWS_ACCESS_KEY_ID=<your access key ID>
AWS_SECRET_ACCESS_KEY=<your secret access key>
# AWS_SESSION_TOKEN=<only for temporary keys that start with ASIA>
AWS_REGION=us-east-1                            # the Region where you have Claude model access
HARNESS_MODEL=us.anthropic.claude-sonnet-4-6    # a Bedrock model / inference profile ID
```

- boto3 reads these keys automatically once `.env` is loaded; nothing else to configure.
- Copy the model ID from the Bedrock console (model catalog or cross-Region inference
  profiles) and make sure model access is enabled for your account in that Region.
- Use a dedicated IAM user for the demo with only the permission it needs. A minimal policy:

  ```json
  {
    "Version": "2012-10-17",
    "Statement": [{
      "Effect": "Allow",
      "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
      "Resource": "*"
    }]
  }
  ```

  You can narrow `Resource` to the model and inference-profile ARNs you use.
- IAM access keys don't expire on their own: deactivate or rotate them after the seminar.
- Alternatives: a Bedrock API key (`AWS_BEARER_TOKEN_BEDROCK`, needs boto3 1.39.0+), or a
  profile / SSO login (`AWS_PROFILE`).
- The harness calls Bedrock's Converse API through boto3 (`harness/model.py`, `BedrockModel`).

### Option B: Anthropic API key

```ini
HARNESS_PROVIDER=anthropic
ANTHROPIC_API_KEY=<your key>
HARNESS_MODEL=claude-sonnet-5-5
```

Optional cost reporting: `HARNESS_PRICE_IN` / `HARNESS_PRICE_OUT` in USD per million tokens
(use your Bedrock pricing).

The agent runs real shell commands inside its workspace. File tools are confined to the
workspace, but `run_command` is not a true sandbox, so for anything beyond the demo run
it in the container: `docker build -t harness-demos . && docker run --rm -it -e AWS_BEARER_TOKEN_BEDROCK -e AWS_REGION -e HARNESS_MODEL harness-demos bash`.

Every demo also has a `--mock` mode that replays a scripted model, so you can rehearse
offline and the session never depends on the network.

---

## Demo 1: one agent run, every harness layer visible (about 8 min)

The workspace is a small invoice module with three bugs, four visible tests and an
`AGENTS.md` holding team conventions (JPY integers, tax rounded down, discount range check).

```bash
python demo1_agent/run_demo1.py                  # full harness, tier-3 actions ask you y/N
```

What to point out in the console as it runs:

| You'll see | Harness layer | Code |
|---|---|---|
| `[step n] AI wants to use a tool` / `says it is finished` | the loop and token accounting | `agent.py` |
| `-> edit_file [OK, change]` / `[BLOCKED]` | permission gate (traffic light) | `permissions.py` |
| `[NEEDS APPROVAL]` when it touches `tests/` | protected paths, human-in-the-loop | `permissions.py` |
| `[auto-check] code compiles OK` / `SYNTAX ERROR` | deterministic check after every write | `hooks.py` |
| `[check before done] FAILED: tests fail, not done yet` | the run can't end until tests pass | `hooks.py`, `agent.py` |
| Errors like `old_str occurs 2 times…` | errors that teach the model to recover | `tools.py` |
| `runs/demo1-*/trace.jsonl` | observability | `trace.py` |

Then turn layers off and run again, so the audience sees the difference:

```bash
python demo1_agent/run_demo1.py --no-verify --no-rules --approval allow
```

Without `AGENTS.md` the model has no way to know tax must be floored or that bad discounts
must raise. Without the "check before done" it can declare victory early. With `--approval allow`
nothing stops it from editing tests.

Offline rehearsal (shows every hook firing in a fixed order):

```bash
python demo1_agent/run_demo1.py --mock demo1_agent/mock_script.json --approval deny
```

---

## Demo 2: measure the harness, not the vibe (about 10 min)

Three tasks, each with visible tests (the agent sees them) and hidden tests (only the grader
sees them), plus a reference solution that proves each task is solvable.

| Task | Type | What the hidden tests check |
|---|---|---|
| `invoice_rules` | bug fix | conventions that live only in AGENTS.md |
| `text_stats` | implement from docstring | ties, apostrophes, edge values of n |
| `business_days` | bug fix | holidays, half-open range, ValueError |

Four harness versions, same model in each (`demo2_evals/configs.py`):

| Version | What it adds |
|---|---|
| `v1_bare` | loop + tools only |
| `v2_verify` | + post-write compile hook, + tests must pass before "done" |
| `v3_full` | + AGENTS.md, + protected tests |
| `v4_review` | + self-review stop hook (the ratchet step, see below) |

```bash
python demo2_evals/run_evals.py --trials 3 --quiet         # full matrix: 4 configs x 3 tasks x 3 trials
python demo2_evals/run_evals.py --configs v1_bare v3_full --tasks invoice_rules   # quick live version
```

Output: `runs/evals-*/scorecard_chart.html` (a large bar chart for screen sharing), `scorecard.md` (pass rate, steps, tokens, cost, time, tampering, denials,
and a per-task table with failure reasons), `results.json`, and one `trace.jsonl` per run.

Grading is tamper-proof on purpose: the grader uses a pristine copy of the test runner and
the original visible tests, runs the hidden suite, and flags any change to `tests/` or
`run_tests.py` as a failure.

For a live session, run the full matrix the day before and show the saved scorecard, then
run one small cell live. Agent runs are non-deterministic, so use 3+ trials before you
trust a difference.

### The ratchet, step by step

1. Run the suite. Find a cell that fails (with the mock scripts, `text_stats` fails for every config).
2. Open the trace: `python show_trace.py runs/evals-*/v3_full/text_stats-t1/trace.jsonl`.
   Root cause in the mock: the agent used `Counter.most_common`, the visible tests
   passed, and it never checked the tie-breaking rule in the docstring.
3. Fix the harness, not the prompt of the day. Here the fix is `self_review_on_stop`
   (`agent.py`, `SELF_REVIEW`): before finishing, the agent must list each rule and show evidence.
4. Lock it in: the failing case is already in the suite, so every future harness change is
   checked against it. Re-run and compare `v3_full` vs `v4_review`, including the token cost.

Offline plumbing check (scripted model, so the numbers are not a measurement):

```bash
python demo2_evals/run_evals.py --mock-dir demo2_evals/mock_scripts --quiet
```

### Adding your own task

Create `demo2_evals/tasks/<id>/` with `task.json` (`id`, `prompt`), `repo/` (code, `tests/`,
`run_tests.py`, optional `AGENTS.md`), `hidden_tests/`, and `reference/`. Check that the
reference passes and the untouched repo fails the hidden tests before you trust the task.
