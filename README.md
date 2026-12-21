# konkani-datasets

Code to build a **Kannada-script Konkani–English parallel corpus**, a research project with the Department of Computer Applications and the Konkani department, St Aloysius (Deemed to be University), Mangaluru.

Downloaded and generated data lives in `data/` and is **not committed** (size and copyright). Anyone can rebuild it with the scripts below.

## Setup (Ubuntu)

```bash
sudo apt install -y git python3 python3-venv python3-pip
git clone https://github.com/pankqx/konkani-datasets.git
cd konkani-datasets
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Sources and scripts

| Source | Script | What it holds | Output |
| --- | --- | --- | --- |
| [Amar Konkani](https://amarkonkani.com) (Konkani Institute, St Aloysius) | `scrapers/amarkonkani.py` | 393 PDFs, 161 of them Veez Konkani issues (about 10 MB each) | `data/amarkonkani/` |
| Internet Archive, [Vishwakonkani collection](https://archive.org/details/Vishwakonkani) (scanned by World Konkani Centre) | `scrapers/archive_org.py` | 4,891 books with OCR text; about 45% Kannada script in a 40-book sample | `data/archive_org/` |
| Hugging Face and Kaggle: 37 existing Konkani text datasets, listed in `scrapers/external_catalog.json` | `scrapers/external_datasets.py` | Parallel sets, benchmarks, monolingual corpora, transliteration data | `data/external/` |
| Raknno (raknno.com) | not yet | Weekly news | Site returned a WordPress error on 2026-12-21 |

```bash
python scrapers/amarkonkani.py list
python scrapers/amarkonkani.py download --only-veez   # about 1.6 GB; drop --only-veez for all 393 PDFs (about 3 GB)
python scrapers/archive_org.py list
python scrapers/archive_org.py fetch                  # 3-4 hours; keeps Kannada-script texts only
python scrapers/external_datasets.py download         # Hugging Face + Kaggle
```

Add `--limit 5` to a `download` or `fetch` to test first. Every script waits between requests, can be stopped with Ctrl+C and rerun to resume, and records what it got in a manifest or catalogue CSV.

### Gated Hugging Face datasets

Five sets need you to accept their terms: `ai4bharat/BPCC`, `ai4bharat/IN22-Gen`, `ai4bharat/IN22-Conv`, `openlanguagedata/flores_plus` and `facebook/bouquet`. Log in to Hugging Face, open each dataset page and accept, create a read token at https://huggingface.co/settings/tokens, then:

```bash
export HF_TOKEN=hf_your_token_here
python scrapers/external_datasets.py download
```

`data/external/catalog.csv` (summary in [docs/existing_datasets.md](docs/existing_datasets.md)) lists every dataset with its licence, size, status and share of Kannada, Devanagari and Latin script.

## Known text problems

- Veez PDFs mix three kinds of page: old Nudi font encoding (needs Nudi-to-Unicode conversion), clean Unicode, and a garbled text layer (needs OCR).
- Archive.org OCR is usable but noisy; some books have no OCR text at all.
- Almost all existing Hugging Face and Kaggle Konkani data is Goan Konkani in Devanagari or Roman script.

## Next steps

1. Text extraction for Veez PDFs (Nudi conversion, OCR fallback).
2. Cleaning, sentence splitting, dedupe.
3. Konkani-vs-Kannada language detector.
4. Transliteration bridge and machine-drafted English (layers 2 and 3 of the plan).
