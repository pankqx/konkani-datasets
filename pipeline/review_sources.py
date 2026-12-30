"""Write review-site/lib/sources.js: where each review sentence came from.

The coordinator's download and results table use it to trace every answer back to
its source. It lives with the server code, not in public/, so volunteers never see it.

    python pipeline/review_sources.py review-site
"""
import argparse
import json
from pathlib import Path

GROUPS = {"goan": "Goan (BPCC)", "saraswat": "GSB/Saraswat books",
          "mangalorean": "Mangalorean books"}


def group(info):
    if info["origin"].startswith("veez/"):
        return "Veez"
    return GROUPS.get(info["style"], info["style"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("site", type=Path)
    args = ap.parse_args()
    key = json.loads((args.site / "sample_key.json").read_text(encoding="utf-8"))
    out = {}
    for id_, info in key["items"].items():
        out[id_] = {"source": group(info), "origin": info["origin"], "dialect": info["style"],
                    "split": info.get("split"), "band": info.get("band"), "rt": info.get("rt_chrf")}
    text = ("// Made by pipeline/review_sources.py from sample_key.json. Do not edit.\n"
            "// Server only: volunteers never see where a sentence came from.\n"
            f"export default {json.dumps(out, ensure_ascii=False, separators=(',', ':'))};\n")
    (args.site / "lib" / "sources.js").write_text(text, encoding="utf-8")
    counts = {}
    for v in out.values():
        counts[v["source"]] = counts.get(v["source"], 0) + 1
    print(f"{len(out)} sentences: {counts}")


if __name__ == "__main__":
    main()
