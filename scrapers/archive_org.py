"""Fetch OCR text of Konkani books from the Internet Archive's Vishwakonkani collection.

The World Konkani Centre, Mangaluru, scanned these books (Servants of Knowledge
project). Scripts are mixed (Kannada, Devanagari, Roman), so each text is tagged
with its main script and only Kannada-script texts are kept by default.

    python scrapers/archive_org.py list                 # data/archive_org/manifest.csv (safe to rerun)
    python scrapers/archive_org.py fetch --limit 30     # OCR text into data/archive_org/text/
    python scrapers/archive_org.py fetch --all-scripts  # keep every script
"""
import argparse
import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from common import (DATA_DIR, main_script, polite_get, read_manifest, script_counts,  # noqa: E402
                    session, write_manifest)

SCRAPE = "https://archive.org/services/search/v1/scrape"
# The /stream page is served from archive.org itself and embeds the OCR text in <pre>.
STREAM = "https://archive.org/stream/{id}/{id}_djvu.txt"
COLLECTION = "Vishwakonkani"
OUT = os.path.join(DATA_DIR, "archive_org")
MANIFEST = os.path.join(OUT, "manifest.csv")
FIELDS = ["identifier", "title", "date", "language", "script", "kannada_chars", "chars"]


def list_items():
    """List every item with the scrape API (stable, no duplicates), keeping earlier fetch progress."""
    s = session()
    rows, cursor = [], None
    while True:
        params = {"q": f"collection:{COLLECTION}", "fields": "identifier,title,date,language", "count": 5000}
        if cursor:
            params["cursor"] = cursor
        d = polite_get(s, SCRAPE, params=params).json()
        for item in d["items"]:
            rows.append({k: (", ".join(item[k]) if isinstance(item.get(k), list) else item.get(k, ""))
                         for k in ["identifier", "title", "date", "language"]})
        cursor = d.get("cursor")
        if not cursor:
            break
    # keep script labels from an earlier run so fetch does not redo those items
    if os.path.exists(MANIFEST):
        done = {r["identifier"]: r for r in read_manifest(MANIFEST) if r.get("script")}
        for r in rows:
            if r["identifier"] in done:
                for k in ("script", "kannada_chars", "chars"):
                    r[k] = done[r["identifier"]].get(k, "")
    seen, unique = set(), []
    for r in rows:
        if r["identifier"] not in seen:
            seen.add(r["identifier"])
            unique.append(r)
    write_manifest(MANIFEST, unique, FIELDS)
    todo = sum(1 for r in unique if not r.get("script"))
    print(f"{len(unique)} items in collection {COLLECTION} ({todo} not checked yet) -> {MANIFEST}")


def book_text(s, ident, peek_only=True, peek_bytes=150_000):
    """OCR text of a book. With peek_only, read the first part and stop early unless it is Kannada script."""
    time.sleep(1)
    r = s.get(STREAM.format(id=ident), timeout=120, stream=True)
    if r.status_code != 200:
        raise RuntimeError(f"{ident}: HTTP {r.status_code}")
    r.encoding = r.encoding or "utf-8"
    chunks, size, decided = [], 0, not peek_only
    for chunk in r.iter_content(65536, decode_unicode=True):
        chunks.append(chunk)
        size += len(chunk)
        if not decided and size >= peek_bytes:
            head = "".join(chunks)
            m = re.search(r"<pre[^>]*>(.*)", head, re.S)
            if m and main_script(html.unescape(m.group(1))) != "kannada":
                r.close()
                return html.unescape(m.group(1))  # partial text is enough to label the script
            decided = True
    page = "".join(chunks)
    m = re.search(r"<pre[^>]*>(.*?)</pre>", page, re.S)
    return html.unescape(m.group(1)) if m else ""


def fetch(limit=None, all_scripts=False):
    rows = read_manifest(MANIFEST)
    text_dir = os.path.join(OUT, "text")
    os.makedirs(text_dir, exist_ok=True)
    s = session()
    todo = [r for r in rows if not r.get("script")]
    if limit:
        todo = todo[:limit]
    for i, r in enumerate(todo, 1):
        if not all_scripts and main_script(r.get("title", "")) == "devanagari":
            r["script"] = "devanagari-title"  # Devanagari titles are Devanagari inside; skip the download
            print(f"{i}/{len(todo)} skip       {r['identifier']} {r['title'][:50]}")
            continue
        try:
            text = book_text(s, r["identifier"], peek_only=not all_scripts)
        except RuntimeError as e:
            print(f"fail {e}")
            r["script"] = "error"
            continue
        r["script"] = main_script(text)
        r["kannada_chars"] = script_counts(text)["kannada"]
        r["chars"] = len(text)
        if text and (all_scripts or r["script"] == "kannada"):
            with open(os.path.join(text_dir, r["identifier"] + ".txt"), "w", encoding="utf-8") as f:
                f.write(text)
        print(f"{i}/{len(todo)} {r['script']:10} {r['identifier']} {r['title'][:50]}")
        if i % 20 == 0:
            write_manifest(MANIFEST, rows, FIELDS)  # save progress
    write_manifest(MANIFEST, rows, FIELDS)
    seen = [r for r in rows if r.get("script")]
    kn = [r for r in seen if r["script"] == "kannada"]
    print(f"checked {len(seen)} items, {len(kn)} in Kannada script")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "fetch"])
    ap.add_argument("--limit", type=int)
    ap.add_argument("--all-scripts", action="store_true")
    a = ap.parse_args()
    list_items() if a.cmd == "list" else fetch(a.limit, a.all_scripts)
