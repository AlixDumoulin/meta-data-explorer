"""Your activity: what you did on Instagram / Facebook, when, and with which accounts."""
import plotly.graph_objects as go
import streamlit as st

from mde import rules, state, ui

ctx = state.get()
ui.header("Your activity",
          "What the export records about your own use: what you watched, liked, saved, followed and searched, "
          "and at what times of day. This is the behaviour Meta can learn from.")
if not state.need_data(ctx):
    st.stop()

act = ctx.stage(rules.ON_PLATFORM, rules.PROVIDED)
act = act[~act.kind.isin(["contacts", "profile", "submitted to advertisers"])]
# "content viewed" mixes posts, videos, stories and Threads: split it by the file it came from
src = act.source_file.str.rsplit("/", n=1).str[-1].str.replace(r"(_\d+)?\.json$", "", regex=True).str.replace("_", " ")
act = act.assign(what=act.kind.where(act.kind.ne("content viewed"), src))
dated = act.dropna(subset=["t"])
if dated.empty:
    st.info("No dated activity in the selected exports.")
    st.stop()

kinds = act.what.value_counts()
c = st.columns(4)
c[0].metric("Activity records", f"{len(act):,}")
c[1].metric("Days with activity", f"{dated.t.dt.date.nunique():,}")
c[2].metric("Accounts you interacted with", f"{act.loc[act.kind.ne('search'), 'name'].replace('', None).nunique():,}",
            help="Distinct account or page names attached to views, likes, saves and follows.")
c[3].metric("Searches", f"{int((act.kind == 'search').sum()):,}")

# ---------------------------------------------------------------- what over time
st.subheader("What you did, over time")
top = kinds.index[:7].tolist()
span = (dated.t.max() - dated.t.min()).days
freq, unit = ("D", "day") if span <= 60 else ("W", "week")
fig = go.Figure()
for i, k in enumerate(top):
    x = dated[dated.what.eq(k)]
    g = x.groupby(x.t.dt.tz_localize(None).dt.to_period(freq).dt.start_time).size()
    fig.add_bar(x=g.index, y=g.values, name=f"{k} ({kinds[k]:,})", marker_color=ui.SERIES[i],
                marker_line=dict(color=ui.PAGE, width=1),
                hovertemplate="%{x|%d %b %Y}<br>" + k + ": <b>%{y:,}</b><extra></extra>")
ui.style(fig, 380).update_layout(barmode="stack", bargap=0.15)
fig.update_yaxes(title_text=f"records per {unit}")
ui.show(fig)
ui.shows("Each colour is one type of activity. Gaps usually mean Meta kept no history for that period, "
         "not that you were inactive: many viewing files cover only the last few days before the download.")

# ---------------------------------------------------------------- when in the day
left, right = st.columns([1.35, 1], gap="large")
with left:
    st.subheader("When you are active")
    pick = st.selectbox("Activity", ["All"] + top, label_visibility="collapsed")
    d = dated if pick == "All" else dated[dated.what.eq(pick)]
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    grid = (d.groupby([d.t.dt.dayofweek, d.t.dt.hour]).size().unstack(fill_value=0)
            .reindex(index=range(7), columns=range(24), fill_value=0))
    fig = go.Figure(go.Heatmap(
        z=grid.values, x=[f"{h:02d}h" for h in range(24)], y=days, xgap=2, ygap=2,
        colorscale=[[0, ui.SURFACE], [0.0001, "#14304f"], [1, ui.BLUE]], showscale=False,
        hovertemplate="%{y} %{x}<br><b>%{z:,}</b> records<extra></extra>"))
    ui.style(fig, 300, legend=False).update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showgrid=False, dtick=3)
    ui.show(fig)
    peak = grid.sum(0).idxmax()
    ui.shows(f"Darker cells hold more records. Your busiest hour is around {peak:02d}:00 ({ctx.tz}).")
with right:
    st.subheader("Types of activity")
    ui.show(ui.hbar(kinds.index[:12], kinds.values[:12], unit="records"))

# ---------------------------------------------------------------- accounts
st.subheader("Accounts you interact with most")
kinds_with_names = [k for k in ["like", "save", "story interaction", "follow"] + top
                    if act.loc[act.what.eq(k), "name"].ne("").any()]
kinds_with_names = list(dict.fromkeys(kinds_with_names))
sel = st.multiselect("Count these activities", kinds_with_names, default=kinds_with_names[:4])
named = act[act.what.isin(sel) & act.name.ne("") & act.kind.ne("search")]
if named.empty:
    st.caption("No account names attached to these activities.")
else:
    g = named.groupby("name").agg(records=("name", "size"), first=("t", "min"), last=("t", "max"),
                                  types=("what", lambda s: ", ".join(s.value_counts().index[:3])))
    g = g.sort_values("records", ascending=False)
    a, b = st.columns([1, 1.2], gap="large")
    with a:
        ui.show(ui.hbar(g.index[:15], g.records[:15], unit="records"))
    with b:
        t = g.reset_index().rename(columns={"name": "account"})
        t["first"], t["last"] = t["first"].map(ui.fmt_date), t["last"].map(ui.fmt_date)
        ui.table(t, height=440)

# ---------------------------------------------------------------- searches
s = act[act.kind.eq("search")].sort_values("t", ascending=False)
if len(s):
    with st.expander(f"Your searches ({len(s):,})"):
        ui.note("Shown only on this screen. Searches are among the most revealing records in an export.")
        ui.table(s.assign(when=s.t.map(ui.fmt_dt))[["when", "name", "text"]]
                 .rename(columns={"name": "search", "text": "details"}), height=360)
