"""Fetch OCR text of Konkani books from the Internet Archive's Vishwakonkani collection.

The World Konkani Centre, Mangaluru, scanned these books (Servants of Knowledge
project). Scripts are mixed (Kannada, Devanagari, Roman), so each text is tagged
with its main script and only Kannada-script texts are kept by default.

    python scrapers/archive_org.py list                 # data/archive_org/manifest.csv
    python scrapers/archive_org.py fetch --limit 30     # OCR text into data/archive_org/text/
    python scrapers/archive_org.py fetch --all-scripts  # keep every script
"""
import argparse
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from common import (DATA_DIR, main_script, polite_get, read_manifest, script_counts,  # noqa: E402
                    session, write_manifest)

SEARCH = "https://archive.org/advancedsearch.php"
# The /stream page is served from archive.org itself and embeds the OCR text in <pre>.
STREAM = "https://archive.org/stream/{id}/{id}_djvu.txt"
COLLECTION = "Vishwakonkani"
OUT = os.path.join(DATA_DIR, "archive_org")
MANIFEST = os.path.join(OUT, "manifest.csv")
FIELDS = ["identifier", "title", "date", "language", "script", "kannada_chars", "chars"]


def list_items():
    s = session()
    rows, page = [], 1
    while True:
        r = polite_get(s, SEARCH, params={
            "q": f"collection:{COLLECTION}", "fl[]": ["identifier", "title", "date", "language"],
            "rows": 500, "page": page, "output": "json"})
        docs = r.json()["response"]["docs"]
        for d in docs:
            rows.append({k: (", ".join(d[k]) if isinstance(d.get(k), list) else d.get(k, ""))
                         for k in ["identifier", "title", "date", "language"]})
        if len(docs) < 500:
            break
        page += 1
    write_manifest(MANIFEST, rows, FIELDS)
    print(f"{len(rows)} items in collection {COLLECTION} -> {MANIFEST}")


def fetch(limit=None, all_scripts=False):
    rows = read_manifest(MANIFEST)
    text_dir = os.path.join(OUT, "text")
    os.makedirs(text_dir, exist_ok=True)
    s = session()
    todo = [r for r in rows if not r.get("script")]
    if limit:
        todo = todo[:limit]
    for i, r in enumerate(todo, 1):
        try:
            page = polite_get(s, STREAM.format(id=r["identifier"]), timeout=120).text
        except RuntimeError as e:
            print(f"fail {e}")
            r["script"] = "error"
            continue
        m = re.search(r"<pre[^>]*>(.*?)</pre>", page, re.S)
        text = html.unescape(m.group(1)) if m else ""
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
