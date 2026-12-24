"""Turn BPCC's Goan Konkani-English pairs (Devanagari) into Kannada-script pairs.

BPCC (ai4bharat/BPCC, gated) is the largest human-made Konkani-English parallel set,
but it is Goan Konkani in Devanagari. Converting the script lets the model learn
Kannada-script reading and writing from it; the words stay Goan, so every pair is
tagged layer="translit", style="goan" and is kept apart from Mangalorean text.

    python pipeline/bpcc_to_kannada.py

Reads data/external/hf/ai4bharat__BPCC/*/gom_Deva.tsv and writes
data/corpus/pairs/translit.jsonl:
    {"id", "kok", "en", "layer": "translit", "origin": "BPCC/<subset>", "style": "goan", "src_deva"}
"""
import csv
import glob
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scrapers"))
from common import DATA_DIR  # noqa: E402
from translit import devanagari_to_kannada, leftover  # noqa: E402

BPCC_DIR = os.path.join(DATA_DIR, "external", "hf", "ai4bharat__BPCC")
OUT_DIR = os.path.join(DATA_DIR, "corpus", "pairs")
SPACES = re.compile(r"\s+")


def rows():
    csv.field_size_limit(10 ** 9)
    for path in sorted(glob.glob(os.path.join(BPCC_DIR, "*", "gom_Deva.tsv"))):
        subset = os.path.basename(os.path.dirname(path))
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                if r.get("src_lang") == "eng_Latn":
                    en, gom = r["src"], r["tgt"]
                else:
                    en, gom = r["tgt"], r["src"]
                yield subset, SPACES.sub(" ", en or "").strip(), SPACES.sub(" ", gom or "").strip()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    stats, seen = Counter(), set()
    out_path = os.path.join(OUT_DIR, "translit.jsonl")
    with open(out_path, "w", encoding="utf-8") as out:
        for n, (subset, en, gom) in enumerate(rows()):
            stats["in"] += 1
            if not en or not gom:
                stats["drop_empty"] += 1
                continue
            kok = devanagari_to_kannada(gom, schwa_deletion=True)
            if leftover(kok):
                stats["drop_unconverted"] += 1
                continue
            ratio = len(kok.split()) / max(1, len(en.split()))
            if not 0.3 <= ratio <= 3:
                stats["drop_length_ratio"] += 1
                continue
            key = (kok, en.lower())
            if key in seen:
                stats["duplicate"] += 1
                continue
            seen.add(key)
            stats["kept"] += 1
            stats[f"kept_{subset}"] += 1
            out.write(json.dumps({"id": f"bpcc:{subset}:{n}", "kok": kok, "en": en, "layer": "translit",
                                  "origin": f"BPCC/{subset}", "style": "goan", "src_deva": gom},
                                 ensure_ascii=False) + "\n")
    with open(os.path.join(OUT_DIR, "translit_stats.json"), "w") as f:
        json.dump(dict(stats), f, indent=2)
    print(json.dumps(dict(stats), indent=2))
    print("wrote", out_path)


if __name__ == "__main__":
    main()
