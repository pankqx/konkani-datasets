"""Fine-tune IndicTrans2 (distilled 200M) on Kannada-script Konkani-English pairs.

Meant for one Kaggle/Colab GPU (see notebooks/kaggle_train.ipynb).

    python pipeline/train.py --direction kok-en --pairs translit.jsonl --out kok-en-v1
    python pipeline/train.py --direction en-kok --pairs translit.jsonl bt.jsonl --out en-kok-v1
    python pipeline/train.py --direction en-kok --pairs mangalorean.jsonl --dev mangalorean_dev.jsonl \
        --init en-kok-v1 --out en-kok-mlr-v2          # go on from a fine-tuned model
    python pipeline/train.py ... --max-steps 100      # quick test of the whole pipeline

The whole model is trained (not LoRA): it has to learn a new script and Mangalorean
spelling, not just a new domain. Konkani is fed to the model as Devanagari
(translit.for_model when it is the source, translit.kannada_to_devanagari when it is
the target). A fixed 0.5% of the pairs (at most --dev-size) is held out for scoring, unless
--dev names a file of held-out pairs (select_mangalorean.py writes one).

The output folder holds the model, konkani.json (the base model and input form, which
translate.py reads) and scores.json: chrF++ and BLEU on the held-out pairs of each layer
(translit: human BPCC translations; bt: machine English, so for kok-en its score only shows
agreement with the earlier model) for the base and the fine-tuned model, and, with --probe,
how often each leaves non-English words in its translation of real Mangalorean sentences
(lower is better; names count too). Probe sentences are kept out of training.
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from translate import EN_INDIC, INDIC_EN, Translator  # noqa: E402
from translit import for_model, kannada_to_devanagari  # noqa: E402

LANG = {"kok-en": ("gom_Deva", "eng_Latn", INDIC_EN), "en-kok": ("eng_Latn", "gom_Deva", EN_INDIC)}


class Collator:
    """Pads a batch the way IndicTrans2 expects: inputs on the left, labels on the right with
    -100. (Same as IndicTransToolkit's IndicDataCollator, whose 1.1.1 release fails with a
    NameError.)"""

    def __init__(self, tokenizer, model):
        self.tok, self.model = tokenizer, model  # not "tokenizer": Trainer would try to save it

    def __call__(self, features):
        import numpy as np
        from transformers.data.data_collator import pad_without_fast_tokenizer_warning
        longest = max(len(f["labels"]) for f in features)
        longest = (longest + 7) // 8 * 8
        for f in features:
            f["labels"] = np.array(list(f["labels"]) + [-100] * (longest - len(f["labels"])), dtype=np.int64)
        side, self.tok.padding_side = self.tok.padding_side, "left"
        try:
            batch = pad_without_fast_tokenizer_warning(self.tok, features, padding="longest",
                                                       pad_to_multiple_of=8, return_tensors="pt")
        finally:
            self.tok.padding_side = side
        if hasattr(self.model, "prepare_decoder_input_ids_from_labels"):
            batch["decoder_input_ids"] = self.model.prepare_decoder_input_ids_from_labels(labels=batch["labels"])
        return batch


def load_pairs(paths, min_rt):
    rows = []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r.get("rt_chrf", 100) >= min_rt and r["kok"].strip() and r["en"].strip():
                    rows.append(r)
    return rows


def split(rows, dev_size, exclude=()):
    """Hold out a fixed 0.5% of each layer (at most dev_size per layer); drop rows in exclude."""
    rows = [r for r in rows if r["id"] not in exclude]
    dev, per_layer = [], {}
    for r in rows:
        layer = r.get("layer", "pairs")
        if int(hashlib.md5(r["id"].encode()).hexdigest(), 16) % 200 == 0 and per_layer.get(layer, 0) < dev_size:
            dev.append(r)
            per_layer[layer] = per_layer.get(layer, 0) + 1
    dev_ids = {r["id"] for r in dev}
    return [r for r in rows if r["id"] not in dev_ids], dev


def sides(rows, direction):
    if direction == "kok-en":
        return [for_model(r["kok"]) for r in rows], [r["en"] for r in rows]
    return [r["en"] for r in rows], [kannada_to_devanagari(r["kok"]) for r in rows]


def translate_all(model, texts, src, tgt, batch=32):
    out = []
    for i in range(0, len(texts), batch):
        out += model(texts[i:i + batch], src, tgt, beams=4)
    return out


def unknown_rate(english):
    from wordfreq import zipf_frequency
    token = re.compile(r"[A-Za-z][A-Za-z'-]*")
    bad = sum(any(zipf_frequency(w.lower(), "en") < 1.5 for w in token.findall(e)) for e in english)
    return round(100 * bad / max(1, len(english)), 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--direction", choices=sorted(LANG), required=True)
    ap.add_argument("--pairs", nargs="+", required=True, help="jsonl files with kok and en")
    ap.add_argument("--dev", help="jsonl of pairs to hold out, instead of 0.5%% of --pairs")
    ap.add_argument("--init", help="train.py folder to start from, instead of the ready-made model")
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-rt", type=float, default=0, help="skip machine pairs with a lower rt_chrf")
    ap.add_argument("--epochs", type=float, default=2)
    ap.add_argument("--max-steps", type=int, default=-1)
    # 16 x 4 = 64 pairs per update. 32 x 2 ran out of memory on a 16 GB T4 once the book
    # sentences were added: the trainer starts with the longest batch, up to 256 tokens a side.
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--accum", type=int, default=4)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--eval-steps", type=int, default=500)
    ap.add_argument("--dev-size", type=int, default=1500)
    ap.add_argument("--eval-sentences", type=int, default=500, help="held-out pairs translated for scores")
    ap.add_argument("--probe", help="mono jsonl (mt_v0.jsonl) for the non-English-word check")
    ap.add_argument("--probe-sentences", type=int, default=500)
    ap.add_argument("--checkpoints", help="folder for checkpoints (default: OUT_checkpoints); about 5 GB")
    a = ap.parse_args()

    import torch
    from datasets import Dataset
    from IndicTransToolkit import IndicProcessor
    from sacrebleu.metrics import BLEU, CHRF
    from transformers import (AutoModelForSeq2SeqLM, AutoTokenizer, EarlyStoppingCallback,
                              Seq2SeqTrainer, Seq2SeqTrainingArguments)

    src_lang, tgt_lang, base = LANG[a.direction]
    probe_rows = []
    if a.probe:
        with open(a.probe, encoding="utf-8") as f:
            probe_rows = [json.loads(line) for line in f]
        random.Random(1).shuffle(probe_rows)
        probe_rows = probe_rows[:a.probe_sentences]
    # probe sentences never go into training, or the check would measure memory
    probe_ids = {r["id"] for r in probe_rows}
    if a.dev:
        dev_rows = load_pairs([a.dev], a.min_rt)[:a.dev_size]
        out_ids = probe_ids | {r["id"] for r in load_pairs([a.dev], 0)}
        train_rows = [r for r in load_pairs(a.pairs, a.min_rt) if r["id"] not in out_ids]
    else:
        train_rows, dev_rows = split(load_pairs(a.pairs, a.min_rt), a.dev_size, probe_ids)
    print(f"{len(train_rows)} training pairs, {len(dev_rows)} held out", flush=True)

    ip = IndicProcessor(inference=False)
    tok = AutoTokenizer.from_pretrained(base, trust_remote_code=True)

    def dataset(rows):
        src, tgt = sides(rows, a.direction)
        d = Dataset.from_dict({
            "src": ip.preprocess_batch(src, src_lang=src_lang, tgt_lang=tgt_lang, is_target=False),
            "tgt": ip.preprocess_batch(tgt, src_lang=tgt_lang, tgt_lang=src_lang, is_target=True)})

        def encode(batch):
            enc = tok(batch["src"], truncation=True, max_length=256)
            with tok.as_target_tokenizer():
                enc["labels"] = tok(batch["tgt"], truncation=True, max_length=256)["input_ids"]
            return enc
        return d.map(encode, batched=True, remove_columns=["src", "tgt"], num_proc=4)

    train_ds, dev_ds = dataset(train_rows), dataset(dev_rows)
    model = AutoModelForSeq2SeqLM.from_pretrained(a.init or base, trust_remote_code=True,
                                                  attn_implementation="eager", dropout=0.1)
    if hasattr(model, "set_label_smoothing"):
        model.set_label_smoothing(0.1)

    args = Seq2SeqTrainingArguments(
        output_dir=a.checkpoints or a.out + "_checkpoints", eval_strategy="steps", save_strategy="steps",
        eval_steps=a.eval_steps, save_steps=a.eval_steps, logging_steps=50, save_total_limit=1,
        load_best_model_at_end=True, metric_for_best_model="eval_loss", greater_is_better=False,
        per_device_train_batch_size=a.batch, per_device_eval_batch_size=a.batch,
        gradient_accumulation_steps=a.accum, learning_rate=a.lr, lr_scheduler_type="linear",
        warmup_steps=min(500, max(1, a.max_steps // 10)) if a.max_steps > 0 else 500,
        num_train_epochs=a.epochs, max_steps=a.max_steps, adam_beta2=0.98, max_grad_norm=1.0,
        fp16=torch.cuda.is_available(), group_by_length=True, report_to="none", save_safetensors=False,
        dataloader_num_workers=2, seed=42)
    trainer = Seq2SeqTrainer(
        model=model, args=args, train_dataset=train_ds, eval_dataset=dev_ds,
        data_collator=Collator(tok, model),
        callbacks=[EarlyStoppingCallback(early_stopping_patience=4)])
    trainer.train()
    trainer.save_model(a.out)
    with open(os.path.join(a.out, "konkani.json"), "w") as f:
        json.dump({"base": base, "init": os.path.basename(os.path.normpath(a.init or base)), "direction": a.direction,
                   "input_form": "norm" if a.direction == "kok-en" else "plain",
                   "pairs": [os.path.basename(p) for p in a.pairs], "train_pairs": len(train_rows)}, f)
    del trainer, model
    torch.cuda.empty_cache()

    # scores: base model vs fine-tuned, on the same held-out pairs, per layer (translit, bt)
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    layers = {}
    for r in dev_rows:
        layers.setdefault(r.get("layer", "pairs"), []).append(r)
    probe = [r["text"] for r in probe_rows]
    scores, examples = {}, {}
    for label, name in (("base", base), ("fine_tuned", a.out)):
        model = Translator(name, device)
        scores[label] = {}
        for layer, rows in sorted(layers.items()):
            sample = rows[:a.eval_sentences]
            if a.direction == "kok-en":
                src = [model.source(r["kok"]) for r in sample]
                refs = [r["en"] for r in sample]
            else:
                src = [r["en"] for r in sample]
                refs = [kannada_to_devanagari(r["kok"]) for r in sample]
            hyp = translate_all(model, src, src_lang, tgt_lang)
            scores[label][layer] = {"chrF++": round(CHRF(word_order=2).corpus_score(hyp, [refs]).score, 1),
                                    "BLEU": round(BLEU().corpus_score(hyp, [refs]).score, 1),
                                    "sentences": len(sample)}
        if probe and a.direction == "kok-en":
            english = translate_all(model, [model.source(t) for t in probe], src_lang, tgt_lang)
            scores[label]["probe_non_english_word_%"] = unknown_rate(english)
            examples[label] = english
        del model
        torch.cuda.empty_cache()
    with open(os.path.join(a.out, "scores.json"), "w") as f:
        json.dump(scores, f, indent=2)
    print(json.dumps(scores, indent=2))
    for i in range(min(20, len(probe)) if examples else 0):
        print(f"\n{probe[i]}\n  base: {examples['base'][i]}\n  fine: {examples['fine_tuned'][i]}")


if __name__ == "__main__":
    main()
