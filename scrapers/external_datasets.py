"""Gather existing Konkani datasets from Hugging Face and Kaggle into data/external/.

The list lives in external_catalog.json. For big multilingual sets, "patterns"
picks only the Konkani files. Gated Hugging Face sets need an access token:
accept the dataset's terms on its page, then `export HF_TOKEN=hf_...`.

    python scrapers/external_datasets.py download          # everything it can reach
    python scrapers/external_datasets.py download --only konkani/english-konkani
    python scrapers/external_datasets.py profile           # scripts and sizes -> catalog.csv
"""
import argparse
import fnmatch
import glob
import json
import os
import sys
import time
import zipfile

sys.path.insert(0, os.path.dirname(__file__))
from common import DATA_DIR, script_counts, session, write_manifest  # noqa: E402

HERE = os.path.dirname(__file__)
OUT = os.path.join(DATA_DIR, "external")
CATALOG_OUT = os.path.join(OUT, "catalog.csv")
FIELDS = ["source", "id", "kind", "pair", "license", "gated", "status", "files", "size_mb",
          "kannada_share", "devanagari_share", "latin_share", "local_dir", "url"]
TEXT_EXT = (".parquet", ".jsonl", ".json", ".csv", ".tsv", ".txt")


def load_catalog():
    with open(os.path.join(HERE, "external_catalog.json"), encoding="utf-8") as f:
        return json.load(f)


def local_dir(entry):
    return os.path.join(OUT, entry["source"], entry["id"].replace("/", "__"))


def hf_get(s, url, token=None, stream=False):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    for attempt in range(5):
        r = s.get(url, headers=headers, timeout=120, stream=stream)
        if r.status_code == 429:  # Hugging Face rate limit: back off and retry
            time.sleep(30 * (attempt + 1))
            continue
        return r
    return r


def hf_tree(s, repo, path, token):
    """List every file under path, following the API's pagination (1,000 entries a page)."""
    url = f"https://huggingface.co/api/datasets/{repo}/tree/main/{path}".rstrip("/") + "?recursive=true"
    files = []
    while url:
        r = hf_get(s, url, token)
        if r.status_code == 404:
            return files
        if r.status_code != 200:
            raise RuntimeError(f"tree error {r.status_code}")
        files += [e for e in r.json() if e["type"] == "file"]
        url = r.links.get("next", {}).get("url")
    return files


def hf_list_files(s, repo, patterns, token):
    """List the repo's files, or only those matching patterns.

    Big multilingual repos have many thousands of files, so each pattern is listed
    from its fixed folder prefix (the part before the first wildcard) only.
    """
    if not patterns:
        return hf_tree(s, repo, "", token)
    seen = {}
    for p in patterns:
        fixed = p.split("*")[0]
        prefix = fixed.rsplit("/", 1)[0] if "/" in fixed else ""
        for e in hf_tree(s, repo, prefix, token):
            if fnmatch.fnmatch(e["path"], p):
                seen[e["path"]] = e
    return list(seen.values())


