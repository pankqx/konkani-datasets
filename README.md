# konkani-datasets

Building the first open **Kannada-script (Mangalorean) Konkani ↔ English parallel corpus**, and a translation model trained on it.

A research project with the Department of Computer Applications (PG) and the Konkani department, St Aloysius (Deemed to be University), Mangaluru, from the synopsis *Machine Translation and Text Summarization for Konkani Language* (Renita Caroline Menezes, supervised by Dr Jeevan L J Pinto).

## Why

Almost all existing Konkani language data is Goan Konkani in Devanagari or Roman script (see [docs/existing_datasets.md](docs/existing_datasets.md)). Mangalorean Konkani, written in Kannada script by newspapers such as Veez and Raknno, has no public parallel corpus and no translation model.

## Status (2026-12-28)

| Step | Dates | Status |
| --- | --- | --- |
| 1. Collect | Dec 21–24 | Done: 1,753 Kannada-script books from archive.org, 393 Amar Konkani PDFs (161 Veez issues), 37 Hugging Face and Kaggle datasets |
| 2. Check a sample | Dec 24 | Done: 49 of 50 sampled books are Konkani with clean OCR; Veez text layers are unreadable, so Veez is OCRed |
| 3. Clean | Dec 24–25 | Done: 2.79 million clean sentences from 1,648 Konkani books (97 Kannada-language books dropped) and 95,000 from 157 Veez issues |
| 4. Pair with English, v0 | Dec 24–28 | Done: corpus v0, 431,853 machine-made pairs (189,789 `translit`, 242,064 `bt`), see [docs/corpus_v0_card.md](docs/corpus_v0_card.md) |
| 5. Train | Dec 26–28 | Done: Konkani → English `kok-en-v1` and English → Konkani `en-kok-v1` (scores in the card); human check of 100 pairs from Jan 2 |
| 6. Check and hand off | Jan 2–8 | Planned: human check of 100 pairs (Merel), report for Dr Pinto, handoff guide for Renita |

Full plan: <https://claude.ai/artifact/4PMga8nbtSj9tMHUezrKU1>

## How the corpus is made

Every sentence pair is tagged with how it was made, so machine output is never mistaken for human work.

| Tag | How | Variety |
| --- | --- | --- |
| `found` | Text that already exists in both languages, matched sentence by sentence | Mangalorean |
| `translit` | Existing Goan Konkani–English pairs (BPCC) with the Konkani converted from Devanagari to Kannada script by rule | Goan |
| `bt` | Kannada-script Konkani sentences from Veez and books, given machine English, then quality-filtered | Mangalorean |
| `human` | Konkani speakers correct machine drafts or translate from scratch (later stage) | Mangalorean |

**Corpus v0** (target Jan 8) is machine-made: `found`, `translit` and `bt` pairs. A human-corrected v1 follows when translators are available.

## Setup (Ubuntu)

