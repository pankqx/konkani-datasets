"""OCR Veez PDF issues with Tesseract's Kannada model.

The text layer inside Veez PDFs is scrambled, so every page is rendered to an image
and read by OCR instead. Pages that come back with almost no Kannada text (photos,
adverts) are left out.

    sudo apt install -y tesseract-ocr tesseract-ocr-kan     # once
    python pipeline/ocr_veez.py                  # all downloaded Veez issues
    python pipeline/ocr_veez.py --limit 2        # test on two issues
    python pipeline/ocr_veez.py --workers 4      # parallel pages (default: CPU count)

Output: data/veez_ocr/<issue>.txt, pages separated by blank lines. Finished issues are
skipped on a rerun, so it can be stopped with Ctrl+C and resumed.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scrapers"))
from common import DATA_DIR, read_manifest, script_counts  # noqa: E402

PDF_DIR = os.path.join(DATA_DIR, "amarkonkani", "pdf")
OUT_DIR = os.path.join(DATA_DIR, "veez_ocr")
DPI = 300


def ocr_page(args):
    path, index = args
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(path)
    image = doc[index].render(scale=DPI / 72).to_pil().convert("L")
    with tempfile.NamedTemporaryFile(suffix=".png") as tmp:
        image.save(tmp.name)
        # one thread per Tesseract: the pages already run in parallel, and extra threads only fight
        res = subprocess.run(["tesseract", tmp.name, "stdout", "-l", "kan", "--psm", "3"],
                             capture_output=True, text=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    text = res.stdout
    return index, text if script_counts(text)["kannada"] >= 80 else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args()
    import pypdfium2 as pdfium
    rows = [r for r in read_manifest(os.path.join(DATA_DIR, "amarkonkani", "manifest.csv")) if r["is_veez"] == "1"]
    rows = [r for r in rows if os.path.exists(os.path.join(PDF_DIR, r["filename"]))]
    rows.sort(key=lambda r: os.path.getsize(os.path.join(PDF_DIR, r["filename"])))  # small issues first
    if a.limit:
        rows = rows[:a.limit]
    os.makedirs(OUT_DIR, exist_ok=True)
    with Pool(a.workers) as pool:
        for i, r in enumerate(rows, 1):
            name = os.path.splitext(r["filename"])[0]
            out = os.path.join(OUT_DIR, name + ".txt")
            if os.path.exists(out):
                continue
            path = os.path.join(PDF_DIR, r["filename"])
            pages = len(pdfium.PdfDocument(path))
            results = dict(pool.map(ocr_page, [(path, p) for p in range(pages)]))
            text = "\n\n".join(results[p] for p in range(pages) if results[p])
            with open(out + ".part", "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(out + ".part", out)
            kept = sum(1 for t in results.values() if t)
            print(f"{i}/{len(rows)} {name}: {kept}/{pages} pages with text")


if __name__ == "__main__":
    main()
