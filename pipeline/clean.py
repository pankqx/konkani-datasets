"""Turn raw Kannada-script Konkani text into clean, deduplicated sentences.

    python pipeline/clean.py archive_org      # books from data/archive_org/text/
    python pipeline/clean.py veez             # OCR text from data/veez_ocr/
    python pipeline/clean.py archive_org --limit 20

Each document is first checked as a whole: Kannada-language books are dropped, and
Konkani ones get a style tag (mangalorean or saraswat). Each sentence is then
filtered for length, script, OCR damage and stray Kannada, and deduplicated
across everything already in data/corpus/mono/.

Output: data/corpus/mono/<source>.jsonl, one sentence per line:
    {"id": "...", "text": "...", "source": "...", "doc": "...", "style": "...", "complete": true}
"complete" marks sentences that end with sentence punctuation; only those go to translation.
plus data/corpus/mono/<source>_stats.json.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "analysis"))
sys.path.insert(0, os.path.join(HERE, "..", "scrapers"))
from common import DATA_DIR, script_counts  # noqa: E402
from konkani_check import BROKEN, KANNADA_WORDS, KONKANI_WORDS, check, words  # noqa: E402
from textnorm import sentences  # noqa: E402

INPUTS = {
    "archive_org": os.path.join(DATA_DIR, "archive_org", "text", "*.txt"),
    "veez": os.path.join(DATA_DIR, "veez_ocr", "*.txt"),
}
OUT_DIR = os.path.join(DATA_DIR, "corpus", "mono")
NOISE = re.compile(r"https?://|www\.|@|\d{6,}|[|_=#*]{2,}|\.{4,}")
KANNADA_LETTER = re.compile(r"[\u0C80-\u0CFF]")
JUNK_TOKEN = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]{1,2}(?![A-Za-z0-9])")  # OCR debris like "C, Do 6"
COMPLETE = re.compile(r"[.!?\u0964\u0965][\"'”’)]*$")
DEDUPE_KEY = re.compile(r"[^\u0C80-\u0CFF]")


def keep(sentence):
    """Return a reason to drop the sentence, or None to keep it."""
    ws = words(sentence)
    if not 4 <= len(ws) <= 60:
        return "length"
    c = script_counts(sentence)
    letters = sum(c.values())
    if letters == 0 or c["kannada"] / letters < 0.9:
        return "script"
    if sum(ch.isdigit() for ch in sentence) > 0.15 * len(sentence) or NOISE.search(sentence):
        return "noise"
    if sum(1 for w in ws if BROKEN.search(w)) > 0.1 * len(ws) or len(JUNK_TOKEN.findall(sentence)) >= 2:
        return "ocr"
    if sum(1 for w in ws if len(KANNADA_LETTER.findall(w)) <= 2) > 0.4 * len(ws):
        return "ocr"  # mostly one-letter fragments: OCR of a photo or a broken layout
    kan = sum(w in KANNADA_WORDS for w in ws)
    kon = sum(w in KONKANI_WORDS for w in ws)
    if kan >= 2 and kan > kon:
        return "kannada"
    return None


def existing_keys(skip_source):
    keys = set()
    for path in glob.glob(os.path.join(OUT_DIR, "*.jsonl")):
        if os.path.basename(path) == f"{skip_source}.jsonl":
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                keys.add(hashlib.md5(DEDUPE_KEY.sub("", json.loads(line)["text"]).encode()).digest())
    return keys


def run(source, limit=None):
    files = sorted(glob.glob(INPUTS[source]))
    if limit:
        files = files[:limit]
    os.makedirs(OUT_DIR, exist_ok=True)
    seen = existing_keys(source)  # dedupe against the other sources too
    stats = {"documents": 0, "kept_documents": 0, "dropped_documents": {}, "sentences_in": 0,
             "sentences_kept": 0, "dropped": {}, "duplicates": 0, "styles": {}}
    out_path = os.path.join(OUT_DIR, f"{source}.jsonl")
    with open(out_path + ".part", "w", encoding="utf-8") as out:
        for path in files:
            doc = os.path.splitext(os.path.basename(path))[0]
            text = open(path, encoding="utf-8", errors="ignore").read()
            stats["documents"] += 1
            info = check(text)
            if info["verdict"] != "konkani":
                stats["dropped_documents"][info["verdict"]] = stats["dropped_documents"].get(info["verdict"], 0) + 1
                continue
            stats["kept_documents"] += 1
            style = info["style"]
            n = 0
            for sent in sentences(text):
                stats["sentences_in"] += 1
                reason = keep(sent)
                if reason:
                    stats["dropped"][reason] = stats["dropped"].get(reason, 0) + 1
                    continue
                key = hashlib.md5(DEDUPE_KEY.sub("", sent).encode()).digest()
                if key in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(key)
                n += 1
                complete = bool(COMPLETE.search(sent))  # ends like a sentence, not a heading or fragment
                stats["complete"] = stats.get("complete", 0) + complete
                out.write(json.dumps({"id": f"{source}:{doc}:{n}", "text": sent, "source": source,
                                      "doc": doc, "style": style, "complete": complete},
                                     ensure_ascii=False) + "\n")
                stats["sentences_kept"] += 1
                stats["styles"][style] = stats["styles"].get(style, 0) + 1
            if stats["documents"] % 100 == 0:
                print(f"{stats['documents']}/{len(files)} documents, {stats['sentences_kept']:,} sentences kept")
    os.replace(out_path + ".part", out_path)
    with open(os.path.join(OUT_DIR, f"{source}_stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source", choices=sorted(INPUTS))
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    run(a.source, a.limit)
