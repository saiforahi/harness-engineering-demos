"""Small text statistics helpers."""
import re
from collections import Counter

WORD = re.compile(r"[a-z]+(?:'[a-z]+)*")


def top_words(text, n):
    if n <= 0:
        return []
    counts = Counter(WORD.findall(text.lower()))
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