```bash
sudo apt install -y git python3 python3-venv python3-pip
git clone https://github.com/pankqx/konkani-datasets.git
cd konkani-datasets
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Each new terminal: `cd konkani-datasets && source .venv/bin/activate`.

## Collecting the raw data

| Source | Script | What it holds | Output |
| --- | --- | --- | --- |
| [Amar Konkani](https://amarkonkani.com) (Konkani Institute, St Aloysius) | `scrapers/amarkonkani.py` | 393 PDFs, 161 of them Veez Konkani issues (about 10 MB each) | `data/amarkonkani/` |
| Internet Archive, [Vishwakonkani collection](https://archive.org/details/Vishwakonkani) (scanned by World Konkani Centre) | `scrapers/archive_org.py` | 4,891 books with OCR text; 1,731 in Kannada script | `data/archive_org/` |
| Hugging Face and Kaggle: 37 Konkani text datasets in `scrapers/external_catalog.json` | `scrapers/external_datasets.py` | Parallel sets, benchmarks, monolingual corpora, transliteration data | `data/external/` |

```bash
python scrapers/amarkonkani.py list
python scrapers/amarkonkani.py download --only-veez   # about 1.6 GB; drop --only-veez for all 393 PDFs
python scrapers/archive_org.py list                   # safe to rerun: keeps what fetch already checked
python scrapers/archive_org.py fetch                  # several hours; keeps Kannada-script texts only
python scrapers/external_datasets.py download         # Hugging Face + Kaggle
```

Add `--limit 5` to a `download` or `fetch` to test first. Every script pauses between requests, can be stopped with Ctrl+C and rerun to resume, and records what it got in a manifest or catalogue CSV. `data/` is never committed (size and copyright).

### Gated Hugging Face datasets

`ai4bharat/BPCC`, `ai4bharat/IN22-Gen`, `ai4bharat/IN22-Conv`, `openlanguagedata/flores_plus`, `facebook/bouquet` and `uonlp/CulturaX` need their terms accepted on the dataset page while logged in. Then create a read token at <https://huggingface.co/settings/tokens> and type it only into your terminal:

```bash
export HF_TOKEN=hf_your_token_here
python scrapers/external_datasets.py download
```

## Checking the data

```bash
python analysis/sample_check.py --books 50 --veez 10
```

Samples books and Veez issues and writes `data/reports/sample_check.csv` (Konkani or Kannada verdict, OCR quality) and `data/reports/sample_lines.txt` (random lines to eyeball). Konkani and the Kannada language share one script, so `analysis/konkani_check.py` separates them by word endings (Konkani words often end in ್) and frequent function words.

## Cleaning

```bash
sudo apt install -y tesseract-ocr tesseract-ocr-kan   # once, for Veez OCR
python pipeline/ocr_veez.py                           # OCR every Veez issue; hours, resumable
python pipeline/clean.py archive_org                  # books -> data/corpus/mono/archive_org.jsonl
python pipeline/clean.py veez                         # Veez -> data/corpus/mono/veez.jsonl
```

`clean.py` drops documents that are Kannada language rather than Konkani, splits the rest into sentences, keeps sentences of 4 to 60 words that are clean Kannada script, and removes duplicates across sources. Each line is `{"id", "text", "source", "doc", "style", "complete"}`: `style` is `mangalorean` or `saraswat` (GSB), and `complete` marks sentences that end with sentence punctuation, which are the ones sent to translation. A summary of what was dropped and why is written next to it as `<source>_stats.json`.

`pipeline/translit.py` converts Kannada-script Konkani to Devanagari and back without loss, so that translation models trained on Goan Konkani (Devanagari) can be used.

## Pairing with English

```bash
python pipeline/bpcc_to_kannada.py                     # BPCC Goan pairs -> data/corpus/pairs/translit.jsonl
python pipeline/select_for_mt.py                       # pick ~300,000 sentences -> data/corpus/mono/mt_v0.jsonl
python notebooks/build_kaggle_notebook.py              # rebuild the notebook after changing pipeline/
# upload mt_v0.jsonl to Kaggle and run notebooks/kaggle_translate.ipynb (steps inside),
# then download bt_raw.jsonl into data/corpus/pairs/
python pipeline/filter_bt.py data/corpus/pairs/bt_raw.jsonl --min-chrf 0   # -> data/corpus/pairs/bt.jsonl (keeps rt_chrf for training to use)
```

- `bpcc_to_kannada.py` converts BPCC's Goan Konkani (Devanagari) to Kannada script, adding the viramas that Mangalorean writing shows inside words (करचो → ಕರ್ಚೊ). The words stay Goan, so these pairs are tagged `layer: translit`, `style: goan`.
- `select_for_mt.py` picks what to translate first: every Veez sentence plus up to 150 per book (complete sentences of 5 to 40 words), so the first run fits free Kaggle GPU time.
- `translate.py` (run through the notebook) translates the clean Konkani sentences to English with IndicTrans2, translates the English back, and scores how close the round trip comes (`rt_chrf`, 0 to 100, ignoring Goan vs Mangalorean spelling). The two IndicTrans2 models are gated: accept their terms on Hugging Face first.
- `filter_bt.py` keeps pairs with a good round-trip score and plain, non-repeating English, tagged `layer: bt`. It also drops pairs where the English contains a Konkani word left untranslated (the ready-made model writes ಉಪ್ರಾಂತ್, "after", as "Uprant" and reads ಪುಣ್, "but", as the city Pune).

First run (Dec 25, ready-made model, 7 hours on Kaggle T4 x2): 308,150 sentences translated; 67,250 pairs kept at round-trip chrF 30 or more. Their English is often wrong, so they serve English → Konkani training (where the Konkani side, real writing, is the target) better than Konkani → English.

Second run (Dec 27, with the fine-tuned `kok-en-v1`): half as many sentences with a Konkani word left untranslated (34,692 instead of 66,545), 242,064 pairs pass the content checks (201,741 before) and 85,635 also pass round-trip chrF 30 (67,250 before). Sentences with OCR debris still get invented English; the round-trip score catches most of them, and invented tails such as "(1) (2) (3) (3)" are dropped by rule.

## Training

```bash
# on Kaggle: notebooks/kaggle_train.ipynb (steps inside), with translit.jsonl and mt_v0.jsonl as inputs
python pipeline/train.py --direction kok-en --pairs data/corpus/pairs/translit.jsonl --out models/kok-en-v1
python pipeline/train.py --direction en-kok --pairs data/corpus/pairs/translit.jsonl data/corpus/pairs/bt.jsonl --min-rt 20 --out models/en-kok-v1
```

`train.py` fine-tunes the whole distilled 200M IndicTrans2 model, holds out 0.5% of the pairs, and writes `scores.json` (chrF++ and BLEU against the held-out pairs, for the ready-made and the fine-tuned model, plus how often each leaves non-English words in its English for real Mangalorean sentences). Konkani source text is fed as Devanagari with long and short i/u merged (`translit.for_model`), because Mangalorean spelling marks vowel length unevenly.

Round 1 (Dec 26): Konkani → English on the BPCC pairs only (`kok-en-v1`): BLEU 36.8 → 47.0 and chrF++ 60.8 → 67.9 on held-out BPCC pairs, and 46% instead of 58% of probe sentences with a non-English word (names included).

Round 2 (the same notebook, with the translation notebook's output added as an input): filters the second run's translations, then trains English → Konkani (`en-kok-v1`, machine pairs with round-trip chrF ≥ 20) and Konkani → English (`kok-en-v2`, ≥ 30) at the same time, one per GPU.

Mangalorean only (`notebooks/kaggle_mangalorean.ipynb`, steps inside; its one input is the round 2 notebook's output): volunteers found the mixed data often doesn't read as Mangalorean, so English → Konkani is trained again without the Goan and Saraswat/GSB pairs. Two models, one per GPU: `en-kok-mlr-v1` from the ready-made model, `en-kok-mlr-v2` going on from `en-kok-v1`. Konkani → English keeps the Goan pairs, its only large set with human English.

```bash
python pipeline/select_mangalorean.py data/corpus/pairs/bt.jsonl --out data/corpus/mangalorean   # train, dev, test
python pipeline/train.py --direction en-kok --pairs data/corpus/mangalorean/train.jsonl \
    --dev data/corpus/mangalorean/dev.jsonl --epochs 4 --out models/en-kok-mlr-v1
