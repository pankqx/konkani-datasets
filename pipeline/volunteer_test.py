"""Turn the volunteers' answers into a test set of Mangalorean pairs checked by people.

    python pipeline/volunteer_test.py konkani-check-answers-2027-01-04.csv --bt bt.jsonl --out volunteers.jsonl

The CSV comes from the review site's coordinator page ("Download answers"). A sentence is used
when a volunteer left both sides right:
  Konkani: corrected by the volunteer, or shown without being marked as having a mistake;
  English: corrected by the volunteer, or shown and rated Correct.
Any answer that says the Konkani itself is wrong (bad, or not Mangalorean) counts only with a
corrected Konkani sentence. Spelling checks (Goan sentences) and Saraswat books are left out.
When several volunteers answered the same sentence, the latest usable answer counts.

Each line: {"id", "kok", "en", "origin", "volunteer"}, for evaluate.py. Also prints, per source,
how the volunteers rated it.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict

CORRECT = "4"


def usable(row):
    """The checked (konkani, english) of an answer, or None."""
    kok, en = row["corrected_konkani"].strip(), row["corrected_english"].strip()
    rated = row["rating"] in ("1", "2", "3", "4")  # anything else: skipped, or the Konkani is wrong
    if not kok:
        if not rated or row["konkani_has_mistake"].strip():
            return None
        kok = row["konkani_shown"].strip()
    if not en:
        if row["rating"] != CORRECT:
            return None
        en = row["english_shown"].strip()
    # the site puts ' before a text starting with = + or @, for spreadsheet programs
    return tuple(t[1:] if t[:2] in ("'=", "'+", "'@") else t for t in (kok, en))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("answers", nargs="+", help="csv files from the coordinator page")
    ap.add_argument("--bt", required=True, help="bt.jsonl, for the style and source of each sentence")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    answers = []
    for path in a.answers:
        with open(path, encoding="utf-8-sig", newline="") as f:
            answers += [r for r in csv.DictReader(f) if r["check"] == "translation"]
    wanted = {r["item_id"] for r in answers}
    info = {}
    with open(a.bt, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["id"] in wanted:
                info[r["id"]] = r

    test, ratings = {}, defaultdict(Counter)
    for r in sorted(answers, key=lambda r: r["answered_at"]):
        source = info.get(r["item_id"])
        if not source or source["style"] != "mangalorean":
            continue
        ratings[source["origin"].split("/")[0]][r["rating_text"] or r["rating"]] += 1
        pair = usable(r)
        if pair:
            test[r["item_id"]] = {"id": r["item_id"], "kok": pair[0], "en": pair[1],
                                  "origin": source["origin"], "volunteer": r["volunteer"]}
    with open(a.out, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in test.values())
    for source, c in ratings.items():
        print(source, dict(c.most_common()))
    print(f"{len(answers)} translation answers -> {len(test)} checked Mangalorean pairs in {a.out}")


if __name__ == "__main__":
    main()
