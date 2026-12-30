"""Pick the Mangalorean pairs from bt.jsonl for English -> Konkani training.

    python pipeline/select_mangalorean.py bt.jsonl --out data/corpus/mangalorean

bt.jsonl's "style" is a label for a whole book or Veez issue, made from its share of
virama-final words. It misses some Saraswat/GSB writing: books that mix both, GSB books that
write a few viramas, and the GSB pages inside Veez. So each sentence is also scored by its
own words, and dropped when it reads as Saraswat.

The score is naive Bayes on the words and word endings that tell the two apart (ಆಸ್ಸ / ಆಸಾ,
-ಾಂತು / -ಾಂತ್), learned from the clearest books of each kind in the same file. Final viramas
are ignored: OCR loses many of them in Mangalorean books. One short sentence says little, so
its score is averaged with its neighbours in the same book or issue.

Merel's first notes from the review site pointed at a second problem: Mangalorean sentences that
don't sound right because of scanning mistakes (ಡೆಡಿಚ್ಮಾ). So a training sentence is also dropped
when more than a fifth of its words appear in no other book or issue (--max-rare). That loses
some rare names and words too, and misses mistakes that happen often.

Writes three files to --out, which never share a sentence:
  train.jsonl  the pairs to train on. The sentences the volunteers review are left out
               (pipeline/review_ids.txt, hashed ids), so that corrected ones are a fair test.
  dev.jsonl    0.5%, to choose the best checkpoint while training.
  test.jsonl   the pairs train.py held out of en-kok-v1 (md5(id) % 200 == 0, round-trip score
               20 or more), so old and new models can be compared on sentences neither has
               seen. Includes review sentences. The English is still machine-made here; the
               volunteers' corrections (volunteer_test.py) make a better test.

--drop leaves whole sources out of training, for the ones the volunteers find weak: a book or
issue ("archive_org/pintra0000amar") or a prefix ("veez/").
"""
import argparse
import hashlib
import json
import math
import os
import re
import statistics
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
WORD = re.compile(r"[\u0C80-\u0CFF\u200C\u200D]+")
LATIN = re.compile(r"[A-Za-z]")
VIRAMA = "\u0CCD"
JOINERS = "\u200C\u200D"
NEIGHBOURS = 3      # sentences on each side, by position in the book or issue
CLEAR_VIRAMA = 0.4  # a clearly Mangalorean book: this share of its words end in a virama


def tokens(text):
    return [w.strip(JOINERS) for w in WORD.findall(text)]


def features(text):
    for w in tokens(text):
        w = w.rstrip(VIRAMA).replace("\u200C", "").replace("\u200D", "")
        if len(w) >= 2:
            yield w
            yield "-" + w[-3:]


def virama_share(rows):
    return statistics.mean(sum(w.endswith(VIRAMA) for w in tokens(r["kok"])) / max(1, len(tokens(r["kok"])))
                           for r in rows)


def learn(docs):
    """Log-odds (Saraswat over Mangalorean) of each word and ending, from the clear books."""
    count = {"saraswat": Counter(), "mangalorean": Counter()}
    for rows in docs.values():
        style = rows[0]["style"]
        if style == "saraswat" or virama_share(rows) >= CLEAR_VIRAMA:
            for r in rows:
                count[style].update(features(r["kok"]))
    vocab = {f for c in count.values() for f in c if count["saraswat"][f] + count["mangalorean"][f] >= 5}
    total = {s: sum(c[f] for f in vocab) + len(vocab) for s, c in count.items()}
    return {f: math.log((count["saraswat"][f] + 1) / total["saraswat"])
            - math.log((count["mangalorean"][f] + 1) / total["mangalorean"]) for f in vocab}


def sentence_scores(rows, odds):
    """Mean log-odds per known word or ending, over each sentence and its neighbours."""
    rows = sorted(rows, key=lambda r: int(r["id"].rsplit(":", 1)[1]))
    place = [int(r["id"].rsplit(":", 1)[1]) for r in rows]
    own = [[odds[f] for f in features(r["kok"]) if f in odds] for r in rows]
    out = {}
    for i, r in enumerate(rows):
        near = [own[j] for j in range(max(0, i - NEIGHBOURS), min(len(rows), i + NEIGHBOURS + 1))
                if j != i and abs(place[j] - place[i]) <= 4 * NEIGHBOURS]
        mine = sum(own[i]) / max(1, len(own[i]))
        around = [x for o in near for x in o]
        out[r["id"]] = (mine + sum(around) / len(around)) / 2 if around else mine
    return out


def plain(word):
    return word.replace("\u200C", "").replace("\u200D", "")


def rare_share(rows):
    """For each sentence, the share of its words found in no other Mangalorean book or issue."""
    seen = defaultdict(set)
    for r in rows:
        if r["style"] == "mangalorean":
            for w in tokens(r["kok"]):
                seen[plain(w)].add(r["origin"])
    return {r["id"]: statistics.mean(len(seen[plain(w)]) <= 1 for w in tokens(r["kok"]) or [""]) for r in rows}


def part(row_id):
    return int(hashlib.md5(row_id.encode()).hexdigest(), 16) % 200


def hashed(row_id):
    return hashlib.md5(row_id.encode()).hexdigest()[:12]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bt")
    ap.add_argument("--out", required=True, help="folder for train.jsonl, dev.jsonl, test.jsonl")
    ap.add_argument("--min-rt", type=float, default=20, help="lowest round-trip score of a pair")
    ap.add_argument("--max-rare", type=float, default=0.2, help="largest share of words found in one source only")
    ap.add_argument("--review-ids", default=os.path.join(HERE, "review_ids.txt"))
    ap.add_argument("--drop", nargs="*", default=[], help="sources to leave out (origin or its beginning)")
    a = ap.parse_args()

    with open(a.review_ids) as f:
        review = set(f.read().split())
    with open(a.bt, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    docs = defaultdict(list)
    for r in rows:
        docs[r["origin"]].append(r)
    odds = learn(docs)
    score = {}
    for d in docs.values():
        score.update(sentence_scores(d, odds))

    rare = rare_share(rows)
    stats = Counter()
    files = {"train": [], "dev": [], "test": [], "dropped_saraswat": []}
    for r in rows:
        if r["style"] != "mangalorean":
            why = "labelled_saraswat"
        elif score[r["id"]] > 0:
            why = "reads_as_saraswat"
            files["dropped_saraswat"].append(r)
        elif LATIN.search(r["kok"]):
            why = "latin_letters"  # nearly always scanning debris ("ಹೆರಾಂ TE ಕಾಮಾಗಾರಾಂಚಾ")
        elif r["rt_chrf"] < a.min_rt:
            why = "low_round_trip"
        elif part(r["id"]) == 0:
            why = "test"
        elif hashed(r["id"]) in review:
            why = "volunteers_review_it"
        elif any(r["origin"].startswith(d) for d in a.drop):
            why = "dropped_source"
        elif rare[r["id"]] > a.max_rare:
            why = "rare_words"
        else:
            why = "dev" if part(r["id"]) == 1 else "train"
        stats[why] += 1
        if why in files:
            files[why].append(r)
    os.makedirs(a.out, exist_ok=True)
    for name, kept in files.items():
        with open(os.path.join(a.out, f"{name}.jsonl"), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in kept)
    for source, n in Counter(r["origin"].split("/")[0] for r in files["train"]).items():
        stats[f"train_{source}"] = n
    print(json.dumps(dict(stats), indent=2))


if __name__ == "__main__":
    main()
