"""Loading, filtering and settings shared by every page (the sidebar)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

from . import loader, rules, synth, taxonomy

EXPORTS_DIR = Path(__file__).resolve().parents[1] / "exports"
TIMEZONES = ["UTC", "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
             "Europe/London", "Europe/Paris", "Europe/Berlin", "Asia/Kolkata", "Asia/Singapore", "Asia/Tokyo",
             "Australia/Sydney"]


@dataclass
class Ctx:
    records: pd.DataFrame      # all records of the selected exports; `t` = time in the chosen timezone
    tags: pd.DataFrame         # one row per (record, sensitive topic) from the lexicon
    files: pd.DataFrame        # one row per file found
    labels: list[str]
    notes: list[str]
    tz: str
    semantic: bool             # meaning search switched on in the sidebar

    @property
    def empty(self) -> bool:
        return self.records.empty

    def stage(self, *stages: str) -> pd.DataFrame:
        return self.records[self.records["stage"].isin(stages)]


def local_timezone() -> str:
    """IANA name of this computer's timezone (e.g. America/New_York), or UTC."""
    tz = os.environ.get("TZ")
    if tz:
        return tz
    try:
        link = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in link:
            return link.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    return "UTC"


def _signature(path: Path) -> float:
    try:
        if path.is_file():
            return path.stat().st_mtime
        return max((p.stat().st_mtime for p in path.rglob("*") if p.suffix in (".json", ".html")), default=0.0)
    except OSError:
        return 0.0


@st.cache_data(show_spinner="Reading the export…", max_entries=8)
def _load(path: str, signature: float):
    e = loader.load_export(path)
    return e.records, e.files, e.platform, e.notes


@st.cache_data(show_spinner="Tagging sensitive topics…", max_entries=6)
def _tag(records: pd.DataFrame, lexicon_mtime: float) -> pd.DataFrame:
    return taxonomy.tag(records)


def _enrich(r: pd.DataFrame, tz: str) -> pd.DataFrame:
    """Local time, and for ads the post URL and caption pulled out of the record text."""
    r = r.copy()
    r["t"] = r["timestamp"].dt.tz_convert(tz)
    ads = r["stage"].eq(rules.AD_DELIVERY)
    r["url"] = ""
    r.loc[ads, "url"] = r.loc[ads, "text"].str.extract(r"(?:^|· )URL: (\S+)", expand=False).fillna("")
    r["caption"] = r["text"].str.extract(r"(?:^|· )Caption: (.*?)(?: · [A-Z][\w' ]+: |$)", expand=False).fillna("")
    return r


def exports() -> dict[str, Path]:
    """Exports in the exports/ folder plus any added by path, by label."""
    extra = st.session_state.setdefault("extra_paths", [])
    found = loader.discover(EXPORTS_DIR) + [Path(p) for p in extra if Path(p).exists()]
    return {p.stem: p for p in found}


def sidebar() -> Ctx:
    sb = st.sidebar
    sb.markdown("### Meta Data Explorer")
    sb.caption("Runs on this computer only. Nothing is uploaded.")

    extra = st.session_state.setdefault("extra_paths", [])
    by_label = exports()
    if not by_label:
        sb.info("No export found yet. Put your unzipped export folder (or the .zip) in the `exports` folder, "
                "add one stored elsewhere below, or try the demo data.")
        if sb.button("Create demo data", type="primary", width="stretch"):
            synth.write_demo(EXPORTS_DIR)
            st.rerun()

    real = [l for l in by_label if not l.startswith("demo_")]
    want = [l for l in st.session_state.get("select", []) if l in by_label]
    default = want or real[-1:] or list(by_label)
    chosen = sb.multiselect("Exports to analyse", list(by_label), default=default,
                            help="Each folder or .zip inside `exports/` is one export. Several downloads of the same "
                                 "account can be combined; repeated records are counted once.")
    with sb.expander("Add an export stored elsewhere"):
        p = st.text_input("Folder or .zip path", placeholder="/Users/you/Downloads/instagram-export")
        if st.button("Add") and p:
            if Path(p).expanduser().exists():
                extra.append(str(Path(p).expanduser()))
                st.rerun()
            else:
                st.error("That path does not exist.")
        if by_label and not any(l.startswith("demo_") for l in by_label) and st.button("Create demo data"):
            synth.write_demo(EXPORTS_DIR)
            st.rerun()

    zones = TIMEZONES if local_timezone() in TIMEZONES else [local_timezone()] + TIMEZONES
    tz = sb.selectbox("Timezone", zones, index=zones.index(local_timezone()),
                      help="The export stores times in UTC. Pick where you were.")
    period = sb.selectbox("Period", ["All time", "Last 12 months", "Last 90 days", "Last 30 days"])

    with sb.expander("Settings"):
        semantic = st.toggle("Meaning search", value=False,
                             help="Find interests, advertisers and accounts close in meaning to a topic, not only "
                                  "keyword matches. Downloads a small open model (BAAI/bge-small-en-v1.5, about "
                                  "130 MB) once; it then runs on this computer.")
        if semantic:
            from . import semantic as sem
            if not sem.available():
                st.warning("Install the optional package first:  `pip install sentence-transformers`")
                semantic = False

    recs, files, notes = [], [], []
    for label in chosen:
        path = by_label[label]
        r, f, platform, n = _load(str(path), _signature(path))
        r = r.assign(dataset=label)
        f = f.copy()
        f.insert(0, "dataset", label)
        recs.append(r)
        files.append(f)
        notes += [f"{label}: {x}" for x in n]
        sb.caption(f"**{label}** · {platform} · {len(r):,} records")

    if recs:
        records = pd.concat(recs, ignore_index=True)
        # several downloads overlap: the same record (same kind, name, text, time) counts once
        records = records.drop_duplicates(["stage", "kind", "name", "text", "timestamp"]).reset_index(drop=True)
        files_df = pd.concat(files, ignore_index=True)
    else:
        records = pd.DataFrame(columns=["dataset", "platform", "name", "text", "event_type", "flags",
                                        "source_file", "stage", "kind", "timestamp"])
        records["timestamp"] = pd.to_datetime(records["timestamp"], utc=True)
        files_df = pd.DataFrame(columns=["dataset", "file", "size_kb", "status", "stage", "kind", "records"])

    if period != "All time" and records["timestamp"].notna().any():
        days = {"Last 12 months": 365, "Last 90 days": 90, "Last 30 days": 30}[period]
        cutoff = records["timestamp"].max() - pd.Timedelta(days=days)
        records = records[records["timestamp"].isna() | (records["timestamp"] >= cutoff)]
        sb.caption("Records without a date (such as interests) are always kept.")

    records = _enrich(records.reset_index(drop=True), tz)
    tags = (_tag(records.drop(columns=["flags", "t"]), taxonomy.LEXICON_PATH.stat().st_mtime) if len(records)
            else records.drop(columns=["flags"]).assign(topic=[], tier=[], term=[]))
    if any(l.startswith("demo_") for l in chosen):
        sb.warning("Demo exports are synthetic. Every name in them is invented.")
    ctx = Ctx(records=records, tags=tags, files=files_df, labels=chosen, notes=notes, tz=tz, semantic=semantic)
    st.session_state["ctx"] = ctx
    return ctx


def get() -> Ctx:
    return st.session_state["ctx"]


def need_data(ctx: Ctx) -> bool:
    if ctx.empty:
        st.info("Select or add an export in the sidebar to begin. To try the tool first, use **Create demo data**.")
        return False
    return True
