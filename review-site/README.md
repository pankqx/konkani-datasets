# Volunteer review site

A small website where Konkani speakers check the corpus, one sentence at a time.
Volunteers rate each machine translation (Correct, Small mistakes, Big mistakes, Wrong),
or answer about the Konkani itself: "Konkani, but not Mangalorean" (`r: "notmlr"`; its
optional box holds a Mangalorean version in `kok`) or "The Konkani is bad" (`r: "kbad"`,
`bad: true`). They can correct the English or the Konkani, and their
answers are stored privately on Vercel.

## What volunteers see

- `/` asks for a name, then gives the volunteer a set of 40 sentences.
- Each sentence: the Konkani, the computer's English, four answers, and optional boxes to
  correct the English, flag or correct the Konkani, and add a note.
- About five sentences per set are spelling checks of the `translit` layer (BPCC converted
  to Kannada script): "Reads fine / Some spellings look odd / Hard to read".
- `/guide` explains the four answers with one worked example.
- Answers are kept in the browser and sent every 8 sentences, at the end of a set, and
  when the page is closed. Typing the same name on another phone continues the same set.

## Sets

`pipeline/make_review_sets.py` picks the sentences and writes `public/data/`:

- 40 sets of 40: 31 back-translated pairs (rt chrF <15: 5, 15–20: 5, 20–25: 6, 25–35: 9,
  35+: 6), 5 spelling checks, and 4 shared sentences that are in every set, to measure how
  much reviewers agree.
- Every set has the same mix, so any finished sets are a fair sample of the corpus.
- No picked pair was used to train `kok-en-v1` or `en-kok-v1` (rt ≥ 20 pairs come from the
  held-out dev split; pairs below 20 were never trained on), so corrected pairs can serve
  as a Mangalorean test set.
- `sample_key.json` (not served) records each sentence's layer, split, band and round-trip
  score, for analysis. The site never shows the scores.
- `lib/sources.js` (server only, made from `sample_key.json`) maps each sentence to its
  source group: Mangalorean books, GSB/Saraswat books, Veez, or Goan (BPCC). Only the
  coordinator's download and results table use it; the book labels come from the
  dialect classifier in `pipeline/clean.py`.

```bash
python pipeline/make_review_sets.py release/konkani-kn-en-v0 --out review-site
python pipeline/review_sources.py review-site
```

If you change the number of sets, also change `SETS` in `lib/common.js`.

## Who gets which set

`api/claim.js` gives a volunteer their own unfinished set if they have one; otherwise the
set the fewest people are working on (finished, or active in the last 48 hours). When all
40 sets have someone, sets go out a second time. A link like `/?set=7` hands out a
particular set.

## Coordinator page

`/coordinator#key=<COORD_KEY>` shows the invite link with a WhatsApp button, progress per
set and per volunteer, a results table by source (share of good English, not Mangalorean
and bad Konkani), and downloads every answer as CSV (one row per answer, with the sentence
shown and its source, book or issue, dialect label, split and round-trip band) or raw JSON. The key is the `COORD_KEY` environment variable on Vercel.

## Storage and limits

Answers go to a private Vercel Blob store, one file per volunteer per set
(`r/sNN/<name-id>.json`) plus a marker when a set is finished. The Hobby plan allows 2,000
writes and lists a month and pauses Blob for 30 days if that is exceeded, so the page sends
in batches: about 7 writes per finished set. 100 finished sets use about 700. Every
coordinator page refresh, results view and download uses one more.

## Running it locally

```bash
cd review-site
npm install
REVIEW_STORE_DIR=/tmp/review-store COORD_KEY=test node tools/dev-server.js 8080
```

With `REVIEW_STORE_DIR` set, answers are written to that folder instead of Vercel Blob.

## Vercel project settings

Root directory `review-site`, no framework, output directory `public` (also in
`vercel.json`), a private Blob store connected to the project, and `COORD_KEY` set as a
sensitive environment variable. The project skips builds when nothing under
`review-site/` changed.
