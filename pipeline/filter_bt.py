"""Keep the machine translations from translate.py that look trustworthy.

    python pipeline/filter_bt.py data/corpus/pairs/bt_raw.jsonl            # default threshold
    python pipeline/filter_bt.py data/corpus/pairs/bt_raw.jsonl --min-chrf 45

A pair is kept when its round-trip score (rt_chrf) reaches the threshold, the English is
plain English text, its length fits the Konkani, and it does not repeat itself (a common
failure of machine translation). Writes data/corpus/pairs/bt.jsonl with layer="bt" and
prints the score distribution, so the threshold can be tuned after Merel's check.
"""
import argparse
import json
import os
import re
from collections import Counter

LATIN = re.compile(r"[A-Za-z]")
LETTER = re.compile(r"[^\W\d_]")


def problem(r, min_chrf):
    en, kok = r["en"].strip(), r["kok"]
    if r["rt_chrf"] < min_chrf:
        return "low_round_trip"
    letters = LETTER.findall(en)
    if not letters or len(LATIN.findall(en)) < 0.95 * len(letters):
        return "not_english"
    words = en.lower().split()
    if not 0.5 <= len(words) / max(1, len(kok.split())) <= 3:
        return "length"
    if len(words) >= 6 and len(set(words)) < 0.5 * len(words):
        return "repeats"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--min-chrf", type=float, default=40)
    ap.add_argument("--out")
    a = ap.parse_args()
    out_path = a.out or os.path.join(os.path.dirname(a.raw), "bt.jsonl")
    stats, buckets = Counter(), Counter()
    with open(a.raw, encoding="utf-8") as f, open(out_path, "w", encoding="utf-8") as out:
        for line in f:
            r = json.loads(line)
            stats["in"] += 1
            buckets[min(9, int(r["rt_chrf"] // 10))] += 1
            why = problem(r, a.min_chrf)
            if why:
                stats[why] += 1
                continue
            stats["kept"] += 1
            out.write(json.dumps({"id": r["id"], "kok": r["kok"], "en": r["en"], "layer": "bt",
                                  "origin": f'{r["source"]}/{r["doc"]}', "style": r["style"],
                                  "rt_chrf": r["rt_chrf"]}, ensure_ascii=False) + "\n")
    print("round-trip score distribution:")
    for b in range(10):
        print(f"  {b * 10:3d}-{b * 10 + 9:3d}: {buckets[b]}")
    print(json.dumps(dict(stats), indent=2))
    print("wrote", out_path)


if __name__ == "__main__":
    main()
