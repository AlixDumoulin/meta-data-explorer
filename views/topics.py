"""Topic explorer: follow one topic through everything in the export, from your activity to the ads you saw."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from mde import analysis, rules, state, stats, taxonomy, ui

ctx = state.get()
ui.header("Topic explorer",
          "Pick a topic, or type your own words, and see where it appears in your data: in what you did, in what "
          "Meta lists about you, and in the ads you were shown.")
if not state.need_data(ctx):
    st.stop()
R = ctx.records

# ---------------------------------------------------------------- choose a topic
mode = st.segmented_control("Topic", ["From the lexicon", "My own words"], default="From the lexicon",
                            label_visibility="collapsed") or "From the lexicon"
if mode == "From the lexicon":
    found = ctx.tags.topic.value_counts()
    cats = sorted(taxonomy.categories(), key=lambda c: -found.get(c, 0))
    topic = st.selectbox("Topic", cats, format_func=lambda c: f"{c} ({found.get(c, 0):,} matches)")
    lex = taxonomy.lexicon_terms()
    query_terms = lex.loc[lex.topic.eq(topic) & lex.tier.eq("explicit"), "term"].str.rstrip("*").tolist()[:12]
    tiers = st.multiselect("Match", ["explicit", "proxy"], default=["explicit", "proxy"],
                           format_func=ui.TIER_LABEL.get)
    T = ctx.tags[ctx.tags.topic.eq(topic) & ctx.tags.tier.isin(tiers)]
    hit_keys = set(zip(T.stage, T.kind, T.name, T.text, T.timestamp))
    hit = pd.Series([k in hit_keys for k in zip(R.stage, R.kind, R.name, R.text, R.timestamp)], index=R.index)
    tier_of = T.groupby("name").tier.agg(lambda s: "explicit" if "explicit" in set(s) else "proxy")
else:
    raw = st.text_input("Words, separated by commas (a trailing * matches any ending)",
                        placeholder="chess, pottery, board game*")
    query_terms = [w.strip() for w in raw.split(",") if w.strip()]
    topic = ", ".join(query_terms) or "your words"
    hit = stats.match(R, stats.term_regex(query_terms))
    tier_of = pd.Series("explicit", index=R.loc[hit, "name"].unique())

# optional: names close in meaning
if ctx.semantic and query_terms:
    from mde import semantic
    pool = R[R.stage.isin([rules.INFERRED, rules.AD_DELIVERY]) | R.kind.isin(["follow", "like", "save"])]
    cands = sorted(set(pool.name[pool.name.str.len().between(3, 80)]) - set(R.loc[hit, "name"]))
    with st.expander("Close in meaning (optional model)", expanded=True):
        near = semantic.nearest(query_terms, cands, k=30)
        if near:
            st.caption("Names that do not contain your words but are close in meaning. Tick the ones that belong; "
                       "similarity runs from 0 to 1.")
            opts = [n for n, _ in near]
            score = dict(near)
            add = st.multiselect("Add to the topic", opts, default=[n for n, s in near if s >= 0.72],
                                 format_func=lambda n: f"{n}  ({score[n]:.2f})")
            if add:
                hit |= R.name.isin(add)
                tier_of = pd.concat([tier_of, pd.Series("proxy", index=add)]).groupby(level=0).first()
elif query_terms and not ctx.semantic:
    st.caption("Tip: switch on **Meaning search** in the sidebar settings to also find related names that do not "
               "contain these exact words.")

H = R[hit]
if H.empty:
    st.info("Nothing in the selected exports matches this topic.")
    st.stop()
ads = stats.ad_records(R)
ad_hit = hit.reindex(ads.index).fillna(False)

c = st.columns(4)
c[0].metric("Matching records", f"{len(H):,}")
c[1].metric("In your activity", f"{int(H.stage.isin([rules.ON_PLATFORM, rules.PROVIDED, rules.OFF_PLATFORM]).sum()):,}")
c[2].metric("In what Meta lists", f"{H.loc[H.stage.eq(rules.INFERRED), 'name'].nunique():,}")
c[3].metric("Ads on the topic", f"{int(ad_hit.sum()):,}",
            help=f"{ad_hit.mean():.1%} of all ads shown" if len(ads) else None)

# ---------------------------------------------------------------- where
left, right = st.columns([1, 1.3], gap="large")
with left:
    st.subheader("Where it appears")
    w = H.groupby(["stage", "kind"]).size().sort_values(ascending=False).head(12)
    ui.show(ui.hbar([k for _, k in w.index], w.values, unit="records",
                    colors=[ui.STAGE_COLOR[s] for s, _ in w.index]))
    st.caption("Colour = where the data comes from (as on the Overview page).")
with right:
    st.subheader("Over time")
    d = H.dropna(subset=["t"])
    if d.empty:
        st.caption("No dated matches.")
    else:
        span = (d.t.max() - d.t.min()).days
        freq = "D" if span <= 60 else "W"
        fig = go.Figure()
        for s in [rules.ON_PLATFORM, rules.PROVIDED, rules.OFF_PLATFORM, rules.AD_DELIVERY]:
            x = d[d.stage.eq(s)]
            if len(x):
                g = x.groupby(x.t.dt.tz_localize(None).dt.to_period(freq).dt.start_time).size()
                fig.add_bar(x=g.index, y=g.values, name=s, marker_color=ui.STAGE_COLOR[s],
                            marker_line=dict(color=ui.PAGE, width=1),
                            hovertemplate="%{x|%d %b %Y}<br>" + s + ": <b>%{y:,}</b><extra></extra>")
        ui.style(fig, 340).update_layout(barmode="stack", bargap=0.15)
        ui.show(fig)

listed = sorted(H.loc[H.stage.eq(rules.INFERRED), "name"].unique())
if listed:
    st.subheader("Labels Meta lists on this topic")
    ui.chips([(n, tier_of.get(n, "explicit")) for n in listed])

# ---------------------------------------------------------------- ads
st.subheader("Ads on this topic")
if not ad_hit.any():
    st.caption("No ads match this topic.")
else:
    share = stats.daily_share(ads, ad_hit)
    if len(share) > 1:
        fig = go.Figure()
        fig.add_bar(x=share.index.tz_localize(None), y=share.share, marker_color=ui.ORANGE,
                    customdata=share[["topic", "all"]].values,
                    hovertemplate="%{x|%a %d %b}<br><b>%{y:.1%}</b> of ads (%{customdata[0]} of %{customdata[1]})"
                                  "<extra></extra>")
        overall = ad_hit.mean()
        fig.add_hline(y=overall, line=dict(color=ui.INK_2, width=1, dash="dot"),
                      annotation_text=f"average {overall:.1%}", annotation_font_color=ui.INK_2)
        ui.style(fig, 280, legend=False).update_yaxes(tickformat=".0%", title_text="share of the day's ads")
        ui.show(fig)
        ui.shows("Each bar is the share of that day's ads that match the topic. Tall isolated bars suggest bursts; "
                 "similar bars every day suggest a steady share.")

    ta = ads[ad_hit].assign(advertiser=lambda d: d.name.replace("", "(no name)"))
    adv = (ta.groupby("advertiser").agg(ads=("advertiser", "size"), first=("t", "min"), last=("t", "max"),
                                        example=("caption", lambda s: next((x for x in s if x), "")[:140]))
           .sort_values("ads", ascending=False).reset_index())
    adv["first"], adv["last"] = adv["first"].map(ui.fmt_dt), adv["last"].map(ui.fmt_dt)
    ui.table(adv, height=min(420, 38 + 35 * len(adv)))

    # why might these ads have reached you?
    st.subheader("What in your data could explain these ads?")
    tg = R[hit].drop(columns=["flags", "t"], errors="ignore").assign(topic=topic, tier="explicit", term="")
    tr = analysis.trace(R, tg, topic)
    if len(tr):
        v = tr.verdict.value_counts().reindex(analysis.VERDICTS).dropna().astype(int)
        cols = st.columns(len(v))
        for i, (k, n) in enumerate(v.items()):
            cols[i].metric(k, f"{n:,} advertiser{'s' * (n != 1)}")
        tr["first_ad"] = tr.first_ad.dt.tz_convert(ctx.tz).map(ui.fmt_dt)
        ui.table(tr.drop(columns=["tier"]), height=min(400, 38 + 35 * len(tr)))
        ui.note("'Advertiser holds your data': the advertiser is on Meta's list of advertisers using your activity or "
                "information. 'Business sent your activity': off-Meta events from a business with a similar name. "
                "'Topic signal only': nothing ties you to the advertiser, but you engaged with the topic before the "
                "first ad. These are leads from the export, not proof of how Meta chose the ad.")

    # burst test
    with st.expander("Did these advertisers arrive late in the period? (burst test)"):
        st.markdown(
            "For each advertiser, take the moment its first ad appears in the export. If this topic's ads come from "
            "a steady profile, its advertisers should first appear at about the same times as everyone else's. If "
            "they come in bursts after something happened, they should cluster together. The test compares the "
            "average first appearance of this topic's advertisers with 20,000 random groups of the same size.")
        res = stats.arrival_test(ads, set(ta.name))
        if res is None:
            st.caption("Not enough dated ads or advertisers for the test.")
        else:
            first = res["first"].dt.tz_localize(None).sort_values()
            fig = go.Figure()
            for flag, name, colr in [(False, "other advertisers", ui.NEUTRAL), (True, "this topic", ui.ORANGE)]:
                f = first[res["is_topic"].reindex(first.index).eq(flag)]
                fig.add_scatter(x=f.values, y=(pd.Series(range(1, len(f) + 1)) / len(f)).values, mode="lines",
                                line=dict(color=colr, width=2, shape="hv"), name=f"{name} ({len(f)})",
                                hovertemplate="%{x|%a %d %b %H:%M}<br>%{y:.0%} had appeared<extra></extra>")
            ui.style(fig, 300).update_yaxes(tickformat=".0%", title_text="share of advertisers seen so far")
            ui.show(fig)
            later = res["mean_topic"] > res["mean_other"]
            ui.shows(f"{res['n_topic']} advertisers on this topic, {res['n_other']} others. On average they first "
                     f"appeared at {res['mean_topic']:.0%} of the way through the period, against "
                     f"{res['mean_other']:.0%} for the others. A group this late or later arises by chance in "
                     f"{res['p_later']:.1%} of random draws" + (" (unusually late)." if res["p_later"] < 0.05 and later
                                                                 else "."))
            ui.note("'First appeared' means first within this export, not first ever. With a short ad history, "
                    "advertisers that had been showing you ads for months can still look new on day one. Combine "
                    "several downloads in the sidebar for a longer window.")

with st.expander(f"All {len(H):,} matching records"):
    show = H.sort_values("t", ascending=False).assign(when=H.t.map(ui.fmt_dt))
    ui.table(show[["when", "stage", "kind", "name", "text"]], height=420)
    st.download_button("Download as CSV", show[["when", "stage", "kind", "name", "text"]].to_csv(index=False).encode(),
                       "topic_records.csv", "text/csv")
