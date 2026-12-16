"""Ads: which ads you were shown, by whom, how often, and which advertisers hold data about you."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from mde import analysis, rules, state, stats, ui

ctx = state.get()
ui.header("Ads",
          "The ads Meta recorded showing you, who paid for them and how often they came back, set against the "
          "list of advertisers who say they hold data about you.")
if not state.need_data(ctx):
    st.stop()

ads = stats.ad_records(ctx.records)
if ads.empty:
    st.info("These exports contain no ad history. In Instagram exports it is in "
            "`ads_information/ads_and_topics/ads_viewed.json`; request the export in JSON format.")
    st.stop()
dated = ads.dropna(subset=["t"])
ad_id = ads.url.where(ads.url.ne(""), ads.name + " · " + ads.caption.str[:80])
holders = analysis.advertiser_flags(ctx.records)
hold_keys = {analysis.key(h) for h in holders.get("advertiser", [])}
adv = ads.name.replace("", "(no name)")
in_list = adv.map(lambda a: analysis.key(a) in hold_keys)

c = st.columns(5)
c[0].metric("Ads shown", f"{len(ads):,}", help="Impressions: the same ad seen twice counts twice.")
c[1].metric("Distinct ads", f"{ad_id.nunique():,}", help="Grouped by post link when the export gives one.")
c[2].metric("Advertisers", f"{adv.nunique():,}")
c[3].metric("Ads per day", f"{len(dated) / max(dated.t.dt.date.nunique(), 1):.0f}" if len(dated) else "—")
c[4].metric("From advertisers holding your data", f"{in_list.mean():.0%}",
            help="Share of ads whose advertiser also appears in 'Advertisers using your activity or information'.")

# ---------------------------------------------------------------- per day
st.subheader("Ads per day")
if len(dated):
    d = dated.assign(holder=in_list.reindex(dated.index).values)
    g = d.groupby([d.t.dt.tz_localize(None).dt.floor("D"), "holder"]).size().unstack(fill_value=0)
    fig = go.Figure()
    for col, name, colr in [(True, "Advertiser holds your data", ui.AQUA), (False, "Other advertisers", ui.BLUE)]:
        if col in g:
            fig.add_bar(x=g.index, y=g[col], name=name, marker_color=colr, marker_line=dict(color=ui.PAGE, width=1),
                        hovertemplate="%{x|%a %d %b}<br>" + name + ": <b>%{y:,}</b><extra></extra>")
    ui.style(fig, 320).update_layout(barmode="stack", bargap=0.2)
    fig.update_yaxes(title_text="ads shown")
    ui.show(fig)
    span = (dated.t.max() - dated.t.min()).days + 1
    ui.shows(f"The ad history covers {span} day{'s' * (span != 1)}"
             f" ({ui.fmt_date(dated.t.min())} to {ui.fmt_date(dated.t.max())})."
             + (" Meta keeps only a short window, so this is a snapshot, not your full ad history." if span <= 31
                else " Green: ads from advertisers on the list of those holding your data."))

# ---------------------------------------------------------------- advertisers
left, right = st.columns([1, 1], gap="large")
counts = adv.value_counts()
with left:
    st.subheader("Who showed you the most ads")
    n = st.slider("Advertisers shown", 5, 40, 15, label_visibility="collapsed")
    top = counts.head(n)
    ui.show(ui.hbar(top.index, top.values, unit="ads",
                    colors=[ui.AQUA if analysis.key(a) in hold_keys else ui.BLUE for a in top.index]))
    st.caption("Green: the advertiser is also listed as holding data about you.")
with right:
    st.subheader("How often ads repeat")
    rep = ad_id.value_counts().value_counts().sort_index()
    rep.index = rep.index.map(lambda k: str(k) if k < 10 else "10+")
    rep = rep.groupby(level=0, sort=False).sum()
    fig = go.Figure(go.Bar(x=rep.index, y=rep.values, marker_color=ui.BLUE,
                           hovertemplate="seen %{x}×<br><b>%{y:,}</b> distinct ads<extra></extra>"))
    ui.style(fig, 300, legend=False)
    fig.update_xaxes(title_text="times the same ad was shown", type="category")
    fig.update_yaxes(title_text="distinct ads")
    ui.show(fig)
    once = (ad_id.value_counts() == 1).mean()
    ui.shows(f"{once:.0%} of distinct ads were shown once; the rest came back, which is how campaigns "
             "retarget you.")

if len(dated) and dated.t.dt.date.nunique() > 1:
    st.subheader("New advertisers each day")
    first = dated.assign(a=adv).groupby("a").t.min().dt.tz_localize(None).dt.floor("D").value_counts().sort_index()
    total = dated.t.dt.tz_localize(None).dt.floor("D").value_counts().sort_index()
    fig = go.Figure()
    fig.add_bar(x=first.index, y=first.values, name="advertisers seen for the first time", marker_color=ui.ORANGE,
                hovertemplate="%{x|%a %d %b}<br><b>%{y}</b> new advertisers<extra></extra>")
    ui.style(fig, 260, legend=False)
    ui.show(fig)
    ui.shows("The first day always looks high because every advertiser is new on day one of the window. "
             "Later spikes mean a wave of advertisers you had not seen in this period.")

# ---------------------------------------------------------------- holders
st.subheader("Advertisers who say they hold data about you")
if holders.empty:
    st.caption("This export has no 'advertisers using your activity or information' file.")
else:
    flag_cols = [c for c in holders.columns if c != "advertiser"]
    shown = set(counts.index.map(analysis.key))
    holders["showed you ads"] = holders.advertiser.map(lambda a: analysis.key(a) in shown)
    m = st.columns(len(flag_cols) + 1)
    m[0].metric("Advertisers on the list", f"{len(holders):,}")
    for i, c in enumerate(flag_cols):
        m[i + 1].metric(c, f"{int(holders[c].sum()):,}")
    ui.shows(f"{int(holders['showed you ads'].sum()):,} of these advertisers also showed you an ad in this window. "
             "'Uploaded a list' means the business sent Meta a customer list (emails, phone numbers) that matched you.")
    q = st.text_input("Search advertisers holding your data", placeholder="name contains…")
    h = holders[holders.advertiser.str.contains(q, case=False, regex=False)] if q else holders
    ui.table(h.sort_values(["showed you ads"] + flag_cols, ascending=False), height=360)

# ---------------------------------------------------------------- browse
st.subheader("Browse the ads")
f1, f2 = st.columns([1, 2])
who = f1.multiselect("Advertiser", counts.index.tolist())
text = f2.text_input("Caption contains", placeholder="word in the ad text…")
b = ads.assign(advertiser=adv, ad=ad_id)
if who:
    b = b[b.advertiser.isin(who)]
if text:
    b = b[b.caption.str.contains(text, case=False, regex=False) | b.advertiser.str.contains(text, case=False, regex=False)]
g = (b.groupby("ad").agg(advertiser=("advertiser", "first"), shown=("ad", "size"), first=("t", "min"),
                         last=("t", "max"), caption=("caption", "first"), link=("url", "first"))
     .sort_values("shown", ascending=False).reset_index(drop=True))
g["first"], g["last"] = g["first"].map(ui.fmt_dt), g["last"].map(ui.fmt_dt)
ui.table(g, height=420, column_config={"link": st.column_config.LinkColumn("link", display_text="open")})
st.caption(f"{len(g):,} distinct ads. Opening a link visits Instagram in your browser; nothing else here goes online.")
st.download_button("Download as CSV", g.to_csv(index=False).encode(), "ads.csv", "text/csv")
