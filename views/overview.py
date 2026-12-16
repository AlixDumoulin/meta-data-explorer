"""Overview: what the export contains, when each source starts and ends, and how much there is."""
import plotly.graph_objects as go
import streamlit as st

from mde import rules, state, ui

ctx = state.get()
ui.header("Overview",
          "What your export contains: every source Meta included, how many records each holds and the period it "
          "covers. Start here to know what the other pages can and cannot tell you.")
if not state.need_data(ctx):
    st.stop()
r = ctx.records
dated = r.dropna(subset=["t"])

ads = r[r.stage.eq(rules.AD_DELIVERY)]
c = st.columns(5)
c[0].metric("Records read", f"{len(r):,}")
c[1].metric("Period covered", f"{(dated.t.max() - dated.t.min()).days:,} days" if len(dated) else "—",
            help="From the oldest to the newest dated record, across all sources.")
c[2].metric("Ads you were shown", f"{len(ads):,}", help="Ad impressions recorded in the export.")
c[3].metric("Advertisers holding your data", f"{r.loc[r.stage.eq(rules.ADVERTISER), 'name'].nunique():,}")
c[4].metric("Interests & categories", f"{r.loc[r.stage.eq(rules.INFERRED), 'name'].nunique():,}",
            help="What Meta lists as your interests and the categories used to reach you.")

# ---------------------------------------------------------------- coverage
st.subheader("What each source covers")
cov = (dated[dated.stage.ne(rules.OTHER)].groupby(["stage", "kind"])
       .agg(records=("t", "size"), first=("t", "min"), last=("t", "max")).reset_index())
cov = cov[cov.records >= 3].sort_values("first")
if cov.empty:
    st.caption("No dated records.")
else:
    fig = go.Figure()
    for _, row in cov.iterrows():
        lab = f"{row.kind} ({row.records:,})"
        fig.add_scatter(x=[row["first"], row["last"]], y=[lab, lab], mode="lines+markers",
                        line=dict(color=ui.STAGE_COLOR.get(row.stage, ui.NEUTRAL), width=8),
                        marker=dict(size=9), showlegend=False,
                        hovertemplate=f"<b>{row.kind}</b><br>{row.records:,} records<br>"
                                      f"{ui.fmt_date(row['first'])} → {ui.fmt_date(row['last'])}<extra></extra>")
    ui.style(fig, max(240, 30 * len(cov) + 60), legend=False)
    fig.update_yaxes(categoryorder="array", categoryarray=[f"{k} ({n:,})" for k, n in zip(cov.kind, cov.records)][::-1])
    ui.show(fig)
    short = cov[(cov["last"] - cov["first"]).dt.days <= 10]
    ui.shows("Each bar runs from a source's oldest to its newest record (colour = where the data comes from). "
             + (f"Some sources cover only a few days ({', '.join(short.kind.head(3))}): Meta keeps a short history of "
                "those, so download your data regularly to see more than one week." if len(short) else
                "Long bars are histories Meta keeps for years; short ones are kept only briefly."))

# ---------------------------------------------------------------- table
with st.expander("Records and dates per source, as a table"):
    t = (r.groupby(["stage", "kind"]).agg(records=("name", "size"), first=("t", "min"), last=("t", "max"))
         .reset_index().sort_values(["stage", "records"], ascending=[True, False]))
    t["first"], t["last"] = t["first"].map(ui.fmt_date), t["last"].map(ui.fmt_date)
    ui.table(t.rename(columns={"stage": "where it comes from", "kind": "source"}), height=420)
    st.caption("Undated sources (empty dates), such as your interests, show what Meta held when you downloaded the export.")

# ---------------------------------------------------------------- stages
left, right = st.columns([1, 1.25], gap="large")
with left:
    st.subheader("Where the data comes from")
    counts = r.stage.value_counts().reindex(rules.STAGES).dropna().astype(int)
    ui.show(ui.hbar(counts.index, counts.values, colors=[ui.STAGE_COLOR[s] for s in counts.index], unit="records"))
    with st.expander("What each group means"):
        for s in rules.STAGES:
            st.markdown(f"**{s}** ({rules.STAGE_ORIGIN[s]}): {rules.STAGE_HELP[s]}")
with right:
    st.subheader("Activity per week")
    d = dated[dated.stage.isin([rules.ON_PLATFORM, rules.PROVIDED, rules.AD_DELIVERY])]
    if d.empty:
        st.caption("No dated activity.")
    else:
        span = (d.t.max() - d.t.min()).days
        freq, unit = ("D", "day") if span <= 60 else ("W-MON", "week")
        fig = go.Figure()
        for s in [rules.ON_PLATFORM, rules.PROVIDED, rules.AD_DELIVERY]:
            x = d[d.stage.eq(s)]
            if len(x):
                g = x.groupby(x.t.dt.tz_localize(None).dt.to_period(freq[0]).dt.start_time).size()
                fig.add_scatter(x=g.index, y=g.values, name=s, mode="lines", line=dict(color=ui.STAGE_COLOR[s], width=2),
                                hovertemplate="%{x|%d %b %Y}<br>" + s + ": <b>%{y:,}</b><extra></extra>")
        ui.style(fig, 340).update_yaxes(title_text=f"records per {unit}", rangemode="tozero")
        ui.show(fig)

skipped = ctx.files[ctx.files.status.str.startswith("skipped")]
if len(skipped):
    ui.note(f"{len(skipped)} message files were found and left unread. This tool never opens private messages.")
for n in ctx.notes:
    st.warning(n)
