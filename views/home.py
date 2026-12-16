"""Landing page: load an export (drop a .zip, point to a folder, or use demo data), with instructions and previews."""
import zipfile
from pathlib import Path

import streamlit as st

from mde import state, synth, ui

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "screens"
ACCOUNTS_CENTRE = "https://accountscentre.facebook.com/info_and_permissions/dyi/"

st.markdown(ui.CSS + f"""
<style>
  .hero {{text-align: center; padding: 2.2rem 0 0.6rem 0;}}
  .hero h1 {{font-size: 2.6rem !important; letter-spacing: -0.02em; line-height: 1.15; margin: 0 0 0.7rem 0 !important;}}
  .hero p {{color: {ui.INK_2}; font-size: 1.12rem; max-width: 44rem; margin: 0 auto; line-height: 1.55;}}
  .badge {{display: inline-block; margin: 1.1rem 0 0.4rem 0; padding: 0.3rem 0.9rem; border-radius: 999px;
          background: rgba(43,181,138,0.12); border: 1px solid rgba(43,181,138,0.45); color: #7fd8b8; font-size: 0.86rem;}}
  [data-testid="stFileUploaderDropzone"] {{min-height: 200px; border: 2px dashed rgba(57,135,229,0.6) !important;
          background: rgba(57,135,229,0.07) !important; border-radius: 18px !important; display: flex;
          flex-direction: column-reverse; align-items: center; justify-content: center; gap: 0.9rem; padding: 1.5rem;}}
  [data-testid="stFileUploaderDropzone"]:hover {{background: rgba(57,135,229,0.13) !important;}}
  [data-testid="stFileUploaderDropzoneInstructions"] {{text-align: center; font-size: 1.05rem;}}
  [data-testid="stFileUploaderDropzoneInstructions"]::before {{content: "Drag your export .zip here, or click Upload";
          display: block; font-size: 1.3rem; font-weight: 600; color: {ui.INK}; margin-bottom: 0.35rem;}}
  [data-testid="stFileUploaderDropzone"] button {{background: {ui.ACCENT} !important; color: white !important;
          border: none !important; padding: 0.55rem 1.6rem !important; font-size: 1.0rem !important;}}
  [data-testid="stFileUploader"] label p {{font-size: 1.05rem; color: {ui.INK}; text-align: center; width: 100%;}}
  .step {{background: {ui.SURFACE}; border: 1px solid {ui.BORDER}; border-radius: 14px; padding: 1.1rem 1.2rem;
         height: 100%; min-height: 170px;}}
  .step .n {{display: inline-flex; width: 1.8rem; height: 1.8rem; border-radius: 999px; align-items: center;
            justify-content: center; background: rgba(57,135,229,0.18); color: #8fbcf2; font-weight: 600;
            margin-bottom: 0.6rem;}}
  .step b {{color: {ui.INK}; font-size: 1.0rem;}}
  .step p {{color: {ui.INK_2}; font-size: 0.9rem; margin: 0.35rem 0 0 0; line-height: 1.5;}}
  .section {{text-align: center; margin: 3rem 0 1.2rem 0;}}
  .section h2 {{font-size: 1.6rem !important; margin-bottom: 0.3rem !important;}}
  .section p {{color: {ui.INK_2};}}
  div[data-testid="stImage"] img {{border-radius: 12px; border: 1px solid {ui.BORDER};}}
</style>
<div class="hero">
  <h1>See what Meta knows about you</h1>
  <p>Load your Instagram or Facebook data export to see what you did, what Meta lists as your interests,
  which ads you were shown and by whom, and where any topic shows up across all of it.</p>
  <span class="badge">🔒 Runs on your computer. Your data never leaves it.</span>
</div>
""", unsafe_allow_html=True)


def _enter(labels: list[str]) -> None:
    st.session_state["select"] = labels
    st.session_state["entered"] = True
    st.session_state["go"] = True
    st.rerun()


