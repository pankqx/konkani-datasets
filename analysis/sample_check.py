"""Step 1 sample check: how much downloaded text is real Konkani, and how readable is it?

    python analysis/sample_check.py --books 50 --veez 10

Reads data/archive_org/ and data/amarkonkani/ (fetching sample books it does not
have yet) and writes data/reports/sample_check.csv plus random example lines in
data/reports/sample_lines.txt for a human to eyeball. Changes no source data.
"""
import argparse
import csv
import html
import os
import random
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scrapers"))
sys.path.insert(0, os.path.dirname(__file__))
from common import DATA_DIR, main_script, polite_get, read_manifest, session  # noqa: E402
from konkani_check import check  # noqa: E402

REPORTS = os.path.join(DATA_DIR, "reports")
STREAM = "https://archive.org/stream/{id}/{id}_djvu.txt"


def book_text(s, ident, text_dir):
    path = os.path.join(text_dir, ident + ".txt")
    if os.path.exists(path):
        return open(path, encoding="utf-8").read()
    page = polite_get(s, STREAM.format(id=ident), timeout=120).text
    m = re.search(r"<pre[^>]*>(.*?)</pre>", page, re.S)
    return html.unescape(m.group(1)) if m else ""


def sample_books(n, rng):
    """Random Kannada-script books: from the manifest's labels when present, else checked on the fly."""
    manifest = read_manifest(os.path.join(DATA_DIR, "archive_org", "manifest.csv"))
    text_dir = os.path.join(DATA_DIR, "archive_org", "text")
    labelled = [r for r in manifest if r.get("script") == "kannada"]
    pool = labelled if len(labelled) >= n * 2 else manifest
    rng.shuffle(pool)
    s = session()
    out = []
    for r in pool:
        if len(out) >= n:
            break
        text = book_text(s, r["identifier"], text_dir)
        if main_script(text) != "kannada":
            continue
        out.append((r["identifier"], r.get("title", ""), text))
    return out


def page_kind(t):
    n = len(t)
    if n < 200:
        return "empty"
    lat1 = len(re.findall(r"[\u00a0-\u00ff]", t))
    cjk = len(re.findall(r"[\u3000-\u9fff]", t))
    if lat1 > n * 0.08:
        return "nudi"
    if cjk > 20:
        return "garbled"
    return "unicode"


def sample_veez(n, rng):
    import pypdfium2 as pdfium
    pdf_dir = os.path.join(DATA_DIR, "amarkonkani", "pdf")
    rows = [r for r in read_manifest(os.path.join(DATA_DIR, "amarkonkani", "manifest.csv")) if r["is_veez"] == "1"]
    rng.shuffle(rows)
    s = session()
    out = []
    for r in rows[:n]:
        path = os.path.join(pdf_dir, r["filename"])
        if not os.path.exists(path):
            os.makedirs(pdf_dir, exist_ok=True)
            with open(path, "wb") as f:
                f.write(polite_get(s, r["source_url"], timeout=180).content)
        doc = pdfium.PdfDocument(path)
        kinds, clean = {}, []
        for i in range(len(doc)):
            t = doc[i].get_textpage().get_text_range()
            k = page_kind(t)
            kinds[k] = kinds.get(k, 0) + 1
            if k == "unicode":
                clean.append(t)
        out.append((r["filename"], len(doc), kinds, "\n".join(clean)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--books", type=int, default=50)
    ap.add_argument("--veez", type=int, default=10)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    os.makedirs(REPORTS, exist_ok=True)
    rows, lines = [], []
    for ident, title, text in sample_books(a.books, rng):
        c = check(text)
        rows.append({"source": "archive_org", "id": ident, "title": title, **c})
        good = [l.strip() for l in text.splitlines() if len(l.strip()) > 40]
        lines += [f"[{ident} | {c['verdict']}] {l}" for l in rng.sample(good, min(3, len(good)))]
    for name, pages, kinds, clean in sample_veez(a.veez, rng):
        c = check(clean)
        rows.append({"source": "veez", "id": name, "title": f"{pages} pages: " +
                     ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())), **c})
        good = [l.strip() for l in clean.splitlines() if len(l.strip()) > 40]
        lines += [f"[{name} | {c['verdict']}] {l}" for l in rng.sample(good, min(3, len(good)))]
    fields = ["source", "id", "title", "words", "verdict", "virama_final", "konkani_hits",
              "kannada_hits", "junk_ratio", "broken_word_ratio"]
    with open(os.path.join(REPORTS, "sample_check.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(REPORTS, "sample_lines.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    for src in ("archive_org", "veez"):
        part = [r for r in rows if r["source"] == src]
        if not part:
            continue
        verdicts = {}
        for r in part:
            verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
        words = sum(r["words"] for r in part)
        print(f"{src}: {len(part)} docs, {words:,} Kannada-script words, verdicts {verdicts}, "
              f"median junk {sorted(r['junk_ratio'] for r in part)[len(part)//2]}, "
              f"median broken words {sorted(r['broken_word_ratio'] for r in part)[len(part)//2]}")


if __name__ == "__main__":
    main()