def hf_download(s, entry, token):
    info = hf_get(s, f"https://huggingface.co/api/datasets/{entry['id']}", token)
    if info.status_code != 200:
        return {"status": f"error {info.status_code}"}
    meta = info.json()
    card = meta.get("cardData") or {}
    lic = card.get("license")
    result = {"license": ", ".join(lic) if isinstance(lic, list) else (lic or ""),
              "gated": meta.get("gated") or False}
    pats = entry.get("patterns")
    try:
        files = hf_list_files(s, entry["id"], pats, token)
    except RuntimeError as ex:
        result["status"] = str(ex)
        return result
    if pats:
        files = [e for e in files if any(fnmatch.fnmatch(e["path"], p) for p in pats)]
    else:
        files = [e for e in files if not e["path"].startswith(".") and e["path"] != "README.md"
                 and e["path"].lower().endswith(TEXT_EXT + (".zip", ".gz"))]
    dest = local_dir(entry)
    got = 0
    for e in files:
        path = os.path.join(dest, e["path"])
        if os.path.exists(path) and os.path.getsize(path) == e.get("size", -1):
            got += 1
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        r = hf_get(s, f"https://huggingface.co/datasets/{entry['id']}/resolve/main/{e['path']}", token, stream=True)
        if r.status_code != 200:
            result["status"] = "needs HF_TOKEN (gated)" if r.status_code in (401, 403) else f"file error {r.status_code}"
            return result
        with open(path + ".part", "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
        os.replace(path + ".part", path)
        got += 1
        time.sleep(1)
    result["status"] = "ok" if files else "no matching files"
    result["files"] = got
    return result


def kaggle_download(s, entry):
    meta = s.get("https://www.kaggle.com/api/v1/datasets/list",
                 params={"search": entry["id"].split("/")[1]}, timeout=60)
    lic = ""
    if meta.status_code == 200:
        for d in meta.json():
            if d.get("ref") == entry["id"]:
                lic = d.get("licenseName", "")
    dest = local_dir(entry)
    os.makedirs(dest, exist_ok=True)
    zpath = os.path.join(dest, "archive.zip")
    if not os.path.exists(zpath):
        r = s.get(f"https://www.kaggle.com/api/v1/datasets/download/{entry['id']}", timeout=600, stream=True)
        if r.status_code != 200:
            return {"license": lic, "status": f"error {r.status_code}"}
        with open(zpath + ".part", "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
        os.replace(zpath + ".part", zpath)
    with zipfile.ZipFile(zpath) as z:
        z.extractall(dest)
        n = len(z.namelist())
    return {"license": lic, "status": "ok", "files": n}


def sample_text(path, max_chars=200_000):
    """Read up to max_chars of text from a data file, whatever its format."""
    try:
        if path.endswith(".parquet"):
            import pyarrow.parquet as pq
            pf = pq.ParquetFile(path)
            tbl = pf.read_row_group(0)
            cols = [c for c in tbl.column_names if str(tbl.schema.field(c).type) in ("string", "large_string")]
            return " ".join(str(v) for c in cols for v in tbl.column(c).to_pylist()[:2000])[:max_chars]
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read(max_chars)
    except Exception:
        return ""


def profile(entries):
    rows = []
    status = {}
    if os.path.exists(CATALOG_OUT):
        import csv
        with open(CATALOG_OUT, encoding="utf-8") as f:
            status = {r["id"]: r for r in csv.DictReader(f)}
    for e in entries:
        d = local_dir(e)
        files = [p for p in glob.glob(os.path.join(d, "**", "*"), recursive=True) if os.path.isfile(p)]
        size = sum(os.path.getsize(p) for p in files)
        text = " ".join(sample_text(p, 50_000) for p in files if p.lower().endswith(TEXT_EXT))[:1_000_000]
        c = script_counts(text)
        tot = sum(c.values()) or 1
        prev = status.get(e["id"], {})
        rows.append({**{k: prev.get(k, "") for k in FIELDS}, **e,
                     "files": len(files), "size_mb": round(size / 1e6, 1),
                     "kannada_share": round(c["kannada"] / tot, 3),
                     "devanagari_share": round(c["devanagari"] / tot, 3),
                     "latin_share": round(c["latin"] / tot, 3),
                     "local_dir": os.path.relpath(d, OUT),
                     "url": (f"https://huggingface.co/datasets/{e['id']}" if e["source"] == "hf"
                             else f"https://www.kaggle.com/datasets/{e['id']}")})
    write_manifest(CATALOG_OUT, rows, FIELDS)
    print(f"profiled {len(rows)} datasets -> {CATALOG_OUT}")


def download(entries):
    token = os.environ.get("HF_TOKEN")
    s = session()
    results = {}
    for e in entries:
        try:
            res = hf_download(s, e, token) if e["source"] == "hf" else kaggle_download(s, e)
        except Exception as ex:  # keep going: one broken dataset should not stop the rest
            res = {"status": f"error {type(ex).__name__}: {ex}"[:120]}
        results[e["id"]] = res
        print(f"{res.get('status', ''):28} {e['source']:6} {e['id']}")
    # Merge into the existing catalogue so a partial run (--only) keeps earlier rows
    prev = {}
    if os.path.exists(CATALOG_OUT):
        import csv
        with open(CATALOG_OUT, encoding="utf-8") as f:
            prev = {r["id"]: r for r in csv.DictReader(f)}
    for e in entries:
        prev[e["id"]] = {**prev.get(e["id"], {}), **e, **results[e["id"]]}
    write_manifest(CATALOG_OUT, list(prev.values()), FIELDS)
    profile(load_catalog())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["download", "profile"])
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    cat = load_catalog()
    if a.only:
        cat = [e for e in cat if e["id"] in a.only]
    download(cat) if a.cmd == "download" else profile(cat)
