# konkani-datasets

Building the first open **Kannada-script (Mangalorean) Konkani ↔ English parallel corpus**, and a translation model trained on it.

A research project with the Department of Computer Applications (PG) and the Konkani department, St Aloysius (Deemed to be University), Mangaluru, from the synopsis *Machine Translation and Text Summarization for Konkani Language* (Renita Caroline Menezes, supervised by Dr Jeevan L J Pinto).

## Why

Almost all existing Konkani language data is Goan Konkani in Devanagari or Roman script (see [docs/existing_datasets.md](docs/existing_datasets.md)). Mangalorean Konkani, written in Kannada script by newspapers such as Veez and Raknno, has no public parallel corpus and no translation model.

## Status (2026-12-24)

| Step | Dates | Status |
| --- | --- | --- |
| 1. Collect | Dec 21–24 | Done: 1,731 Kannada-script books (of 4,891 checked) from archive.org, 393 Amar Konkani PDFs (161 Veez issues), 37 Hugging Face and Kaggle datasets |
| 2. Check a sample | Dec 25 | In progress: how much is real Konkani (not Kannada language) and how readable the OCR is |
| 3. Clean | Dec 26–29 | Planned: Veez font conversion and OCR, Konkani-vs-Kannada filter, sentence splitting, dedupe |
| 4. Pair with English, early v0 | Dec 30–Jan 1 | Planned: transliteration bridge, machine English, quality filtering |
| 5. Train | Jan 2–5 | Planned: fine-tune IndicTrans2 (distilled 200M, both directions) on Kaggle; human check of 100 pairs |
| 6. Evaluate and hand off | Jan 6–8 | Planned: scores, dataset card, report, handoff guide |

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
python scrapers/archive_org.py list                   # run once: it resets fetch progress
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

## Known text problems

- Veez PDFs mix three kinds of page: old Nudi font encoding (needs conversion to Unicode), clean Unicode, and a garbled text layer (needs OCR).
- Archive.org OCR is usable but noisy; some books have no OCR text.
- Raknno's website (raknno.com) returned errors in December 2026, so it is not scraped yet.

## Repository layout

```
scrapers/   download scripts and the external dataset catalogue
analysis/   data checks (Konkani vs Kannada, OCR quality)
docs/       summaries, such as existing_datasets.md
data/       downloaded and generated data (not in git)
```
