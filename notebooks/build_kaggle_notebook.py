"""Build notebooks/kaggle_translate.ipynb from the pipeline scripts, so the notebook
needs nothing from this (private) repository when it runs on Kaggle.

    python notebooks/build_kaggle_notebook.py
"""
import json
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(True)}


def script(name):
    with open(os.path.join(ROOT, "pipeline", name), encoding="utf-8") as f:
        return f"%%writefile {name}\n" + f.read()


cells = [
    md("""
# Konkani → English machine translation (corpus v0, `bt` layer)

Translates the cleaned Kannada-script Konkani sentences to English with IndicTrans2 (distilled 200M),
translates the English back to Konkani, and scores the round trip. `filter_bt.py` in the repo then keeps
the good pairs.

**Before running (once):**
1. On Hugging Face, open both model pages and accept the terms:
   [indic-en-dist-200M](https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M) and
   [en-indic-dist-200M](https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M).
2. Make a read token at <https://huggingface.co/settings/tokens>. In this notebook: **Add-ons → Secrets →
   Add a new secret**, label `HF_TOKEN`, paste the token there (never in a cell).
3. Upload `data/corpus/mono/mt_v0.jsonl` (made by `pipeline/select_for_mt.py`) as a private Kaggle dataset
   and add it here with **Add Input**.
4. **Settings → Accelerator → GPU T4 x2**, and **Internet on** (both need a phone-verified Kaggle account).

Run the test cell first. For the full run use **Save Version → Save & Run All (Commit)**: it keeps
running for up to 12 hours with the browser closed. Download `bt_raw.jsonl` from the version's Output tab.
"""),
    code('!pip install -q "transformers==4.51.3" indictranstoolkit sacrebleu'),
    code("""
import os, glob
from kaggle_secrets import UserSecretsClient
os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")
found = glob.glob("/kaggle/input/**/*.jsonl", recursive=True)
INPUTS = sorted(f for f in found if os.path.basename(f).startswith("mt_")) or \
         sorted(f for f in found if os.path.basename(f) in ("archive_org.jsonl", "veez.jsonl"))
TOTAL = sum(1 for f in INPUTS for _ in open(f))
print(INPUTS, TOTAL, "sentences")
"""),
    code(script("translit.py")),
    code(script("translate.py")),
    md("**Test**: 512 sentences on one GPU, a few minutes. Check that the English makes sense; the speed sets the full run's size."),
    code("""
import json, subprocess
log = subprocess.run(["python", "translate.py", *INPUTS, "--out", "/kaggle/working/test.jsonl", "--max", "512",
                      "--device", "cuda:0"], capture_output=True, text=True)
print(log.stdout[-2000:], log.stderr[-3000:])
RATE = float([l for l in log.stdout.splitlines() if l.startswith("RATE")][-1].split()[1])
for line in open("/kaggle/working/test.jsonl").readlines()[:15]:
    r = json.loads(line); print(r["rt_chrf"], "|", r["kok"], "|", r["en"])
"""),
    md("""
**Full run** on both GPUs, one half each. It translates everything in the input, or as much as the
measured speed allows in `HOURS` (a Kaggle run stops at 12 hours). If a run stops early, the partial
`bt_raw_0/1.jsonl` files are still in the Output tab and are usable as they are.
"""),
    code("""
import time
HOURS = 10
MAX = min(TOTAL, int(RATE * 2 * HOURS * 3600))
print(f"test speed {RATE:.1f} sentences/s per GPU -> translating {MAX:,} of {TOTAL:,} sentences")
procs = [subprocess.Popen(["python", "translate.py", *INPUTS, "--out", f"/kaggle/working/bt_raw_{k}.jsonl",
                           "--max", str(MAX), "--shard", f"{k}/2", "--device", f"cuda:{k}"],
                          stdout=open(f"/kaggle/working/log_{k}.txt", "w"), stderr=subprocess.STDOUT)
         for k in range(2)]
while any(p.poll() is None for p in procs):
    time.sleep(600)
    for k in range(2):
        print(k, open(f"/kaggle/working/log_{k}.txt").read().strip().splitlines()[-1:])
print("exit codes:", [p.returncode for p in procs])
!cat /kaggle/working/bt_raw_0.jsonl /kaggle/working/bt_raw_1.jsonl > /kaggle/working/bt_raw.jsonl
!wc -l /kaggle/working/bt_raw.jsonl
"""),
]

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 5}
out = os.path.join(ROOT, "notebooks", "kaggle_translate.ipynb")
with open(out, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("wrote", out)
