# Konkani (Kannada script) – English parallel corpus, v0

The first parallel corpus of **Konkani written in Kannada script** (Mangalorean and Saraswat writing, as used in Karnataka) paired with **English**: 431,853 sentence pairs.

**v0 is machine-made ("silver").** No pair has been checked by a person yet. Every pair says how it was made, so it can be filtered, and later human-checked or human-made pairs (v1) will be added as their own layer.

Made in December 2026 at St Aloysius (Deemed to be University), Mangaluru, from the code in [github.com/pankqx/konkani-datasets](https://github.com/pankqx/konkani-datasets). Authors and contact: *to be filled in before release.*

## Contents

| File | Layer | Pairs | Konkani side | English side |
| --- | --- | --- | --- | --- |
| `pairs/translit.jsonl` | `translit` | 189,789 | Goan Konkani from BPCC (human translations), converted from Devanagari to Kannada script by rule | Human (BPCC) |
| `pairs/bt.jsonl` | `bt` | 242,064 | Real Kannada-script Konkani: 188,358 sentences from 1,648 books and 53,706 from 154 Veez Konkani issues | Machine translation by `kok-en-v1` (below), filtered |

`stats.json` has the counts behind every number here.

### Fields

| Field | In | Meaning |
| --- | --- | --- |
| `id` | all | Stable id: `bpcc:<subset>:<row>`, or the sentence id from the cleaned monolingual corpus |
| `kok`, `en` | all | The pair. `kok` is Unicode Kannada script |
| `layer` | all | `translit` or `bt` |
| `style` | all | `goan` (BPCC words in Kannada letters), `mangalorean` (202,699 bt pairs) or `saraswat` (39,365) |
| `origin` | all | `BPCC/<subset>`, or `archive_org/<item>` / `veez/<issue>` for the source document |
| `split` | all | `dev` (held out when the models below were trained: 1,005 translit, 936 bt) or `train` |
| `kok_devanagari` | translit | The original BPCC Konkani in Devanagari |
| `rt_chrf` | bt | Round-trip score, 0–100: the English translated back to Konkani by the ready-made model and compared with the original, ignoring Goan/Mangalorean spelling differences |
| `mt_model` | bt | The model that wrote the English (`kok-en-v1`) |

## How it was made

1. **Collected**: 1,753 Kannada-script books from the Internet Archive's [Vishwakonkani](https://archive.org/details/Vishwakonkani) collection (scanned by the World Konkani Centre), 161 issues of Veez Konkani from [Amar Konkani](https://amarkonkani.com), and AI4Bharat's [BPCC](https://huggingface.co/datasets/ai4bharat/BPCC) Goan Konkani–English pairs.
2. **Cleaned**: Kannada-language books removed (97); Veez OCRed with Tesseract (its PDF text layers are scrambled); sentences of 4–60 words in clean Kannada script kept and deduplicated: 2.79 million from books, 95,000 from Veez.
3. **translit layer**: BPCC's Devanagari Konkani converted to Kannada script by rule (`pipeline/translit.py`), adding the viramas Kannada-script writing shows inside words (करचो → ಕರ್ಚೊ). The words stay Goan.
4. **bt layer**: 308,150 complete sentences (all of Veez, 150 per book) translated to English twice. The second time used `kok-en-v1`, IndicTrans2 (distilled 200M) fine-tuned on the translit layer. Pairs were dropped when the English left a Konkani word untranslated, was much longer or shorter than the Konkani, repeated itself, or ended in invented runs such as "(1) (2) (3) (3)" (`pipeline/filter_bt.py`).

## Quality

`rt_chrf` is the only quality signal so far, and a weak one: the round trip uses the ready-made English → Konkani model, which writes Goan Konkani. Distribution of the bt layer:

| rt_chrf | Pairs | Impression from reading samples (not yet a human check) |
| --- | --- | --- |
| 35 and up | 51,999 | Mostly right |
| 25–35 | 78,072 | Mixed, often right in substance |
| 15–25 | 88,415 | Mixed |
| under 15 | 23,578 | Often invented English |

Suggested use until the human check gives real numbers: for **English → Konkani** training, the bt pairs with `rt_chrf` ≥ 20 (the Konkani side is real writing, so a weaker English side does less harm); for **Konkani → English**, the translit layer plus bt pairs with `rt_chrf` ≥ 30, or the translit layer alone.

A sample of 100 pairs from the `dev` split is being checked by Konkani speakers from January 2027. The results will be added here.

## Models trained on it

Fine-tuned from IndicTrans2 distilled 200M (`ai4bharat/indictrans2-indic-en-dist-200M`, `-en-indic-dist-200M`). Konkani is fed to the models in Devanagari through `pipeline/translit.py`, so they read and write Kannada script. chrF++ (BLEU in brackets) on the standard test sets, their Goan Konkani converted to Kannada script:

| Model | Trained on | FLORES+ devtest | IN22-Gen | IN22-Conv |
| --- | --- | --- | --- | --- |
| Ready-made, Konkani → English | | 53.8 (28.7) | 52.4 (26.9) | 47.0 (24.8) |
| `kok-en-v1` | translit | **56.7** (31.1) | **55.6** (30.4) | **51.0** (28.3) |
| `kok-en-v2` | translit + bt (rt ≥ 30) | 55.6 (28.3) | 55.0 (29.1) | 50.7 (27.5) |
| Ready-made, English → Konkani | | 36.1 (7.4) | 37.4 (6.8) | 34.8 (4.0) |
| `en-kok-v1` | translit + bt (rt ≥ 20) | **42.2** (11.6) | **44.9** (17.5) | **38.1** (10.5) |

- The ready-made Konkani → English model scores 57.1, 55.6 and 50.5 when given the original Devanagari, so `kok-en-v1` on Kannada script is as good as the ready-made model on Devanagari.
- Training Konkani → English on its own translations (`kok-en-v2`) did not help.
- Much of `en-kok-v1`'s gain is Kannada-script spelling. When spelling differences are ignored, it is level with the ready-made model on these Goan test sets (41.0, 43.3, 37.7 against 39.6, 41.4, 39.5). On the held-out bt pairs, whose Konkani is real Mangalorean writing, its chrF++ rises from 17.9 to 26.9.

## Known limitations

- The translit layer is Goan Konkani in Kannada letters, not Mangalorean Konkani: vocabulary and grammar differ.
- The bt English is machine output. Many pairs are wrong, some badly, including at high `rt_chrf`.
- The Konkani side of bt comes from OCR and keeps some OCR errors and stray Latin letters.
- The test sets are Goan Konkani. There is no Mangalorean test set with human English yet.

## Sources and rights

- BPCC: AI4Bharat; see its dataset page for its terms.
- Books: Internet Archive, Vishwakonkani collection (World Konkani Centre). Veez Konkani: published on Amar Konkani (Konkani Institute, St Aloysius).
- The bt layer holds single sentences from these works in shuffled order, with a pointer to the source document. The rights to release it publicly are to be confirmed by the project leads before release; rights holders may ask for their works to be removed.
