"""Take the landing-page screenshots from the demo data.

    python -m mde.synth   # or click "Try it with demo data" once
    streamlit run app.py  # in another terminal
    pip install playwright && python tools/screenshots.py

Uses the Chrome already installed (channel="chrome"). Only run it with demo exports in exports/:
the screenshots are committed to the repository.
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "assets" / "screens"
PAGES = {"overview": "", "activity": "activity", "ads": "ads", "meta_lists": "meta_lists",
         "topics": "topics", "files": "files"}

exports = Path(__file__).resolve().parents[1] / "exports"
real = [p.name for p in exports.iterdir() if not p.name.startswith(("demo_", ".", "README"))]
if real:
    raise SystemExit(f"Real exports found in exports/ ({len(real)}). Move them out first: screenshots are public.")

OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    for name, path in PAGES.items():
        page.goto(f"http://localhost:8501/{path}?enter=1")
        page.wait_for_selector("h1", timeout=60_000)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(2500)                     # let Plotly finish drawing
        # main area only: the sidebar is the same on every page
        side = page.eval_on_selector("section[data-testid='stSidebar']", "e => e.getBoundingClientRect().width")
        page.screenshot(path=OUT / f"{name}.png", clip={"x": side, "y": 0, "width": 1440 - side, "height": 900})
        print("saved", name)
    page.goto("http://localhost:8501/")
    page.wait_for_selector("h1", timeout=60_000)
    page.wait_for_timeout(1500)
    page.screenshot(path=OUT / "landing.png")
    browser.close()
