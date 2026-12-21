"""Shared helpers: a polite HTTP session, script detection, manifests."""
import csv
import os
import time
import unicodedata

import requests

USER_AGENT = "konkani-datasets research crawler (St Aloysius, Mangaluru; non-commercial)"
DATA_DIR = os.environ.get("KONKANI_DATA", os.path.join(os.path.dirname(__file__), "..", "data"))

# Unicode blocks used to tell scripts apart
KANNADA = (0x0C80, 0x0CFF)
DEVANAGARI = (0x0900, 0x097F)


def session():
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


def polite_get(s, url, delay=1.0, retries=3, **kw):
    """GET with a pause before each request and simple retry on errors."""
    last = None
    for attempt in range(retries):
        time.sleep(delay * (attempt + 1))
        try:
            r = s.get(url, timeout=kw.pop("timeout", 60), **kw)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
            if r.status_code in (403, 404, 410):
                break
        except requests.RequestException as e:
            last = str(e)
    raise RuntimeError(f"{url}: {last}")


def script_counts(text):
    """Count letters per script: kannada, devanagari, latin, other."""
    c = {"kannada": 0, "devanagari": 0, "latin": 0, "other": 0}
    for ch in text:
        cp = ord(ch)
        if KANNADA[0] <= cp <= KANNADA[1]:
            c["kannada"] += 1
        elif DEVANAGARI[0] <= cp <= DEVANAGARI[1]:
            c["devanagari"] += 1
        elif ch.isascii() and ch.isalpha():
            c["latin"] += 1
        elif unicodedata.category(ch).startswith("L"):
            c["other"] += 1
    return c


def main_script(text, min_share=0.6):
    """Return the dominant script if it holds at least min_share of letters, else 'mixed'."""
    c = script_counts(text)
    total = sum(c.values())
    if total == 0:
        return "empty"
    best = max(c, key=c.get)
    return best if c[best] / total >= min_share else "mixed"


def write_manifest(path, rows, fields):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def read_manifest(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
