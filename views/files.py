"""Files & privacy: every file found, how it was read, the lexicon, and what this tool does with your data."""
import streamlit as st

from mde import rules, state, taxonomy, ui

ctx = state.get()
ui.header("Files & privacy",
          "Every file in your export, what this tool made of it, and how your data is handled.")

st.subheader("How your data is handled")
st.markdown(
    "- **Everything runs on this computer.** The export is read from disk; nothing is uploaded, and the app "
    "sends no usage statistics.\n"
    "- **Private messages are never opened.** Files under `messages/`, `inbox/` and message requests are listed "
    "below as skipped and never read.\n"
    "- **Meaning search is optional.** When you switch it on, a small open model is downloaded once from Hugging Face. "
    "It only compares short labels (interest, advertiser and account names) and runs locally.\n"
    "- **Nothing is saved** except files you download yourself. Close the app and the analysis is gone; your export "
    "stays where you put it.")

if not state.need_data(ctx):
    st.stop()
f = ctx.files
st.subheader("Files in the export")
c = st.columns(4)
c[0].metric("Files", f"{len(f):,}")
c[1].metric("Read", f"{int(f.status.eq('parsed').sum()):,}")
c[2].metric("Skipped (messages)", f"{int(f.status.str.startswith('skipped').sum()):,}")
c[3].metric("Not data (media, HTML)", f"{int(f.status.eq('not JSON').sum()):,}")
status = st.multiselect("Status", sorted(f.status.unique()), default=[s for s in f.status.unique() if s != "not JSON"])
ui.table(f[f.status.isin(status)].sort_values(["stage", "file"]), height=420)
other = f[f.stage.eq(rules.OTHER) & f.status.eq("parsed") & ~f.kind.str.startswith(rules.NOT_USED_PREFIX)]
if len(other):
    ui.note(f"{len(other)} files were read but not recognised. They appear in the 'Other' group. "
            "Rules live in `mde/rules.py` if you want to classify them.")

st.subheader("Sensitive-topic lexicon")
st.caption("The keyword lists used to flag sensitive topics. 'Explicit' terms name the topic; 'proxy' terms are "
           "related interests. Edit `mde/lexicon.json` to change them; the app reloads it automatically.")
lex = taxonomy.lexicon_terms()
g = lex.groupby(["topic", "tier"]).term.agg(lambda s: ", ".join(s)).unstack(fill_value="").reset_index()
ui.table(g, height=420)
