"""Small statistics used by the pages: topic matching, daily shares and the arrival (burst) test."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import rules


def term_regex(terms: list[str]) -> re.Pattern | None:
    """Whole-word match for each term; a trailing * matches any ending (run* -> running, runner)."""
    parts = []
    for t in terms:
        t = t.strip().lower()
        if not t:
            continue
        parts.append(r"\b" + re.escape(t[:-1]) + r"\w*" if t.endswith("*") else r"\b" + re.escape(t) + r"\b")
    return re.compile("(?:" + "|".join(sorted(parts, key=len, reverse=True)) + ")", re.I) if parts else None


def match(records: pd.DataFrame, rx: re.Pattern | None, extra_names: set[str] | None = None) -> pd.Series:
    """Records whose name or text matches the terms, or whose name is in extra_names."""
    hit = pd.Series(False, index=records.index)
    if rx is not None:
        hay = records["name"].fillna("") + " \n " + records["text"].fillna("")
        hit |= hay.str.contains(rx, na=False)
    if extra_names:
        hit |= records["name"].isin(extra_names)
    return hit


def daily_share(ads: pd.DataFrame, on_topic: pd.Series) -> pd.DataFrame:
    """Per day: all ads, ads on the topic, and the share."""
    d = ads.dropna(subset=["t"]).assign(on=on_topic.reindex(ads.index).fillna(False).values)
    g = d.groupby(d["t"].dt.floor("D"))["on"].agg(["sum", "count"]).rename(columns={"sum": "topic", "count": "all"})
    g["share"] = g["topic"] / g["all"]
    return g


def arrival_test(ads: pd.DataFrame, topic_advertisers: set[str], n_perm: int = 20_000, seed: int = 538) -> dict | None:
    """Did the topic's advertisers first appear later in the period than other advertisers?

    Arrival = an advertiser's first ad in the selected data. The statistic is the mean arrival time of the topic's
    advertisers (0 = start of the period, 1 = end). The p-value is the share of random relabellings (the topic
    label reassigned at random among all advertisers) in which a group of the same size arrived at least as late.
    'First ad' means first in the export, not first ever: the export only covers a limited period.
    """
    d = ads.dropna(subset=["t"])
    if d.empty or not topic_advertisers:
        return None
    first = d.groupby("name")["t"].min()
    start, end = d["t"].min(), d["t"].max()
    span = (end - start).total_seconds()
    if span <= 0:
        return None
    pos = ((first - start).dt.total_seconds() / span)
    is_topic = pos.index.isin(list(topic_advertisers))
    k = int(is_topic.sum())
    if k == 0 or k == len(pos):
        return None
    x, allpos = pos[is_topic].to_numpy(), pos.to_numpy()
    rng = np.random.default_rng(seed)
    sims = np.array([rng.choice(allpos, k, replace=False).mean() for _ in range(n_perm)])
    last48 = (end - first) <= pd.Timedelta(hours=48)
    return {"first": first, "is_topic": pd.Series(is_topic, index=pos.index), "start": start, "end": end,
            "n_topic": k, "n_other": len(pos) - k, "mean_topic": float(x.mean()), "mean_other": float(pos[~is_topic].mean()),
            "p_later": float((sims >= x.mean()).mean()),
            "late48_topic": float(last48[is_topic].mean()), "late48_other": float(last48[~is_topic].mean())}


def ad_records(records: pd.DataFrame) -> pd.DataFrame:
    """Ads the user was shown (viewed), falling back to every ad record if the export has no 'ad viewed' file."""
    ads = records[records["stage"].eq(rules.AD_DELIVERY)]
    viewed = ads[ads["kind"].eq("ad viewed")]
    return viewed if len(viewed) else ads
