"""Model adapters. The harness only depends on `create()` and `summarize()`."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass


@dataclass
class ModelResponse:
    content: list[dict]          # Anthropic-style blocks: {"type": "text"|"tool_use", ...}
    stop_reason: str
    input_tokens: int
    output_tokens: int


class AnthropicModel:
    def __init__(self, model: str, max_tokens: int = 4096):
        import anthropic  # imported lazily so mock runs need no SDK

        self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
        self.model = model
        self.max_tokens = max_tokens

    def create(self, system: str, messages: list[dict], tools: list[dict]) -> ModelResponse:
        r = self.client.messages.create(
            model=self.model, max_tokens=self.max_tokens,
            system=system, messages=messages, tools=tools,
        )
        blocks = []
        for b in r.content:
            if b.type == "text":
                blocks.append({"type": "text", "text": b.text})
            elif b.type == "tool_use":
                blocks.append({"type": "tool_use", "id": b.id, "name": b.name, "input": b.input})
        return ModelResponse(blocks, r.stop_reason, r.usage.input_tokens, r.usage.output_tokens)

    def summarize(self, prompt: str) -> tuple[str, int, int]:
        r = self.client.messages.create(
            model=self.model, max_tokens=2000,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(b.text for b in r.content if b.type == "text")
        return text, r.usage.input_tokens, r.usage.output_tokens


def _to_converse_messages(messages: list[dict]) -> list[dict]:
    """Anthropic-style messages -> Bedrock Converse messages."""
    out = []
    for m in messages:
        content = m["content"]
        if isinstance(content, str):
            blocks = [{"text": content}] if content else []
        else:
            blocks = []
            for b in content:
                if b["type"] == "text" and b["text"]:
                    blocks.append({"text": b["text"]})
                elif b["type"] == "tool_use":
                    blocks.append({"toolUse": {"toolUseId": b["id"], "name": b["name"], "input": b["input"]}})
                elif b["type"] == "tool_result":
                    blocks.append({"toolResult": {
                        "toolUseId": b["tool_use_id"],
                        "content": [{"text": str(b["content"]) or "(empty)"}],
                        "status": "error" if b.get("is_error") else "success"}})
        out.append({"role": m["role"], "content": blocks or [{"text": "(empty)"}]})
    return out


def _from_converse_content(content: list[dict]) -> list[dict]:
    """Bedrock Converse content blocks -> Anthropic-style blocks used by the harness."""
    blocks = []
    for b in content:
        if "text" in b:
            blocks.append({"type": "text", "text": b["text"]})
        elif "toolUse" in b:
            t = b["toolUse"]
            blocks.append({"type": "tool_use", "id": t["toolUseId"], "name": t["name"], "input": t["input"]})
    return blocks


class BedrockModel:
    """Claude on Amazon Bedrock through the Converse API (boto3).

    Auth, in boto3's normal order: IAM access keys (AWS_ACCESS_KEY_ID +
    AWS_SECRET_ACCESS_KEY, plus AWS_SESSION_TOKEN for temporary keys), a Bedrock
    API key in AWS_BEARER_TOKEN_BEDROCK (boto3 >= 1.39.0), or a profile / SSO / IAM role.
    """

    def __init__(self, model: str, max_tokens: int = 4096, region: str | None = None, client=None):
        if client is None:
            try:
                import boto3  # imported lazily so other providers need no AWS SDK
            except ImportError:
                raise SystemExit("Bedrock needs boto3: pip install 'boto3>=1.39.0'")

            region = region or os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1"
            client = boto3.client("bedrock-runtime", region_name=region)
        self.client = client
        self.model = model
        self.max_tokens = max_tokens

    def _call(self, system: str | None, messages: list[dict], tools: list[dict] | None, max_tokens: int):
        kwargs = {"modelId": self.model, "messages": _to_converse_messages(messages),
                  "inferenceConfig": {"maxTokens": max_tokens}}
        if system:
            kwargs["system"] = [{"text": system}]
        if tools:
            kwargs["toolConfig"] = {"tools": [{"toolSpec": {
                "name": t["name"], "description": t["description"],
                "inputSchema": {"json": t["input_schema"]}}} for t in tools]}
        return self.client.converse(**kwargs)

    def create(self, system: str, messages: list[dict], tools: list[dict]) -> ModelResponse:
        r = self._call(system, messages, tools, self.max_tokens)
        usage = r.get("usage", {})
        return ModelResponse(_from_converse_content(r["output"]["message"]["content"]), r.get("stopReason", "end_turn"),
                             usage.get("inputTokens", 0), usage.get("outputTokens", 0))

    def summarize(self, prompt: str) -> tuple[str, int, int]:
        r = self._call(None, [{"role": "user", "content": prompt}], None, 2000)
        text = "".join(b.get("text", "") for b in r["output"]["message"]["content"])
        usage = r.get("usage", {})
        return text, usage.get("inputTokens", 0), usage.get("outputTokens", 0)


class MockModel:
    """Replays a JSON script of turns. For rehearsing demos offline and testing plumbing.

    Script format: [{"text": "...", "tool_calls": [{"name": "...", "input": {...}}]}, ...]
    A turn with no tool_calls ends the run (unless a stop hook pushes back).
    """

    def __init__(self, script_path: str):
        with open(script_path, encoding="utf-8") as f:
            self.turns = json.load(f)
        self.i = 0
        self.n_ids = 0

    def create(self, system, messages, tools) -> ModelResponse:
        est_in = len(system + json.dumps(messages) + json.dumps(tools)) // 4
        if self.i >= len(self.turns):
            return ModelResponse([{"type": "text", "text": "(mock script finished)"}], "end_turn", est_in, 10)
        turn = self.turns[self.i]
        self.i += 1
        blocks = []
        if turn.get("text"):
            blocks.append({"type": "text", "text": turn["text"]})
        for call in turn.get("tool_calls", []):
            self.n_ids += 1
            blocks.append({"type": "tool_use", "id": f"toolu_mock_{self.n_ids}",
                           "name": call["name"], "input": call["input"]})
        stop = "tool_use" if turn.get("tool_calls") else "end_turn"
        return ModelResponse(blocks, stop, est_in, len(json.dumps(turn)) // 4)

    def summarize(self, prompt: str):
        return "(mock handover summary)", len(prompt) // 4, 20


def pick_provider(cfg) -> str:
    """HARNESS_PROVIDER=anthropic|bedrock wins; otherwise detect from the keys that are set."""
    if cfg.provider in ("anthropic", "bedrock"):
        return cfg.provider
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_BEARER_TOKEN_BEDROCK") or os.environ.get("AWS_PROFILE"):
        return "bedrock"
    raise SystemExit("No model access configured. Put AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY (or another "
                     "option from .env.example) in .env, or pass --mock <script.json> for an offline rehearsal.")


def check_aws_keys():
    """Catch the common .env mistake of setting only one half of an IAM key pair."""
    if os.environ.get("AWS_ACCESS_KEY_ID") and not os.environ.get("AWS_SECRET_ACCESS_KEY"):
        raise SystemExit("AWS_ACCESS_KEY_ID is set but AWS_SECRET_ACCESS_KEY is missing. Add both to .env.")
    if os.environ.get("AWS_ACCESS_KEY_ID", "").startswith("ASIA") and not os.environ.get("AWS_SESSION_TOKEN"):
        raise SystemExit("These are temporary AWS keys (they start with ASIA): also add AWS_SESSION_TOKEN to .env.")


def make_model(cfg, mock_script: str | None = None):
    if mock_script:
        return MockModel(mock_script)
    if pick_provider(cfg) == "bedrock":
        if not cfg.model or cfg.model.startswith("claude-"):
            raise SystemExit("For Bedrock, set HARNESS_MODEL to a Bedrock model or inference profile ID, "
                             "e.g. us.anthropic.claude-sonnet-4-6 (copy it from the Bedrock console).")
        check_aws_keys()
        return BedrockModel(cfg.model, cfg.max_output_tokens)
    return AnthropicModel(cfg.model, cfg.max_output_tokens)
