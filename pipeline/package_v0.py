"""Package corpus v0: the translit and bt pairs in one release folder with a dataset card.

    python pipeline/package_v0.py data/corpus/pairs/translit.jsonl data/corpus/pairs/bt.jsonl \
        --out release/konkani-kn-en-v0

bt.jsonl must be the output of `filter_bt.py --min-chrf 0` on the second translation run
(the file the round 2 training notebook writes), so every pair keeps its round-trip score.

Each pair gets a "split": "dev" for the pairs held out when en-kok-v1 and kok-en-v1 were
trained (train.py's rule: per layer, the first 1,500 rows whose md5(id) % 200 == 0, bt rows
only from those with rt_chrf >= 20), "train" for the rest. Scores on the dev pairs are fair
for those models; the 100 pairs checked by hand are taken from them.

Writes pairs/translit.jsonl, pairs/bt.jsonl, stats.json and README.md (docs/corpus_v0_card.md).
"""
import argparse
import hashlib
import json
import os
import shutil
from collections import Counter

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DEV_SIZE = 1500


def held_out(row_id):
    return int(hashlib.md5(row_id.encode()).hexdigest(), 16) % 200 == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("translit")
    ap.add_argument("bt")
    ap.add_argument("--out", default=os.path.join(ROOT, "release", "konkani-kn-en-v0"))
    ap.add_argument("--bt-model", default="kok-en-v1", help="the model that wrote the bt English")
    a = ap.parse_args()
    os.makedirs(os.path.join(a.out, "pairs"), exist_ok=True)
    stats = {}

    with open(a.translit, encoding="utf-8") as f, \
            open(os.path.join(a.out, "pairs", "translit.jsonl"), "w", encoding="utf-8") as out:
        c, dev = Counter(), 0
        for line in f:
            r = json.loads(line)
            split = "dev" if held_out(r["id"]) and dev < DEV_SIZE else "train"
            dev += split == "dev"
            c["pairs"] += 1
            c[f"split_{split}"] += 1
            c[f"origin_{r['origin']}"] += 1
            out.write(json.dumps({"id": r["id"], "kok": r["kok"], "en": r["en"], "layer": "translit",
                                  "style": r["style"], "origin": r["origin"], "split": split,
                                  "kok_devanagari": r.get("src_deva", "")}, ensure_ascii=False) + "\n")
        stats["translit"] = dict(c)

    with open(a.bt, encoding="utf-8") as f, \
            open(os.path.join(a.out, "pairs", "bt.jsonl"), "w", encoding="utf-8") as out:
        c, dev = Counter(), 0
        for line in f:
            r = json.loads(line)
            split = "dev" if r["rt_chrf"] >= 20 and held_out(r["id"]) and dev < DEV_SIZE else "train"
            dev += split == "dev"
            source = r["origin"].split("/")[0]
            band = "rt>=35" if r["rt_chrf"] >= 35 else "rt 25-35" if r["rt_chrf"] >= 25 else \
                "rt 15-25" if r["rt_chrf"] >= 15 else "rt<15"
            c["pairs"] += 1
            c[f"split_{split}"] += 1
            c[f"source_{source}"] += 1
            c[f"style_{r['style']}"] += 1
            c[band] += 1
            out.write(json.dumps({"id": r["id"], "kok": r["kok"], "en": r["en"], "layer": "bt",
                                  "style": r["style"], "origin": r["origin"], "split": split,
                                  "rt_chrf": r["rt_chrf"], "mt_model": a.bt_model}, ensure_ascii=False) + "\n")
        stats["bt"] = dict(c)

    with open(os.path.join(a.out, "stats.json"), "w") as f:
        json.dump(stats, f, indent=2)
    shutil.copy(os.path.join(ROOT, "docs", "corpus_v0_card.md"), os.path.join(a.out, "README.md"))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
