"""Pick the sentences for the volunteer review site and split them into sets.

Every set has the same mix, so any finished sets form a fair sample:
  4 shared sentences (the same in every set, to measure agreement between reviewers)
  31 back-translated pairs: rt chrF <15: 5, 15-20: 5, 20-25: 6, 25-35: 9, 35+: 6
  5 spelling checks from the translit layer (BPCC converted to Kannada script)

None of the picked pairs was used to train kok-en-v1 or en-kok-v1: bt pairs with rt
chrF >= 20 come from the held-out dev split, and pairs below 20 were never trained on.

    python pipeline/make_review_sets.py release/konkani-kn-en-v0 --out review-site
"""
import argparse
import json
import random
from pathlib import Path

BANDS = [("<15", 0, 15, 5, "train"), ("15-20", 15, 20, 5, "train"),
         ("20-25", 20, 25, 6, "dev"), ("25-35", 25, 35, 9, "dev"), ("35+", 35, 999, 6, "dev")]
SHARED = ["<15", "20-25", "25-35", "35+"]
SPELLING_PER_SET = 5
MIN_WORDS, MAX_WORDS = 3, 30


def band_of(rt):
    for name, lo, hi, _, _ in BANDS:
        if lo <= rt < hi:
            return name


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def reviewable(row):
    n = len(row["kok"].split())
    return MIN_WORDS <= n <= MAX_WORDS and row["en"].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("release", type=Path)
    ap.add_argument("--out", type=Path, default=Path("review-site"))
    ap.add_argument("--sets", type=int, default=40)
    ap.add_argument("--seed", type=int, default=2028)
    args = ap.parse_args()
    rng = random.Random(args.seed)

    bt = [r for r in load(args.release / "pairs" / "bt.jsonl") if reviewable(r)]
    tl = [r for r in load(args.release / "pairs" / "translit.jsonl")
          if r["split"] == "dev" and reviewable(r)]

    seen = set()
    pools = {}
    for name, _, _, _, split in BANDS:
        rows = [r for r in bt if band_of(r["rt_chrf"]) == name and r["split"] == split]
        rng.shuffle(rows)
        uniq = []
        for r in rows:
            if r["kok"] not in seen:
                seen.add(r["kok"])
                uniq.append(r)
        pools[name] = uniq

    shared = [pools[name].pop() for name in SHARED]
    rng.shuffle(tl)
    key = {"seed": args.seed, "shared": [r["id"] for r in shared], "items": {}}

    def item(r, kind):
        info = {"type": kind, "split": r["split"], "origin": r["origin"], "style": r["style"]}
        if kind == "tr":
            info.update(rt_chrf=r["rt_chrf"], band=band_of(r["rt_chrf"]))
        key["items"][r["id"]] = info
        return {"id": r["id"], "type": kind, "kok": r["kok"], "en": r["en"]}

    data = args.out / "public" / "data"
    (data / "sets").mkdir(parents=True, exist_ok=True)
    for s in range(1, args.sets + 1):
        tr = []
        for name, _, _, count, _ in BANDS:
            if len(pools[name]) < count:
                raise SystemExit(f"band {name} ran out at set {s}")
            tr += [pools[name].pop() for _ in range(count)]
        tr += shared
        rng.shuffle(tr)
        first = next(i for i, r in enumerate(tr) if r["rt_chrf"] >= 35 and r not in shared)
        tr.insert(0, tr.pop(first))  # start with an easy one
        items = [item(r, "tr") for r in tr]
        for _ in range(SPELLING_PER_SET):
            pos = rng.randrange(3, len(items) + 1)
            items.insert(pos, item(tl.pop(), "sp"))
        with open(data / "sets" / f"s{s:02d}.json", "w", encoding="utf-8") as f:
            json.dump({"set": s, "items": items}, f, ensure_ascii=False, separators=(",", ":"))
    size = len(items)
    with open(data / "manifest.json", "w") as f:
        json.dump({"sets": args.sets, "size": size, "version": 1}, f)
    with open(args.out / "sample_key.json", "w", encoding="utf-8") as f:
        json.dump(key, f, ensure_ascii=False, indent=0)
    print(f"{args.sets} sets of {size}; {len(key['items'])} distinct sentences")
    print("now run: python pipeline/review_sources.py", args.out)


if __name__ == "__main__":
    main()