python pipeline/volunteer_test.py konkani-check-answers-DATE.csv --bt data/corpus/pairs/bt.jsonl --out data/corpus/test/volunteers.jsonl
python pipeline/evaluate.py data/corpus/test/volunteers.jsonl data/corpus/mangalorean/test.jsonl \
    --en-kok ai4bharat/indictrans2-en-indic-dist-200M models/en-kok-v1 models/en-kok-mlr-v1 models/en-kok-mlr-v2 --out mangalorean_scores.json
```

- `select_mangalorean.py` also scores every sentence by its own words, because the style label covers a whole book: of 202,699 pairs labelled Mangalorean, 7,540 read as Saraswat (GSB pages in Veez, mixed books) and are dropped. It also drops 20,066 sentences where more than a fifth of the words appear in no other book or issue, mostly scanning mistakes. 112,530 pairs are left for training. It leaves out every sentence on the review site (`review_ids.txt`). `--drop` leaves out sources the volunteers find weak.
- `volunteer_test.py` turns the review site's CSV into a test set of Mangalorean sentences checked by people, the fair way to compare old and new models.

### Test sets

```bash
python pipeline/benchmarks.py        # IN22-Gen, IN22-Conv, FLORES+ devtest -> data/corpus/test/ (needs HF_TOKEN)
python pipeline/evaluate.py data/corpus/test/*.jsonl --out bench_scores.json \
    --kok-en ai4bharat/indictrans2-indic-en-dist-200M models/kok-en-v2 \
    --en-kok ai4bharat/indictrans2-en-indic-dist-200M models/en-kok-v1
```

`benchmarks.py` converts the Goan Devanagari side of the standard Konkani test sets to Kannada script, so scores can be set beside published IndicTrans2 numbers. These sets are Goan Konkani, so they cannot show how well a model handles Mangalorean words; the `bt` rows of `scores.json` and the human check do that. `evaluate.py` scores every model on every set (the ready-made Konkani → English model also on the original Devanagari, to show what the script conversion costs) and can write every translation for reading.

## Corpus v0

```bash
python pipeline/package_v0.py data/corpus/pairs/translit.jsonl data/corpus/pairs/bt.jsonl   # -> release/konkani-kn-en-v0/
```

`bt.jsonl` here is the one the round 2 training notebook writes (second translation run, `filter_bt.py --min-chrf 0`). The release folder holds both layers with a `split` field (`dev` marks the pairs held out in training), `stats.json`, and the dataset card [docs/corpus_v0_card.md](docs/corpus_v0_card.md) as its README.

## Human check

Volunteers check pairs on a small website in `review-site/` (hosted on Vercel): one sentence at a time, a rating from Correct to Wrong, and optional corrections. `pipeline/make_review_sets.py` builds 40 sets of 40 sentences from corpus v0, none of them used in training. See [review-site/README.md](review-site/README.md).

## Known text problems

- Veez PDF text layers are scrambled (some pages use the old Nudi font encoding, others a garbled layer), so `ocr_veez.py` reads every page with Tesseract's Kannada model instead.
- Archive.org OCR is usable but noisy; some books have no OCR text.
- Raknno's website (raknno.com) returned errors in December 2026, so it is not scraped yet.

## Repository layout

```
scrapers/   download scripts and the external dataset catalogue
analysis/   data checks (Konkani vs Kannada, OCR quality)
pipeline/   OCR, cleaning, Kannada <-> Devanagari conversion, BPCC conversion, translation, filtering, training, test sets, scoring
notebooks/  Kaggle notebooks for translation and training (built from pipeline/ by build_kaggle_notebook.py)
docs/       summaries and the corpus v0 dataset card
review-site/ website where volunteers rate and correct pairs (Vercel)
data/       downloaded and generated data (not in git)
```
