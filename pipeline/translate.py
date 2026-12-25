"""Machine-translate Kannada-script Konkani sentences to English with IndicTrans2,
then back to Konkani, and score how much of the meaning survived the round trip.

Meant for a GPU (Kaggle or Colab, see notebooks/kaggle_translate.ipynb); it also runs,
slowly, on a CPU. IndicTrans2 knows Konkani in Devanagari (gom_Deva), so sentences are
converted with pipeline/translit.py on the way in.

    pip install "transformers==4.51.3" indictranstoolkit sacrebleu
    # transformers is pinned: the toolkit fails to import on 5.x, and the model's own code
    # breaks generate() from 4.54 on (see the model's Hugging Face discussion #4)
    export HF_TOKEN=...   # after accepting the terms of both IndicTrans2 models on Hugging Face
    python pipeline/translate.py data/corpus/mono/*.jsonl --out data/corpus/pairs/bt_raw.jsonl
    python pipeline/translate.py ... --shard 1/2 --device cuda:1   # second GPU, other half

Only sentences marked "complete" by clean.py are used. Order is a fixed shuffle, so
--max N takes an even sample across all books. Rerunning with the same --out skips
sentences already done, so a stopped run resumes.

Each output line: {"id", "kok", "en", "rt_chrf", "back", "source", "doc", "style"}.
"rt_chrf" (0-100) compares the sentence with its round-trip translation after removing
spelling differences between Goan and Mangalorean writing; pipeline/filter_bt.py uses it.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from translit import devanagari_to_kannada, for_model, kannada_to_devanagari  # noqa: E402

INDIC_EN = "ai4bharat/indictrans2-indic-en-dist-200M"
EN_INDIC = "ai4bharat/indictrans2-en-indic-dist-200M"
SPELLING = str.maketrans({"\u094D": None, "\u093C": None, "\u0901": "\u0902", "\u0940": "\u093F",
                          "\u0942": "\u0941", "\u0908": "\u0907", "\u090A": "\u0909"})


def rt_key(dev):
    """Devanagari text with virama, nukta and vowel-length differences removed."""
    return re.sub(r"[^\u0900-\u097F ]", "", dev.translate(SPELLING)).strip()


def order_key(row_id):
    return hashlib.md5(row_id.encode()).hexdigest()


class Translator:
    """An IndicTrans2 model: a Hugging Face name, or a folder written by train.py."""

    def __init__(self, name, device, fp16=True):
        import torch
        from IndicTransToolkit import IndicProcessor
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        self.torch, self.device, self.processor = torch, device, IndicProcessor
        info_path = os.path.join(name, "konkani.json")
        info = json.load(open(info_path)) if os.path.exists(info_path) else {}
        self.input_form = info.get("input_form", "plain")
        self.tok = AutoTokenizer.from_pretrained(info.get("base", name), trust_remote_code=True)
        dtype = torch.float16 if fp16 and device.startswith("cuda") else torch.float32
        self.model = AutoModelForSeq2SeqLM.from_pretrained(name, trust_remote_code=True,
                                                           torch_dtype=dtype).to(device).eval()

    def source(self, kannada):
        """Kannada-script Konkani in the Devanagari form this model was trained to read."""
        return for_model(kannada) if self.input_form == "norm" else kannada_to_devanagari(kannada)

    def __call__(self, sentences, src, tgt, beams=4):
        # a fresh processor per batch: it queues placeholders in preprocess and pops them in
        # postprocess, so one failed batch would otherwise leave the next call waiting forever
        ip = self.processor(inference=True)
        batch = ip.preprocess_batch(sentences, src_lang=src, tgt_lang=tgt)
        enc = self.tok(batch, padding="longest", truncation=True, max_length=256,
                       return_tensors="pt").to(self.device)
        with self.torch.inference_mode():
            out = self.model.generate(**enc, num_beams=beams, num_return_sequences=1, max_length=256)
        out = self.tok.batch_decode(out, skip_special_tokens=True, clean_up_tokenization_spaces=True)
        return ip.postprocess_batch(out, lang=tgt)


def load_rows(paths, shard, nshards, done, limit):
    rows = []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r.get("complete", True):
                    rows.append(r)
    rows.sort(key=lambda r: order_key(r["id"]))
    if limit:
        rows = rows[:limit]
    rows = [r for i, r in enumerate(rows) if i % nshards == shard]
    return [r for r in rows if r["id"] not in done]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+", help="mono jsonl files from clean.py")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max", type=int, help="translate at most this many sentences (before sharding)")
    ap.add_argument("--shard", default="0/1", help="k/n: this process takes every n-th sentence from k")
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--beams", type=int, default=4, help="beam size for Konkani -> English")
    ap.add_argument("--back-beams", type=int, default=1, help="beam size for the round trip")
    ap.add_argument("--fp32", action="store_true")
    ap.add_argument("--kok-en", default=INDIC_EN, help="Konkani -> English model (name or train.py folder)")
    ap.add_argument("--en-kok", default=EN_INDIC, help="English -> Konkani model for the round trip")
    a = ap.parse_args()
    shard, nshards = map(int, a.shard.split("/"))

    done = set()
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8") as f:
            done = {json.loads(line)["id"] for line in f if line.strip()}
    rows = load_rows(a.inputs, shard, nshards, done, a.max)
    print(f"{len(rows)} sentences to translate ({len(done)} already done)", flush=True)
    if not rows:
        return

    from sacrebleu.metrics import CHRF
    chrf = CHRF()
    to_en = Translator(a.kok_en, a.device, fp16=not a.fp32)
    to_kok = Translator(a.en_kok, a.device, fp16=not a.fp32)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    start, n = time.time(), 0
    with open(a.out, "a", encoding="utf-8") as out:
        for c in range(0, len(rows), a.batch * 32):  # sort chunks by length so batches pad less
            chunk = sorted(rows[c:c + a.batch * 32], key=lambda r: len(r["text"]))
            for b in range(0, len(chunk), a.batch):
                batch = chunk[b:b + a.batch]
                dev = [to_en.source(r["text"]) for r in batch]
                en = to_en(dev, "gom_Deva", "eng_Latn", beams=a.beams)
                back = to_kok(en, "eng_Latn", "gom_Deva", beams=a.back_beams)
                for r, e, k in zip(batch, en, back):
                    score = chrf.sentence_score(rt_key(k), [rt_key(kannada_to_devanagari(r["text"]))]).score
                    out.write(json.dumps({"id": r["id"], "kok": r["text"], "en": e, "rt_chrf": round(score, 1),
                                          "model": a.kok_en,
                                          "back": devanagari_to_kannada(k, schwa_deletion=True),
                                          "source": r.get("source"), "doc": r.get("doc"),
                                          "style": r.get("style")}, ensure_ascii=False) + "\n")
                out.flush()
                n += len(batch)
                if n % (a.batch * 20) < a.batch:
                    rate = n / (time.time() - start)
                    print(f"{n}/{len(rows)}  {rate:.1f} sentences/s  about "
                          f"{(len(rows) - n) / rate / 3600:.1f} h left", flush=True)
    secs = time.time() - start
    print(f"done: {n} sentences in {secs / 60:.1f} min", flush=True)
    print(f"RATE {n / secs:.2f}", flush=True)  # sentences per second, read by the notebook


if __name__ == "__main__":
    main()
