"""Pick the sentences to machine-translate first (corpus v0), within free GPU time.

    python pipeline/select_for_mt.py                  # about 300,000 sentences
    python pipeline/select_for_mt.py --per-doc 300    # more per book

Takes complete sentences of 5 to 40 words: every Veez sentence (current Mangalorean news
writing, closest to what the model should handle), plus up to --per-doc sentences from each
book, picked by a fixed shuffle so that no single long book dominates. Both writing styles
(mangalorean, saraswat) are kept in their natural proportion.

Writes data/corpus/mono/mt_v0.jsonl (same fields as clean.py), small enough to upload to Kaggle.
"""
import argparse
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scrapers"))
from common import DATA_DIR  # noqa: E402

MONO = os.path.join(DATA_DIR, "corpus", "mono")


def order(row_id):
    """A fixed pseudo-random number per sentence, for a repeatable shuffle."""
    return int.from_bytes(hashlib.md5(row_id.encode()).digest()[:8], "big")


def eligible(path, min_words, max_words):
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("complete") and min_words <= len(r["text"].split()) <= max_words:
                yield r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-doc", type=int, default=150, help="most sentences taken from one book")
    ap.add_argument("--min-words", type=int, default=5)
    ap.add_argument("--max-words", type=int, default=40)
    ap.add_argument("--out", default=os.path.join(MONO, "mt_v0.jsonl"))
    a = ap.parse_args()

    stats = Counter()
    with open(a.out, "w", encoding="utf-8") as out:
        veez = os.path.join(MONO, "veez.jsonl")
        if os.path.exists(veez):
            for r in eligible(veez, a.min_words, a.max_words):
                out.write(json.dumps(r, ensure_ascii=False) + "\n")
                stats["veez"] += 1
                stats[r["style"]] += 1
        # two passes, so that memory holds one small number per sentence, not the sentences
        books_path = os.path.join(MONO, "archive_org.jsonl")
        keys = defaultdict(list)
        for r in eligible(books_path, a.min_words, a.max_words):
            keys[r["doc"]].append(order(r["id"]))
        cutoff = {doc: sorted(k)[min(a.per_doc, len(k)) - 1] for doc, k in keys.items()}
        for r in eligible(books_path, a.min_words, a.max_words):
            if order(r["id"]) <= cutoff[r["doc"]]:
                out.write(json.dumps(r, ensure_ascii=False) + "\n")
                stats["books"] += 1
                stats[r["style"]] += 1
        stats["book_documents"] = len(keys)
    stats["total"] = stats["veez"] + stats["books"]
    print(json.dumps(dict(stats), indent=2))
    print("wrote", a.out)


if __name__ == "__main__":
    main()
