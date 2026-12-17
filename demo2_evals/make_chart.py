"""Turn results.json into a large, screen-share-friendly bar chart (scorecard_chart.html).

    python demo2_evals/make_chart.py runs/evals-<timestamp>/results.json
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from statistics import mean

LABELS = {
    "v1_bare": "Bare loop",
    "v2_verify": "+ automatic checks",
    "v3_full": "+ rulebook & protected tests",
    "v4_review": "+ self-review before done",
}


def build(results_path: Path, mock: bool = False) -> Path:
    rows = json.loads(results_path.read_text(encoding="utf-8"))
    configs = list(dict.fromkeys(r["config"] for r in rows))
    bars = []
    for c in configs:
        rs = [r for r in rows if r["config"] == c]
        rate = 100 * sum(r["passed"] for r in rs) / len(rs)
        tokens = mean(r["tokens_in"] + r["tokens_out"] for r in rs)
        bars.append((c, rate, sum(r["passed"] for r in rs), len(rs), tokens))
    model = rows[0].get("model", "") if rows else ""
    items = "\n".join(
        f'<div class="row"><div class="name">{html.escape(LABELS.get(c, c))}<small>{c}</small></div>'
        f'<div class="track"><div class="bar" style="width:{max(rate, 1):.0f}%"></div></div>'
        f'<div class="val">{rate:.0f}%<small>{p}/{n} passed · {t:,.0f} tokens/task</small></div></div>'
        for c, rate, p, n, t in bars)
    note = ('<p class="mock">Mock run: scripted model, so these bars check the plumbing only. '
            'Re-run with a real model for real numbers.</p>') if mock else ""
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Harness scorecard</title>
<style>
body {{ font-family: Inter, Arial, sans-serif; background: #F3F0EA; color: #161A22; margin: 0; padding: 56px 72px; }}
h1 {{ font-size: 44px; margin: 0 0 8px; }} .sub {{ font-size: 24px; color: #5B606B; margin: 0 0 40px; }}
.row {{ display: grid; grid-template-columns: 420px 1fr 260px; gap: 24px; align-items: center; margin: 22px 0; }}
.name {{ font-size: 28px; font-weight: 600; }} small {{ display: block; font-size: 18px; color: #5B606B; font-weight: 400; }}
.track {{ background: #E6E0D4; border-radius: 12px; height: 56px; }}
.bar {{ background: #2F5FC4; border-radius: 12px; height: 56px; }}
.row:last-child .bar {{ background: #984512; }}
.val {{ font-size: 40px; font-weight: 700; }}
.mock {{ font-size: 22px; color: #984512; margin-top: 32px; }}
</style></head><body>
<h1>Same model, different harness</h1>
<p class="sub">Share of tasks passed (hidden tests) · {len(rows)} runs{(' · ' + html.escape(model)) if model else ''}</p>
{items}
{note}
</body></html>"""
    out = results_path.parent / "scorecard_chart.html"
    out.write_text(page, encoding="utf-8")
    return out


if __name__ == "__main__":
    print(build(Path(sys.argv[1])))
