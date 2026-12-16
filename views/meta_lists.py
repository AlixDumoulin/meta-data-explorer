"""What Meta lists: interests, topics and categories associated with you."""
import streamlit as st

from mde import rules, state, ui

ctx = state.get()
ui.header("What Meta lists about you",
          "The interests, topics and audience categories Meta associates with you. These are Meta's conclusions, "
          "not things you entered. Highlighted ones touch a sensitive topic from the lexicon.")
if not state.need_data(ctx):
    st.stop()

inf = ctx.stage(rules.INFERRED)
inf = inf[inf.name.ne("")]
if inf.empty:
    st.info("No interest or category files in the selected exports.")
    st.stop()

t = ctx.tags[ctx.tags.stage.eq(rules.INFERRED)]
tier = t.groupby("name").tier.agg(lambda s: "explicit" if "explicit" in set(s) else "proxy").to_dict()
topic = t.groupby("name").topic.agg(lambda s: ", ".join(sorted(set(s)))).to_dict()

KIND_HELP = {
    "reach category": "Audience categories advertisers can use to reach you (Instagram: 'Other categories used to reach you').",
    "ad preference": "Ad topics listed under your ad preferences.",
    "AI-inferred interest": "Interests Meta's systems inferred from your activity.",
    "ad interest": "Facebook's list of ad interests (from ads_interests.html).",
    "topic": "Content topics Instagram links to you for recommendations.",
}
kinds = inf.kind.value_counts()
c = st.columns(min(len(kinds), 4) + 1)
c[0].metric("Distinct labels", f"{inf.name.nunique():,}")
for i, (k, n) in enumerate(kinds.head(4).items()):
    c[i + 1].metric(k, f"{inf.loc[inf.kind.eq(k), 'name'].nunique():,}")

only = st.toggle("Only show labels that touch a sensitive topic", value=False)
for k in kinds.index:
    names = sorted(inf.loc[inf.kind.eq(k), "name"].unique(), key=str.lower)
    if only:
        names = [n for n in names if n in tier]
    if not names:
        continue
    st.subheader(f"{k.capitalize()} ({len(names):,})")
    if k in KIND_HELP:
        st.caption(KIND_HELP[k])
    ui.chips([(n, tier.get(n, "")) for n in names])

st.markdown("<span class='mde-chip explicit'>names a sensitive topic</span>"
            "<span class='mde-chip proxy'>related to a sensitive topic</span>", unsafe_allow_html=True)

st.subheader("Sensitive topics among these labels")
if t.empty:
    st.caption("None of the labels match the lexicon.")
else:
    g = t.groupby("topic").agg(labels=("name", "nunique"),
                               names_topic=("tier", lambda s: int((s == "explicit").sum())),
                               examples=("name", lambda s: ", ".join(sorted(set(s))[:6])))
    ui.table(g.sort_values("labels", ascending=False).reset_index()
             .rename(columns={"names_topic": "naming the topic directly"}))
    ui.note("Matching uses the keyword lexicon (Files & privacy page). A match is a prompt to look, not proof "
            "that Meta classified you as belonging to that group.")

table = (inf.groupby(["kind", "name"]).size().rename("records").reset_index()
         .assign(sensitive_topic=lambda d: d.name.map(topic).fillna("")))
with st.expander("All labels as a table"):
    ui.table(table, height=420)
st.download_button("Download as CSV", table.to_csv(index=False).encode(), "meta_labels.csv", "text/csv")
