"""Meta Data Explorer: understand your own Instagram / Facebook data export, on your own computer.

    streamlit run app.py
"""
import streamlit as st

from mde import state

st.set_page_config(page_title="Meta Data Explorer", page_icon=":material/travel_explore:", layout="wide")

# The landing page comes first; the dashboard opens once an export is chosen there.
# (?enter=1 skips it, e.g. to take screenshots of the demo data.)
if st.query_params.get("enter") == "1":
    st.session_state["entered"] = True
home = st.Page("views/home.py", title="Add data", icon=":material/upload:", url_path="home")
if not st.session_state.get("entered"):
    st.navigation([home], position="hidden").run()
    st.stop()

overview = st.Page("views/overview.py", title="Overview", icon=":material/dashboard:", default=True)
pages = [
    overview,
    st.Page("views/activity.py", title="Your activity", icon=":material/touch_app:"),
    st.Page("views/ads.py", title="Ads", icon=":material/campaign:"),
    st.Page("views/meta_lists.py", title="What Meta lists", icon=":material/label:"),
    st.Page("views/topics.py", title="Topic explorer", icon=":material/travel_explore:"),
    st.Page("views/files.py", title="Files & privacy", icon=":material/shield:"),
    home,
]
nav = st.navigation(pages, position="top")
if st.session_state.pop("go", False) and nav.url_path == "home":
    st.switch_page(overview)
if nav.url_path != "home":
    state.sidebar()
nav.run()
