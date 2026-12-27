"""Standard Konkani-English test sets, converted to Kannada script, for scoring models.

    export HF_TOKEN=...   # after accepting the terms of IN22-Gen, IN22-Conv and FLORES+ on Hugging Face
    python pipeline/benchmarks.py                    # writes data/corpus/test/*.jsonl

The sets are the ones IndicTrans2 and other Indic MT papers report on, so scores can be
compared with published numbers:
  in22_gen   IN22-Gen, 1,024 sentences (Wikipedia and web: news, culture, legal...)
  in22_conv  IN22-Conv, 1,503 sentences of everyday conversation
  flores     FLORES+ devtest, 1,012 sentences (Wikinews, Wikivoyage, Wikibooks)
All three were translated into Goan Konkani in Devanagari, so the Kannada-script text here
is a machine conversion (translit.py with schwa deletion), in Goan style. They measure
Konkani in Kannada script; they cannot show how well a model handles Mangalorean words.

Each line: {"id", "kok", "en", "kok_deva" (the original), "test", "style": "goan"}.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from translit import devanagari_to_kannada  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def in22(repo):
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download
    path = hf_hub_download(repo, "data/train-00000-of-00001.parquet", repo_type="dataset")
    table = pq.read_table(path, columns=["eng_Latn", "gom_Deva"]).to_pydict()
    return list(zip(table["gom_Deva"], table["eng_Latn"]))


def flores():
    from huggingface_hub import hf_hub_download
    side = {}
    for lang in ("gom_Deva", "eng_Latn"):
        path = hf_hub_download("openlanguagedata/flores_plus", f"devtest/{lang}.jsonl", repo_type="dataset")
        with open(path, encoding="utf-8") as f:
            side[lang] = {r["id"]: r["text"] for r in map(json.loads, f)}
    return [(side["gom_Deva"][i], side["eng_Latn"][i]) for i in sorted(side["gom_Deva"]) if i in side["eng_Latn"]]


SETS = {"in22_gen": lambda: in22("ai4bharat/IN22-Gen"),
        "in22_conv": lambda: in22("ai4bharat/IN22-Conv"),
        "flores": flores}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "corpus", "test"))
    ap.add_argument("--sets", nargs="+", default=list(SETS), choices=list(SETS))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for name in a.sets:
        try:
            pairs = SETS[name]()
        except Exception as e:  # usually: terms not accepted on Hugging Face, or no token
            print(f"{name}: skipped ({type(e).__name__}: {str(e)[:200]})")
            continue
        path = os.path.join(a.out, f"{name}.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for i, (deva, en) in enumerate(pairs):
                if deva and en:
                    f.write(json.dumps({"id": f"{name}:{i}", "kok": devanagari_to_kannada(deva, schwa_deletion=True),
                                        "en": en, "kok_deva": deva, "test": name, "style": "goan"},
                                       ensure_ascii=False) + "\n")
        print(f"{name}: {len(pairs)} pairs -> {path}")


if __name__ == "__main__":
    main()
