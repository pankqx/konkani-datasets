# konkani-datasets

Code to build a **Kannada-script Konkani–English parallel corpus**, a research project with the Department of Computer Applications and the Konkani department, St Aloysius (Deemed to be University), Mangaluru.

Downloaded and generated data lives in `data/` and is **not committed** (size and copyright). Anyone can rebuild it with the scripts below.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Sources and scripts

| Source | Script | What it holds | Command |
| --- | --- | --- | --- |
| [Amar Konkani](https://amarkonkani.com) (Konkani Institute, St Aloysius) | `scrapers/amarkonkani.py` | 393 PDFs, 161 of them Veez Konkani issues | `list`, then `download` |
| Internet Archive, [Vishwakonkani collection](https://archive.org/details/Vishwakonkani) (scanned by World Konkani Centre) | `scrapers/archive_org.py` | 4,891 books with OCR text; about 45% Kannada script in a 40-book sample | `list`, then `fetch` |
| Raknno (raknno.com) | not yet | Weekly news | Site returned a WordPress error on 2026-12-21 |

```bash
python scrapers/amarkonkani.py list
python scrapers/amarkonkani.py download --only-veez     # about 1.5 GB for all PDFs
python scrapers/archive_org.py list
python scrapers/archive_org.py fetch                    # keeps Kannada-script texts only
```

Both scripts wait a second between requests, resume where they stopped, and record every file in a `manifest.csv`.

## Known text problems

- Veez PDFs mix three kinds of page: old Nudi font encoding (needs Nudi-to-Unicode conversion), clean Unicode, and a garbled text layer (needs OCR).
- Archive.org OCR is usable but noisy; some books have no OCR text at all.

## Next steps

1. Text extraction for Veez PDFs (Nudi conversion, OCR fallback).
2. Cleaning, sentence splitting, dedupe.
3. Konkani-vs-Kannada language detector.
4. Transliteration bridge and machine-drafted English (layers 2 and 3 of the plan).
