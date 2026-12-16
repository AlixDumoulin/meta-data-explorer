"""Tag records with sensitive topics using an editable lexicon.

Two tiers per topic:
  explicit - the text names the topic ("therapy", "depression")
  proxy    - an ordinary interest that correlates with it ("meditation")

The split matters for the project: platform rules restrict *explicit*
sensitive categories, while proxies remain available.

A lexicon is transparent and runs offline, but it is crude: it misses
anything not in the list and it produces false positives. Every match shows
the term that triggered it, so matches can be checked by hand.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

LEXICON_PATH = Path(__file__).with_name("lexicon.json")
TIERS = ("explicit", "proxy")


def _term_rx(term: str) -> str:
    term = term.strip().lower()
    if term.endswith("*"):
        return r"\b" + re.escape(term[:-1]) + r"\w*"
    return r"\b" + re.escape(term) + r"\b"


@lru_cache(maxsize=4)
def _load(mtime: float) -> dict[str, dict[str, re.Pattern]]:
    data = json.loads(LEXICON_PATH.read_text(encoding="utf8"))
    out: dict[str, dict[str, re.Pattern]] = {}
    for cat, tiers in data["categories"].items():
        out[cat] = {}
        for tier in TIERS:
            terms = [t for t in tiers.get(tier, []) if t.strip()]
            if terms:
                # longest first so "mental health" wins over "health"
                terms = sorted(terms, key=len, reverse=True)
                out[cat][tier] = re.compile("(" + "|".join(_term_rx(t) for t in terms) + ")",
                                            re.IGNORECASE)
    return out


def lexicon() -> dict[str, dict[str, re.Pattern]]:
    return _load(LEXICON_PATH.stat().st_mtime)


def categories() -> list[str]:
    return list(lexicon().keys())


def lexicon_terms() -> pd.DataFrame:
    data = json.loads(LEXICON_PATH.read_text(encoding="utf8"))
    rows = [{"topic": c, "tier": t, "term": term}
            for c, tiers in data["categories"].items() for t in TIERS for term in tiers.get(t, [])]
    return pd.DataFrame(rows)


def tag(df: pd.DataFrame) -> pd.DataFrame:
    """Return one row per (record, topic) match.

    Columns: all record columns + topic, tier, term.
    A record matching both tiers for a topic is reported as explicit.
    """
    if df.empty:
        return df.assign(topic=[], tier=[], term=[])
    hay = (df["name"].fillna("") + " \n " + df["text"].fillna("")).str.lower()
    uniq = pd.Series(hay.unique())
    frames = []
    for cat, tiers in lexicon().items():
        found: dict[str, tuple[str, str]] = {}
        for tier in ("proxy", "explicit"):       # explicit overwrites proxy
            rx = tiers.get(tier)
            if rx is None:
                continue
            m = uniq.str.extract(rx, expand=False)
            for text, term in zip(uniq[m.notna()], m[m.notna()]):
                found[text] = (tier, term)
        if not found:
            continue
        mask = hay.isin(found.keys())
        part = df[mask].copy()
        pairs = hay[mask].map(found)
        part["topic"] = cat
        part["tier"] = pairs.str[0].values
        part["term"] = pairs.str[1].values
        frames.append(part)
    if not frames:
        return df.iloc[0:0].assign(topic=[], tier=[], term=[])
    return pd.concat(frames, ignore_index=True)
