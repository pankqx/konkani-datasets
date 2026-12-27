"""Score Konkani-English models on test sets (from benchmarks.py, or any jsonl with kok and en).

    python pipeline/evaluate.py data/corpus/test/*.jsonl --out bench_scores.json \
        --kok-en ai4bharat/indictrans2-indic-en-dist-200M models/kok-en-v2 \
        --en-kok ai4bharat/indictrans2-en-indic-dist-200M models/en-kok-v1

Konkani -> English: each model reads the Kannada-script sentence, converted the way it was
trained to read it. A ready-made model is also scored on the original Devanagari
("<name> (Devanagari input)"), which shows what the script conversion costs it.

English -> Konkani: the output is compared with the reference in Devanagari, the form the
models write (translate.py turns it into Kannada script). "chrF++ spelling-free" also ignores
virama, nukta and vowel length, the spelling differences between Goan and Mangalorean
writing, which would otherwise count against a model that writes Mangalorean spelling.

Writes chrF++ and BLEU per direction, test set and model to --out, and with --outputs every
translation, for reading next to the reference.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from translate import Translator, rt_key  # noqa: E402
from translit import kannada_to_devanagari  # noqa: E402


def label(name):
    return os.path.basename(os.path.normpath(name))


def translate_sorted(model, texts, src, tgt, batch):
    """Translate in batches of similar length (much faster), returning the original order."""
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    out = [""] * len(texts)
    for s in range(0, len(order), batch):
        idx = order[s:s + batch]
        for i, t in zip(idx, model([texts[i] for i in idx], src, tgt, beams=4)):
            out[i] = t
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tests", nargs="+")
    ap.add_argument("--kok-en", nargs="*", default=[], help="model names or train.py folders")
    ap.add_argument("--en-kok", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--outputs", help="jsonl of every translation")
    ap.add_argument("--max", type=int, default=0, help="first N sentences of each test set (0: all)")
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--device", help="default: cuda:0 if there is a GPU")
    a = ap.parse_args()

    import torch
    from sacrebleu.metrics import BLEU, CHRF
    a.device = a.device or ("cuda:0" if torch.cuda.is_available() else "cpu")
    tests = {}
    for path in a.tests:
        with open(path, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f]
        tests[os.path.splitext(os.path.basename(path))[0]] = rows[:a.max] if a.max else rows

    scores = {"kok-en": {}, "en-kok": {}}
    dump = open(a.outputs, "w", encoding="utf-8") if a.outputs else None

    def score(direction, test, name, src_texts, hyp, refs, rows, spelling_free=False):
        s = {"chrF++": round(CHRF(word_order=2).corpus_score(hyp, [refs]).score, 1),
             "BLEU": round(BLEU().corpus_score(hyp, [refs]).score, 1), "sentences": len(hyp)}
        if spelling_free:
            s["chrF++ spelling-free"] = round(CHRF(word_order=2).corpus_score(
                [rt_key(h) for h in hyp], [[rt_key(r) for r in refs]]).score, 1)
        scores[direction].setdefault(test, {})[name] = s
        print(direction, test, name, s, flush=True)
        if dump:
            for r, x, h, ref in zip(rows, src_texts, hyp, refs):
                dump.write(json.dumps({"direction": direction, "test": test, "model": name, "id": r["id"],
                                       "src": x, "hyp": h, "ref": ref}, ensure_ascii=False) + "\n")

    for name in a.kok_en:
        model = Translator(name, a.device)
        tuned = os.path.exists(os.path.join(name, "konkani.json"))
        for test, rows in tests.items():
            refs = [r["en"] for r in rows]
            src = [model.source(r["kok"]) for r in rows]
            score("kok-en", test, label(name), src, translate_sorted(model, src, "gom_Deva", "eng_Latn", a.batch), refs, rows)
            if not tuned and all("kok_deva" in r for r in rows):
                src = [r["kok_deva"] for r in rows]
                score("kok-en", test, label(name) + " (Devanagari input)", src,
                      translate_sorted(model, src, "gom_Deva", "eng_Latn", a.batch), refs, rows)
        del model
    for name in a.en_kok:
        model = Translator(name, a.device)
        for test, rows in tests.items():
            src = [r["en"] for r in rows]
            refs = [kannada_to_devanagari(r["kok"]) for r in rows]
            score("en-kok", test, label(name), src, translate_sorted(model, src, "eng_Latn", "gom_Deva", a.batch),
                  refs, rows, spelling_free=True)
        del model
    if dump:
        dump.close()
    with open(a.out, "w") as f:
        json.dump({k: v for k, v in scores.items() if v}, f, indent=2)


if __name__ == "__main__":
    main()
