"""Download Konkani PDFs (Veez and others) from amarkonkani.com.

Amar Konkani is run by the Konkani Institute, St Aloysius, Mangaluru. It is a
WordPress site, so its media API lists every uploaded PDF.

    python scrapers/amarkonkani.py list            # writes data/amarkonkani/manifest.csv
    python scrapers/amarkonkani.py download        # downloads every PDF in the manifest
    python scrapers/amarkonkani.py download --limit 5
"""
import argparse
import os
import sys
from urllib.parse import unquote, urlparse

sys.path.insert(0, os.path.dirname(__file__))
from common import DATA_DIR, polite_get, read_manifest, session, write_manifest  # noqa: E402

API = "https://amarkonkani.com/wp-json/wp/v2/media"
OUT = os.path.join(DATA_DIR, "amarkonkani")
MANIFEST = os.path.join(OUT, "manifest.csv")
FIELDS = ["id", "date", "title", "source_url", "filename", "is_veez"]


def list_pdfs():
    s = session()
    rows, page = [], 1
    while True:
        r = polite_get(s, API, params={"mime_type": "application/pdf", "per_page": 100,
                                       "page": page, "_fields": "id,date,title,source_url"})
        items = r.json()
        for m in items:
            name = unquote(os.path.basename(urlparse(m["source_url"]).path))
            title = m.get("title", {}).get("rendered", "")
            rows.append({
                "id": m["id"], "date": m["date"][:10], "title": title,
                "source_url": m["source_url"], "filename": f'{m["id"]}_{name}',
                "is_veez": int("ವೀಜ್" in name or "veez" in name.lower() or "ವೀಜ್" in title),
            })
        total_pages = int(r.headers.get("X-WP-TotalPages", page))
        if page >= total_pages:
            break
        page += 1
    write_manifest(MANIFEST, rows, FIELDS)
    veez = sum(int(r["is_veez"]) for r in rows)
    print(f"{len(rows)} PDFs listed ({veez} Veez) -> {MANIFEST}")


def download(limit=None, only_veez=False):
    rows = read_manifest(MANIFEST)
    if only_veez:
        rows = [r for r in rows if r["is_veez"] == "1"]
    if limit:
        rows = rows[:limit]
    pdf_dir = os.path.join(OUT, "pdf")
    os.makedirs(pdf_dir, exist_ok=True)
    s = session()
    done = skipped = failed = 0
    for r in rows:
        path = os.path.join(pdf_dir, r["filename"])
        if os.path.exists(path) and os.path.getsize(path) > 0:
            skipped += 1
            continue
        try:
            data = polite_get(s, r["source_url"], timeout=180).content
            with open(path + ".part", "wb") as f:
                f.write(data)
            os.replace(path + ".part", path)
            done += 1
            print(f"ok   {r['filename']} ({len(data) // 1024} KB)")
        except RuntimeError as e:
            failed += 1
            print(f"fail {e}")
    print(f"downloaded {done}, already had {skipped}, failed {failed}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "download"])
    ap.add_argument("--limit", type=int)
    ap.add_argument("--only-veez", action="store_true")
    a = ap.parse_args()
    list_pdfs() if a.cmd == "list" else download(a.limit, a.only_veez)
