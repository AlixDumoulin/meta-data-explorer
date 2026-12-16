# Meta Data Explorer

**See what Meta knows about you, on your own computer.**

Instagram and Facebook let you download a copy of everything they hold about you, but the export is
hundreds of JSON files that are hard to read. Meta Data Explorer turns it into a dashboard that shows:

- what you did (views, likes, saves, follows, searches) and when you are most active;
- what Meta lists as your interests and the audience categories advertisers can use to reach you;
- which ads you were shown, who paid for them, how often they came back, and which advertisers say they
  hold data about you;
- where any topic you care about shows up across all of it, from your own activity to the ads you saw.

Everything runs locally. Your export is never uploaded anywhere, and private messages are never opened.

![Start page: drop your export, or try the demo data](assets/screens/landing.png)

---

## 1. Get your Instagram data

1. Open the **Accounts Centre**: on the web at
   [accountscentre.facebook.com → Your information and permissions → Download your information](https://accountscentre.facebook.com/info_and_permissions/dyi/),
   or in the Instagram app via **Settings → Accounts Centre → Your information and permissions →
   Download your information**.
2. Choose **Download or transfer information**, select your **Instagram** account (and Facebook too if you
   want), then **All available information**.
3. Choose **Download to device** and set:
   - **Date range:** All time
   - **Format: JSON** (important: the HTML format can only be partly read)
   - **Media quality:** Low is fine, since photos and videos are not analysed.
4. Click **Create files**. Meta emails you when the export is ready (usually within a few hours; it can take
   a few days). Download the .zip file or files from the same page. Large accounts get several parts.

> **Tip:** Meta keeps ad history and viewing history for a short time only, often about a week. Download
> your data every few weeks and load the exports together to see a longer period; repeated records are
> counted once.

## 2. Download and run the code

You need **Python 3.10 or newer** ([python.org/downloads](https://www.python.org/downloads/)) and a
terminal (Terminal on macOS, PowerShell on Windows).

**Download the code.** Either click **Code → Download ZIP** at the top of this page and unzip it, or clone it:

```bash
git clone https://github.com/AlixDumoulin/meta-data-explorer.git
cd meta-data-explorer
```

**Install** (once). This creates a private Python environment for the app:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Run:**

```bash
streamlit run app.py
```

Your browser opens at `http://localhost:8501` on the start page. Then either:

- **drag your export .zip** into the box (several parts, or the Instagram and Facebook exports together, are fine);
- click **Use a folder on this computer** if you already unzipped it; or
- click **Try it with demo data** to look around with synthetic exports in which every name is invented.

The dashboard opens as soon as the data is loaded. Next time, run `source .venv/bin/activate` and
`streamlit run app.py` again from the same folder; your export is remembered (it is copied into `exports/`).
Stop the app with `Ctrl+C` in the terminal.

**Optional: meaning search.** To let the topic explorer find related names that do not contain your exact
words (for example "meditation" for a topic about stress), install the optional model and switch on
**Meaning search** under **Settings** in the sidebar:

```bash
pip install -r requirements-optional.txt
```

## 3. What you get

| Page | What it shows |
|---|---|
| **Overview** | Every source in the export, how many records each holds and the period it covers |
| **Your activity** | Views, likes, saves, follows and searches over time; an hour-by-weekday heatmap; the accounts you interact with most |
| **Ads** | Ads per day, distinct ads, top advertisers, how often ads repeat, new advertisers each day, and the advertisers who say they hold data about you |
| **What Meta lists** | Interests, ad topics and audience categories Meta associates with you, with sensitive topics highlighted |
| **Topic explorer** | Pick a topic (or type your own words) and follow it from your activity to Meta's labels to the ads you saw, with leads on why each ad might have reached you |
| **Files & privacy** | Every file in the export and how it was read; the keyword lists; how your data is handled |

The sidebar sets which exports to analyse, your **timezone** (exports store times in UTC) and the **period**.
**Add data** in the top bar takes you back to the start page.

| | |
|---|---|
| ![Overview](assets/screens/overview.png) | ![Your activity](assets/screens/activity.png) |
| ![Ads](assets/screens/ads.png) | ![What Meta lists](assets/screens/meta_lists.png) |
| ![Topic explorer](assets/screens/topics.png) | ![Files & privacy](assets/screens/files.png) |

*Screenshots use the synthetic demo data; every name in them is invented.*

## Privacy

- **Nothing goes online.** The app is a page served by your own computer (`localhost`). "Dropping" a file
  copies it into the `exports/` folder; it is not sent over the internet. Streamlit's usage statistics are
  switched off in `.streamlit/config.toml`, and the server only accepts connections from this computer.
- **Private messages are never opened.** Files under `messages/`, `inbox/` and message requests are listed
  as skipped and never read.
- **Optional AI runs locally.** Meaning search downloads one open model
  ([BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5), about 130 MB) from Hugging Face
  once. It compares only short labels (interest, advertiser and account names) and runs on your computer.
- **Your data cannot be committed by accident.** Everything in `exports/` is ignored by git.
- Opening an ad's link visits Instagram in your browser, as any link would.

## How it works

- `mde/loader.py` walks every JSON file in the export (folder or .zip) and turns it into records with a
  name, text, time and source file. It also reads Facebook's `ads_interests.html`. It has no file-by-file
  schema, so it copes with Meta renaming files between exports.
- `mde/rules.py` sorts each file by where the data comes from: what *you provided*, *your activity on Meta*,
  *activity off Meta* sent by other businesses, *advertisers holding your data*, *device and login* data,
  *categories Meta shows you*, and *ads delivered*.
- `mde/lexicon.json` holds keyword lists for sensitive topics (mental, physical and reproductive health,
  body and weight, finances, gambling and substances, politics, religion, sexuality and gender identity,
  family, origin and migration). *Explicit* terms name the topic; *proxy* terms are related interests. Edit
  the file to change them; the app reloads it automatically.
- **"What could explain these ads?"** For each advertiser on a topic, the topic explorer looks for a lead in
  the export: the advertiser is on Meta's list of advertisers using your information; a business with a
  similar name sent your activity to Meta; or you engaged with the topic before the first ad. These are
  leads, not proof: Meta does not disclose why it showed a given ad.
- **Burst test.** It asks whether a topic's advertisers first appeared later in the period than other
  advertisers, comparing their average first appearance with 20,000 random groups of the same size. "First"
  means first within the export, so a short ad history can make long-running advertisers look new.

## Limits

- Meta's exports change often. A file that is not recognised appears under **Other** on the Files page; add a
  rule in `mde/rules.py` to classify it.
- Keyword matching misses some things and sometimes matches the wrong sense of a word. Meaning search helps
  with the first problem; reading the matching records (each page has a table) helps with the second.
- The export contains only what Meta chooses to include. It does not show the model scores or the full set
  of signals Meta uses to choose ads.

## Troubleshooting

- **`streamlit: command not found`:** activate the environment first (`source .venv/bin/activate`).
- **"This export is in HTML format":** request the export again with **Format: JSON**.
- **The upload is very slow or fails:** unzip the export and use **Use a folder on this computer** instead.
- **Port 8501 is busy:** `streamlit run app.py --server.port 8502`.

## Updating the screenshots

With only demo exports in `exports/` and the app running: `pip install playwright`, then
`python tools/screenshots.py`. It uses your installed Chrome and refuses to run if a real export is present.

## Origin

Built from the analysis code of a Harvard Kennedy School project (IGA 538, Technology, Privacy and the
Internet) that studied how sensitive-topic ads reach users after Meta removed health-based targeting in 2022.
This tool keeps the general parts of that pipeline so that anyone can explore their own export.