# ---------------------------------------------------------------- load data
_, mid, _ = st.columns([1, 3.2, 1])
with mid:
    files = st.file_uploader("Your Instagram or Facebook export: several parts, or both apps at once, is fine",
                             type="zip", accept_multiple_files=True)
    if files:
        saved, problems = [], []
        state.EXPORTS_DIR.mkdir(exist_ok=True)
        with st.spinner("Saving to the exports folder…"):
            for f in files:
                dest = state.EXPORTS_DIR / Path(f.name).name
                if not (dest.exists() and dest.stat().st_size == f.size):
                    dest.write_bytes(f.getbuffer())
                try:
                    with zipfile.ZipFile(dest) as z:
                        names = z.namelist()
                except zipfile.BadZipFile:
                    problems.append(f"{f.name} is not a readable .zip.")
                    dest.unlink(missing_ok=True)
                    continue
                n_json = sum(n.endswith(".json") for n in names)
                if n_json == 0 and any(n.endswith(".html") for n in names):
                    problems.append(f"{f.name} is in HTML format. Request the export again with **Format: JSON** "
                                    "(only a few HTML files can be read).")
                elif n_json == 0:
                    problems.append(f"{f.name} contains no data files.")
                saved.append(dest.stem)
        for p in problems:
            st.warning(p)
        if saved:
            st.success(f"Ready: {', '.join(saved)}. A copy is kept in the `exports/` folder so you do not have to "
                       "load it again next time.")
            if st.button("Open the dashboard →", type="primary", width="stretch"):
                _enter(saved)

    found = state.exports()
    real = [l for l in found if not l.startswith("demo_")]
    cols = st.columns(3 if real else 2)
    with cols[0]:
        with st.popover("Use a folder on this computer", width="stretch"):
            p = st.text_input("Path to the unzipped folder or the .zip", placeholder="~/Downloads/instagram-you-2026")
            if st.button("Open", type="primary") and p:
                path = Path(p).expanduser()
                if path.exists():
                    st.session_state.setdefault("extra_paths", []).append(str(path))
                    _enter([path.stem])
                else:
                    st.error("That path does not exist.")
    if real:
        with cols[1]:
            if st.button(f"Open {len(real)} export{'s' * (len(real) != 1)} already loaded", width="stretch"):
                _enter(real)
    with cols[-1]:
        if st.button("Try it with demo data", width="stretch"):
            _enter([p.stem for p in synth.write_demo(state.EXPORTS_DIR)])
    st.caption("Dropping a file here copies it from your Downloads into this app's `exports/` folder. The app runs at "
               "localhost: it is a page served by your own computer, not a website.")

# ---------------------------------------------------------------- how to get the export
st.markdown("<div class='section'><h2>Get your data from Meta</h2>"
            "<p>It takes two minutes to request. Meta then prepares the file, usually within a few hours.</p></div>",
            unsafe_allow_html=True)
steps = [
    ("Open the Accounts Centre",
     f"Go to <a href='{ACCOUNTS_CENTRE}' target='_blank'>Accounts Centre → Your information and permissions → "
     "Download your information</a>. In the Instagram app: Settings → Accounts Centre → same path."),
    ("Choose what to export",
     "Pick <b>Download or transfer information</b>, your Instagram and/or Facebook account, and "
     "<b>All available information</b>."),
    ("Set the format to JSON",
     "Choose <b>Download to device</b>, date range <b>All time</b>, and <b>Format: JSON</b>. "
     "Media quality can be low: photos are not used."),
    ("Download and drop it above",
     "Meta emails you when it is ready. Download the .zip (large accounts get several parts) and drop all of "
     "them in the box above. No need to unzip."),
]
cols = st.columns(4, gap="medium")
for i, (col, (title, body)) in enumerate(zip(cols, steps)):
    col.markdown(f"<div class='step'><span class='n'>{i + 1}</span><br><b>{title}</b><p>{body}</p></div>",
                 unsafe_allow_html=True)
ui.note("Tip: Meta keeps your ad history and viewing history for a short time only, often about a week. "
        "Download every few weeks and load the exports together to see a longer period; repeated records are counted once.")

# ---------------------------------------------------------------- what you will see
st.markdown("<div class='section'><h2>What you will see</h2>"
            "<p>Six pages, from a summary of your export to a topic-by-topic trail. Screenshots use synthetic demo data.</p></div>",
            unsafe_allow_html=True)
previews = [
    ("overview", "Overview", "Every source in your export, what period it covers and how much it holds."),
    ("activity", "Your activity", "What you watched, liked, saved and searched, and at what hours."),
    ("ads", "Ads", "Who showed you ads, how often they repeat, and which advertisers hold your data."),
    ("meta_lists", "What Meta lists", "The interests and categories Meta associates with you."),
    ("topics", "Topic explorer", "Follow one topic from your activity to Meta's labels to the ads you saw."),
    ("files", "Files & privacy", "Every file in the export and how it was read. Messages are never opened."),
]
for row in range(0, len(previews), 2):
    cols = st.columns(2, gap="large")
    for col, (key, title, text) in zip(cols, previews[row:row + 2]):
        with col:
            img = ASSETS / f"{key}.png"
            if img.exists():
                st.image(str(img), width="stretch")
            st.markdown(f"**{title}**  \n<span style='color:{ui.INK_2}'>{text}</span>", unsafe_allow_html=True)
            st.write("")

st.markdown("<div class='section'><h2>Private by design</h2></div>", unsafe_allow_html=True)
p1, p2, p3 = st.columns(3, gap="medium")
p1.markdown(f"<div class='step'><b>Nothing goes online</b><p>The app reads files from your disk and shows them in "
            "your browser. Usage statistics are switched off.</p></div>", unsafe_allow_html=True)
p2.markdown(f"<div class='step'><b>Messages stay closed</b><p>Private messages and message requests are skipped "
            "without being read.</p></div>", unsafe_allow_html=True)
p3.markdown(f"<div class='step'><b>Optional AI, run locally</b><p>Meaning search uses a small open model that runs "
            "on your computer and compares only short labels such as interest names.</p></div>", unsafe_allow_html=True)
