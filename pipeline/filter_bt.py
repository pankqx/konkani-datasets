"""Keep the machine translations from translate.py that look trustworthy.

    python pipeline/filter_bt.py data/corpus/pairs/bt_raw.jsonl
    python pipeline/filter_bt.py data/corpus/pairs/bt_raw.jsonl --min-chrf 30

The out-of-the-box model often leaves Konkani words untranslated, writing them out in
Latin letters ("Uprant" for ಉಪ್ರಾಂತ್, "after"), reads ಪುಣ್ ("but") as the city Pune, and
pads its output with long runs of dots. So, besides the round-trip score, a pair is dropped
when its English contains such a leaked word. A leaked word is one that is not English
(wordfreq), appears in many outputs, and is not capitalised almost every time it appears
inside a sentence, as real names are (Kundapur, Bantwal, Mendonsa).

The fine-tuned model sometimes ends a sentence with invented runs such as
"(1) (2) (3) (3) (3)" or "(Mother) (Mother-in-law) ...". Such pairs are dropped as repeats
or length: they also blew up the token length of a training batch.

Trailing runs of dots and quotes are trimmed first. Writes data/corpus/pairs/bt.jsonl
(layer "bt") and bt_stats.json, and prints the round-trip score distribution of what is kept.
"""
import argparse
import json
import os
import re
from collections import Counter

from wordfreq import zipf_frequency

TOKEN = re.compile(r"[A-Za-z][A-Za-z'-]*")
LETTER = re.compile(r"[^\W\d_]")
LATIN = re.compile(r"[A-Za-z]")
TAIL = re.compile(r"(?:\s*[.\"'“”‘’]){4,}\s*$")
DOTS = re.compile(r"\.{4,}")
KANNADA = re.compile(r"[\u0C80-\u0CFF]")
RUN = re.compile(r"(.)\1{5,}")  # "!!!!!!", "NNNNNN"


def tidy_english(en):
    en = TAIL.sub(".", en.strip())
    return DOTS.sub("...", en).strip()


def unknown(word):
    return zipf_frequency(word.lower(), "en") < 1.5


def scan(rows):
    """Count, for each non-English word, how often it appears and how often capitalised mid-sentence."""
    seen, inner, capital = Counter(), Counter(), Counter()
    for r in rows:
        words = TOKEN.findall(r["en"])
        for w in {w.lower() for w in words}:
            seen[w] += 1
        for w in words[1:]:
            lw = w.lower()
            inner[lw] += 1
            capital[lw] += w[0].isupper()
    leaks = set()
    for w, n in seen.items():
        if n >= 15 and unknown(w) and capital[w] < 0.99 * max(1, inner[w]):
            leaks.add(w)
    return leaks


def problem(r, min_chrf, leaks):
    en, kok = r["en"], r["kok"]
    letters = LETTER.findall(en)
    if not letters or len(LATIN.findall(en)) < 0.95 * len(letters):
        return "not_english"
    words = TOKEN.findall(en)
    lower = [w.lower() for w in words]
    if not 0.6 <= len(words) / max(1, len(kok.split())) <= 2.5 or len(en) > min(400, 3 * len(kok) + 30):
        return "length"
    if len(words) >= 6 and len(set(lower)) < 0.5 * len(words):
        return "repeats"
    # chunks with no letters, like "(3)", beyond those the Konkani has (numbers, dates)
    extra = sum(not LETTER.search(t) for t in en.split()) - sum(not KANNADA.search(t) for t in kok.split())
    if extra >= 3 or RUN.search(en):
        return "repeats"
    if any(w in leaks for w in lower) or ("pune" in lower and "ಪುಣೆ" not in kok):
        return "untranslated_word"
    if sum(unknown(w) for w in words) > 0.25 * len(words):
        return "many_unknown_words"
    if r["rt_chrf"] < min_chrf:
        return "low_round_trip"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--min-chrf", type=float, default=30)
    ap.add_argument("--out")
    a = ap.parse_args()
    out_path = a.out or os.path.join(os.path.dirname(os.path.abspath(a.raw)), "bt.jsonl")
    with open(a.raw, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    for r in rows:
        r["en"] = tidy_english(r["en"])
    leaks = scan(rows)
    stats, buckets = Counter(), Counter()
    with open(out_path, "w", encoding="utf-8") as out:
        for r in rows:
            stats["in"] += 1
            why = problem(r, a.min_chrf, leaks)
            if why:
                stats[why] += 1
                continue
            stats["kept"] += 1
            stats[f"kept_{r['source']}"] += 1
            buckets[min(9, int(r["rt_chrf"] // 10))] += 1
            out.write(json.dumps({"id": r["id"], "kok": r["kok"], "en": r["en"], "layer": "bt",
                                  "origin": f'{r["source"]}/{r["doc"]}', "style": r["style"],
                                  "rt_chrf": r["rt_chrf"]}, ensure_ascii=False) + "\n")
    stats["leaked_word_types"] = len(leaks)
    with open(os.path.splitext(out_path)[0] + "_stats.json", "w") as f:
        json.dump(dict(stats), f, indent=2)
    print("round-trip score of kept pairs:")
    for b in range(10):
        print(f"  {b * 10:3d}-{b * 10 + 9:3d}: {buckets[b]}")
    print(json.dumps(dict(stats), indent=2))
    print("wrote", out_path)


if __name__ == "__main__":
    main()
