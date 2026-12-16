"""Analysis helpers shared by the app and by notebooks."""
from __future__ import annotations

import re

import pandas as pd

from . import rules

FLAG_LABEL = {
    "has_data_file_custom_audience": "Uploaded a list that includes you",
    "has_remarketing_custom_audience": "Website / app activity",
    "has_in_person_store_visit": "Recorded an in-person store visit",
}
DIRECT_LIST = "Advertiser holds your data"
DIRECT_OFF = "Business sent your activity to Meta"
TOPICAL = "Topic signal only"
NO_TRACE = "No trace in the export"
VERDICTS = [DIRECT_LIST, DIRECT_OFF, TOPICAL, NO_TRACE]

_STOP = {"the", "and", "inc", "llc", "ltd", "co", "com", "www", "app", "official", "shop", "store", "example"}


def flag_label(key: str) -> str:
    """Short name of a relationship between an advertiser and you (older exports: booleans; newer: list labels)."""
    if key in FLAG_LABEL:
        return FLAG_LABEL[key]
    low = key.lower()
    if "store" in low and "visit" in low:
        return "Recorded an in-person store visit"
    if "website" in low or "interaction" in low or "remarketing" in low:
        return "Website / app activity"
    if "list" in low or "audience" in low:
        return "Uploaded a list that includes you"
    return key.replace("has_", "").replace("_", " ").capitalize()


def tokens(name: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", str(name).lower()) if len(t) >= 4 and t not in _STOP}


def key(name: str) -> str:
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def same_business(advertiser: str, other: str) -> bool:
    """Loose name match between an advertiser and an off-Meta business or domain."""
    a, b = key(advertiser), key(re.sub(r"\.(com|org|net|io|co|fr|example|app)\b.*$", "", str(other).lower()))
    if len(a) >= 5 and len(b) >= 5 and (a in b or b in a):
        return True
    ta, tb = tokens(advertiser), tokens(other)
    return bool(ta and tb and len(ta & tb) >= min(2, len(ta), len(tb)) and len(ta & tb) >= 1
                and (len(ta & tb) >= 2 or ta <= tb or tb <= ta))


def advertiser_flags(records: pd.DataFrame) -> pd.DataFrame:
    """One row per advertiser holding your data, one boolean column per relationship."""
    d = records[records["stage"] == rules.ADVERTISER]
    rows: dict[str, dict] = {}
    for name, flags in zip(d["name"], d["flags"]):
        row = rows.setdefault(name, {})
        for k, v in (flags or {}).items():
            row[flag_label(k)] = bool(row.get(flag_label(k), False) or v)
    out = pd.DataFrame.from_dict(rows, orient="index").fillna(False)
    out.index.name = "advertiser"
    return out.reset_index()


def trace(records: pd.DataFrame, tags: pd.DataFrame, topic: str, extra_advertisers: list[str] | None = None,
          tiers: tuple[str, ...] = ("explicit", "proxy")) -> pd.DataFrame:
    """For each advertiser whose ads touch `topic`, what in the export could explain the ad?

    Returns one row per advertiser: ads, first_ad, tier, verdict, evidence.
    """
    ads = records[records["stage"] == rules.AD_DELIVERY]
    t = tags[(tags["topic"] == topic) & tags["tier"].isin(tiers)]
    tier_by_adv = t[t["stage"] == rules.AD_DELIVERY].groupby("name")["tier"].agg(
        lambda s: "explicit" if "explicit" in set(s) else "proxy").to_dict()
    for a in extra_advertisers or []:
        tier_by_adv.setdefault(a, "added by hand")
    if not tier_by_adv:
        return pd.DataFrame(columns=["advertiser", "ads", "first_ad", "tier", "verdict", "evidence"])

    holders = set(records.loc[records["stage"] == rules.ADVERTISER, "name"])
    holder_keys = {key(h): h for h in holders}
    off_names = list(records.loc[records["stage"] == rules.OFF_PLATFORM, "name"].unique())
    signals = t[t["stage"].isin([rules.PROVIDED, rules.ON_PLATFORM, rules.OFF_PLATFORM])]

    rows = []
    for adv, tier in tier_by_adv.items():
        mine = ads[ads["name"] == adv]
        first = mine["timestamp"].min()
        k = key(adv)
        if k in holder_keys or any(len(h) >= 5 and k.startswith(h) for h in holder_keys):
            verdict, evidence = DIRECT_LIST, "Listed under advertisers using your activity or information"
        else:
            hit = next((o for o in off_names if same_business(adv, o)), None)
            if hit:
                verdict, evidence = DIRECT_OFF, f"Off-Meta events from {hit}"
            else:
                prior = signals if pd.isna(first) else signals[signals["timestamp"].isna() | (signals["timestamp"] <= first)]
                if len(prior):
                    kinds = prior["kind"].value_counts().head(3)
                    verdict = TOPICAL
                    evidence = "Earlier signals on this topic: " + ", ".join(f"{n} {k}" for k, n in kinds.items())
                else:
                    verdict, evidence = NO_TRACE, "Nothing on this topic before the first ad"
        rows.append({"advertiser": adv, "ads": len(mine), "first_ad": first, "tier": tier,
                     "verdict": verdict, "evidence": evidence})
    return pd.DataFrame(rows).sort_values("ads", ascending=False).reset_index(drop=True)


def profile(tags: pd.DataFrame, stages: list[str], include_explicit: bool = True) -> pd.DataFrame:
    """Lexicon-based profile from input stages: signals and distinct sources per topic."""
    t = tags[tags["stage"].isin(stages)]
    if not include_explicit:
        t = t[t["tier"] == "proxy"]
    if t.empty:
        return pd.DataFrame(columns=["topic", "signals", "explicit", "proxy", "sources", "stages"])
    g = t.groupby("topic")
    out = pd.DataFrame({
        "signals": g.size(),
        "explicit": g["tier"].apply(lambda s: int((s == "explicit").sum())),
        "proxy": g["tier"].apply(lambda s: int((s == "proxy").sum())),
        "sources": g["name"].nunique(),
        "stages": g["stage"].nunique(),
    }).reset_index()
    return out.sort_values("signals", ascending=False).reset_index(drop=True)


def set_compare(a: set, b: set) -> dict:
    return {"only_a": sorted(a - b), "both": sorted(a & b), "only_b": sorted(b - a)}
