"""Read a Meta (Instagram / Facebook) data export from a folder or a .zip.

Everything stays on this machine: this module only reads local files.

The export format changes over time, so nothing here assumes a fixed schema.
We walk every JSON file, turn whatever we find into flat "records", and let
`rules.py` decide which stage of the data flow each file belongs to.
"""
from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

from . import rules

MAX_TEXT = 400          # characters of free text kept per record
MAX_FILE_MB = 80        # JSON files larger than this are listed but not parsed
TS_MIN = datetime(2004, 1, 1, tzinfo=timezone.utc).timestamp()


# --------------------------------------------------------------------------
# low-level helpers
# --------------------------------------------------------------------------
def _fix_text(s: str) -> str:
    """Meta exports store UTF-8 bytes as latin-1 escapes ("Ã©" for "é")."""
    try:
        return s.encode("latin1").decode("utf8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def _fix(obj: Any) -> Any:
    if isinstance(obj, str):
        return _fix_text(obj)
    if isinstance(obj, list):
        return [_fix(x) for x in obj]
    if isinstance(obj, dict):
        return {_fix_text(k) if isinstance(k, str) else k: _fix(v) for k, v in obj.items()}
    return obj


def _ts(value: Any) -> float | None:
    """Unix seconds (or milliseconds) -> seconds, or None if implausible."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    v = float(value)
    if v > 1e12:
        v /= 1000.0
    now = datetime.now(timezone.utc).timestamp() + 86400
    return v if TS_MIN <= v <= now else None


def _find_ts(obj: Any, depth: int = 0) -> float | None:
    if depth > 4:
        return None
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and ("timestamp" in k.lower() or k.lower() in ("time", "date")):
                t = _ts(v)
                if t:
                    return t
        for v in obj.values():
            if isinstance(v, (dict, list)):
                t = _find_ts(v, depth + 1)
                if t:
                    return t
    elif isinstance(obj, list):
        for v in obj[:5]:
            t = _find_ts(v, depth + 1)
            if t:
                return t
    return None


def _leaves(obj: Any, out: list[str], depth: int = 0) -> None:
    """Collect human-readable strings (skip URLs and long blobs)."""
    if depth > 5 or len(out) > 12:
        return
    if isinstance(obj, str):
        s = obj.strip()
        if s and not s.startswith("http") and len(s) < 600:
            out.append(s)
    elif isinstance(obj, list):
        for v in obj[:8]:
            _leaves(v, out, depth + 1)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("uri", "href", "url", "fbid", "id", "media", "ent_field_name"):
                continue
            _leaves(v, out, depth + 1)


NAME_KEYS = ("advertiser_name", "name", "title", "author", "username", "value", "text")
SMD_NAME_KEYS = ("author", "name", "search", "username", "title", "advertiser", "topic", "account")


def _label_values(lv: list) -> dict[str, str]:
    """[{label, value} | {label, vec:[{value}]} | {label, dict:[...]}] -> flat dict."""
    out: dict[str, str] = {}
    for entry in lv:
        if not isinstance(entry, dict):
            continue
        label = str(entry.get("label") or entry.get("title") or "").strip()
        if "value" in entry and isinstance(entry["value"], (str, int, float)):
            out[label or f"field_{len(out)}"] = str(entry["value"])
        elif isinstance(entry.get("vec"), list):
            vals = []
            for v in entry["vec"]:
                if isinstance(v, dict) and "value" in v:
                    vals.append(str(v["value"]))
                elif isinstance(v, str):
                    vals.append(v)
            if vals:
                out[label or f"field_{len(out)}"] = " | ".join(vals)
        elif isinstance(entry.get("dict"), list):
            for k, v in _label_values(entry["dict"]).items():
                out[f"{label}: {k}" if label else k] = v
    return out


def _rec(name: Any = "", text: Any = "", ts: float | None = None,
         event_type: str = "", flags: dict | None = None) -> dict:
    name = str(name or "").strip()
    text = str(text or "").strip()
    return {
        "name": name[:200],
        "text": text[:MAX_TEXT],
        "ts": ts,
        "event_type": str(event_type or ""),
        "flags": flags or {},
    }


# --------------------------------------------------------------------------
# turning one JSON item into records
# --------------------------------------------------------------------------
def _item_records(item: Any, parent: str = "") -> Iterator[dict]:
    if isinstance(item, str):
        yield _rec(name=item)
        return
    if not isinstance(item, dict):
        return

    # off-Meta activity: one business, many events
    if isinstance(item.get("events"), list):
        biz = item.get("name") or item.get("title") or parent
        events = item["events"]
        if not events:
            yield _rec(name=biz)
        for e in events:
            if isinstance(e, dict):
                yield _rec(name=biz, ts=_ts(e.get("timestamp")), event_type=e.get("type", ""))
        return

    # Instagram: title + string_list_data
    if isinstance(item.get("string_list_data"), list):
        title = item.get("title") or ""
        for s in item["string_list_data"]:
            if isinstance(s, dict):
                val = s.get("value") or ""
                yield _rec(name=title or val, text=val if title else "", ts=_ts(s.get("timestamp")))
        if not item["string_list_data"] and title:
            yield _rec(name=title)
        return

    # Instagram: string_map_data
    if isinstance(item.get("string_map_data"), dict):
        fields, ts = {}, None
        for k, v in item["string_map_data"].items():
            if isinstance(v, dict):
                if v.get("value"):
                    fields[k] = str(v["value"])
                ts = ts or _ts(v.get("timestamp"))
        name = item.get("title") or ""
        if not name:
            for want in SMD_NAME_KEYS:
                hit = next((v for k, v in fields.items() if want in k.lower()), None)
                if hit:
                    name = hit
                    break
        if not name and fields:
            name = next(iter(fields.values()))
        text = " · ".join(f"{k}: {v}" for k, v in fields.items() if v != name)
        yield _rec(name=name, text=text, ts=ts)
        return

    # newer exports: label_values on each item
    if isinstance(item.get("label_values"), list):
        fields = _label_values(item["label_values"])
        name = item.get("title") or fields.get("Owner: Name") or ""      # posts, reels and ads: the account
        if not name:
            for want in ("name", "title", "advertiser", "topic", "search", "text"):
                hit = next((v for k, v in fields.items() if want in k.lower()), None)
                if hit:
                    name = hit
                    break
        if not name and fields:
            name = next(iter(fields.values()))
        text = " · ".join(f"{k}: {v}" for k, v in fields.items() if v != name)
        yield _rec(name=name, text=text, ts=_ts(item.get("timestamp")) or _find_ts(item))
        return

    # advertisers using your activity or information
    if "advertiser_name" in item:
        flags = {k: v for k, v in item.items() if isinstance(v, bool)}
        yield _rec(name=item["advertiser_name"], flags=flags, ts=_find_ts(item))
        return

    # nested containers (e.g. Facebook "recently viewed": children -> entries)
    nested = [(k, v) for k, v in item.items()
              if isinstance(v, list) and v and all(isinstance(x, dict) for x in v[:3])
              and k in ("children", "entries")]
    if nested:
        label = item.get("name") or item.get("title") or parent
        for _, lst in nested:
            for child in lst:
                yield from _item_records(child, parent=str(label))
        return

    # generic fallback
    name = ""
    for k in NAME_KEYS:
        if isinstance(item.get(k), str) and item[k].strip():
            name = item[k]
            break
    leaves: list[str] = []
    _leaves(item, leaves)
    if not name and isinstance(item.get("data"), dict):
        name = str(item["data"].get("name") or item["data"].get("title") or "")
    if not name and leaves:
        name = leaves[0]
    detail = [s for s in leaves if s != name]
    flags = {k: v for k, v in item.items() if isinstance(v, bool)}
    if parent:
        flags["group"] = parent
    yield _rec(name=name, text=" · ".join(detail), ts=_find_ts(item),
               event_type=str(item.get("action") or item.get("type") or ""), flags=flags)


def _walk(obj: Any, key: str = "") -> Iterator[dict]:
    """Find lists of items anywhere in a JSON document."""
    if isinstance(obj, list):
        if obj and all(isinstance(x, str) for x in obj[:5]):
            for x in obj:
                yield _rec(name=x)
        else:
            for x in obj:
                yield from _item_records(x)
        return
    if not isinstance(obj, dict):
        return
    if isinstance(obj.get("label_values"), list) and not any(
            isinstance(v, list) and v and k != "label_values" for k, v in obj.items()):
        # a file that is just one block of label/value pairs (newer exports: categories, advertiser lists, ...).
        # Each value becomes one record; its label is kept as text and as a flag (e.g. the advertiser list type).
        for label, value in _label_values(obj["label_values"]).items():
            for part in value.split(" | "):
                yield _rec(name=part, text=label, ts=_ts(obj.get("timestamp")), flags={label: True} if label else {})
        return
    for k, v in obj.items():
        if isinstance(v, list):
            yield from _walk(v, k)
        elif isinstance(v, dict):
            yield from _walk(v, k)


def _html_interests(raw: bytes) -> list[str]:
    """Facebook 'Ads interests' page (HTML export): every text node after the '<from> to <until>' header."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__(); self.text, self.skip = [], False
        def handle_starttag(self, tag, attrs):
            self.skip = self.skip or tag in ("style", "script", "title")
        def handle_endtag(self, tag):
            if tag in ("style", "script", "title"):
                self.skip = False
        def handle_data(self, s):
            if s.strip() and not self.skip:
                self.text.append(s.strip())

    p = P()
    p.feed(raw.decode("utf-8", errors="replace"))
    k = next((i for i, s in enumerate(p.text) if s == "to"), None)
    return p.text[k + 2:] if k is not None else []


# --------------------------------------------------------------------------
# sources: folder or zip
# --------------------------------------------------------------------------
@dataclass
class Export:
    label: str
    path: str
    platform: str
    records: pd.DataFrame
    files: pd.DataFrame            # one row per file found, parsed or not
    notes: list[str] = field(default_factory=list)


def _iter_json(path: Path) -> Iterator[tuple[str, int, Any]]:
    """Yield (relative_path, size_bytes, opener) for every file in the export."""
    if path.is_file() and path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                yield info.filename, info.file_size, (lambda i=info: z.read(i))
    else:
        for p in sorted(path.rglob("*")):
            if p.is_file():
                yield str(p.relative_to(path)).replace("\\", "/"), p.stat().st_size, p.read_bytes


def load_export(path: str | Path, label: str | None = None) -> Export:
    path = Path(path).expanduser()
    if not path.exists():
        raise FileNotFoundError(path)
    label = label or path.stem

    rows: list[dict] = []
    files: list[dict] = []
    notes: list[str] = []
    n_html = 0

    for rel, size, read in _iter_json(path):
        low = rel.lower()
        ext = low.rsplit(".", 1)[-1] if "." in low else ""
        if ext == "html":
            n_html += 1
        if ext == "html" and "ads_interests" in low:
            n = 0
            for name in _html_interests(read()):
                r = _rec(name=name)
                r.update(source_file=rel, stage=rules.INFERRED, kind="ad interest")
                rows.append(r)
                n += 1
            files.append({"file": rel, "size_kb": round(size / 1024, 1), "status": "parsed" if n else "parsed, nothing found",
                          "stage": rules.INFERRED, "kind": "ad interest", "records": n})
            continue
        if ext != "json":
            files.append({"file": rel, "size_kb": round(size / 1024, 1), "status": "not JSON",
                          "stage": "", "kind": "", "records": 0})
            continue
        stage, kind = rules.classify(low)
        if stage == rules.SKIP:
            files.append({"file": rel, "size_kb": round(size / 1024, 1),
                          "status": "skipped (private messages)", "stage": "", "kind": kind,
                          "records": 0})
            continue
        if size > MAX_FILE_MB * 1024 * 1024:
            files.append({"file": rel, "size_kb": round(size / 1024, 1), "status": "too large",
                          "stage": stage, "kind": kind, "records": 0})
            continue
        try:
            doc = _fix(json.loads(read()))
        except Exception as exc:  # noqa: BLE001 - we want to keep going
            files.append({"file": rel, "size_kb": round(size / 1024, 1),
                          "status": f"unreadable ({type(exc).__name__})",
                          "stage": stage, "kind": kind, "records": 0})
            continue
        n = 0
        for r in _walk(doc):
            if not r["name"] and not r["text"]:
                continue
            r.update(source_file=rel, stage=stage, kind=kind)
            rows.append(r)
            n += 1
        if n == 0:
            # no lists of items: keep the file's readable values as one record
            leaves: list[str] = []
            _leaves(doc, leaves)
            if leaves:
                r = _rec(name=leaves[0], text=" · ".join(leaves[1:]), ts=_find_ts(doc))
                r.update(source_file=rel, stage=stage, kind=kind)
                rows.append(r)
                n = 1
        files.append({"file": rel, "size_kb": round(size / 1024, 1),
                      "status": "parsed" if n else "parsed, nothing found",
                      "stage": stage, "kind": kind, "records": n})

    files_df = pd.DataFrame(files, columns=["file", "size_kb", "status", "stage", "kind", "records"])
    df = pd.DataFrame(rows, columns=["name", "text", "ts", "event_type", "flags",
                                     "source_file", "stage", "kind"])
    df["timestamp"] = pd.to_datetime(df["ts"], unit="s", utc=True, errors="coerce")
    df = df.drop(columns=["ts"])
    # searches: the query is more useful than "You searched for"
    is_search = df["kind"].eq("search") & df["name"].str.lower().str.startswith("you searched")
    df.loc[is_search & df["text"].ne(""), "name"] = df.loc[is_search, "text"].str.split(" · ").str[0]

    platform = rules.detect_platform([f["file"] for f in files])
    df.insert(0, "dataset", label)
    df.insert(1, "platform", platform)

    if not len(files_df[files_df["file"].str.lower().str.endswith(".json")]) and n_html:
        notes.append("This export is in HTML format, so only the 'Ads interests' page could be read. Request it "
                     "again from Meta and choose JSON as the format to analyse everything else.")
    return Export(label=label, path=str(path), platform=platform, records=df,
                  files=files_df, notes=notes)


def discover(root: str | Path) -> list[Path]:
    """Folders and zips directly inside `root` that look like exports."""
    root = Path(root)
    if not root.exists():
        return []
    out = []
    for p in sorted(root.iterdir()):
        if p.name.startswith("."):
            continue
        if p.is_dir() or p.suffix.lower() == ".zip":
            out.append(p)
    return out
