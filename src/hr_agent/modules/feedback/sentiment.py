"""A small, transparent sentiment score for short English comments: positive words minus negative words, with simple negation. Deterministic, runs locally, sends nothing anywhere.

It is a rough signal for aggregates and is wrong on sarcasm, mixed comments and anything not in English. It is never shown for one comment and never used about a person.
"""
import re

POSITIVE = {"good", "great", "excellent", "happy", "supportive", "helpful", "clear", "fair", "flexible", "friendly", "respectful", "enjoy", "enjoyed", "love", "positive", "improved", "better", "growth",
            "recognised", "recognized", "appreciated", "trust", "balanced", "collaborative", "motivated", "comfortable", "safe", "transparent", "learning", "opportunity"}
NEGATIVE = {"bad", "poor", "terrible", "unhappy", "stressed", "stress", "unfair", "unclear", "overworked", "exhausted", "burnout", "toxic", "ignored", "frustrated", "frustrating", "worse", "slow",
            "underpaid", "confusing", "pressure", "unsafe", "micromanaged", "tired", "anxious", "disrespect", "disrespected", "delay", "delayed", "lack", "lacking", "stuck"}
NEGATORS = {"not", "no", "never", "hardly", "without", "isn't", "wasn't", "don't", "doesn't", "didn't", "cannot", "can't"}
STOPWORDS = set("the a an and or but to of in on at for with is are was were be been it its this that i we our my me you they them have has had do does did so very too as by from not no".split())
_WORD = re.compile(r"[a-z']+")


def words(comment: str) -> list[str]:
    return _WORD.findall(comment.lower())


def score(comment: str) -> int:
    """-3 to 3. A positive or negative word counts one; a negator within the two words before it flips it."""
    toks = words(comment)
    total = 0
    for i, w in enumerate(toks):
        s = 1 if w in POSITIVE else -1 if w in NEGATIVE else 0
        if s and any(t in NEGATORS for t in toks[max(0, i - 2):i]):
            s = -s
        total += s
    return max(-3, min(3, total))


def common_words(comments: list[str], min_count: int) -> list[tuple[str, int]]:
    """Words used in at least `min_count` different comments (so no single person's wording is exposed), most common first."""
    seen: dict[str, int] = {}
    for c in comments:
        for w in {w for w in words(c) if len(w) > 3 and w not in STOPWORDS}:
            seen[w] = seen.get(w, 0) + 1
    return sorted(((w, n) for w, n in seen.items() if n >= min_count), key=lambda x: (-x[1], x[0]))[:10]
