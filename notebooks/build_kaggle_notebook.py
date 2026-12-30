"""Build notebooks/kaggle_translate.ipynb, kaggle_train.ipynb and kaggle_mangalorean.ipynb from the
pipeline scripts, so the notebooks need nothing from this (private) repository when they run on Kaggle.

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
    """A cell that writes a file of pipeline/ next to the notebook."""
    with open(os.path.join(ROOT, "pipeline", name), encoding="utf-8") as f:
        return f"%%writefile {name}\n" + f.read()


# transformers is pinned (see translate.py); huggingface-hub and datasets to match it
PIP = '!pip install -q "transformers==4.51.3" "huggingface-hub<1.0" "datasets>=3,<4" indictranstoolkit sacrebleu wordfreq'

cells = [
    md("""
# Konkani → English machine translation (corpus v0, `bt` layer)

Translates the cleaned Kannada-script Konkani sentences to English with IndicTrans2 (distilled 200M),
translates the English back to Konkani, and scores the round trip. If the output of `kaggle_train.ipynb`
is added as an input, its fine-tuned Konkani → English model is used instead of the ready-made one. `filter_bt.py` in the repo then keeps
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
    code(PIP),
    code("""
import os, glob, json
from kaggle_secrets import UserSecretsClient
os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")
found = glob.glob("/kaggle/input/**/*.jsonl", recursive=True)
INPUTS = sorted(f for f in found if os.path.basename(f).startswith("mt_")) or \
         sorted(f for f in found if os.path.basename(f) in ("archive_org.jsonl", "veez.jsonl"))
TOTAL = sum(1 for f in INPUTS for _ in open(f))
print(INPUTS, TOTAL, "sentences")
# a Konkani -> English model from kaggle_train.ipynb, if its output was added as an input
tuned = [os.path.dirname(p) for p in glob.glob("/kaggle/input/**/konkani.json", recursive=True)
         if json.load(open(p)).get("direction") == "kok-en"]
KOK_EN = sorted(tuned)[-1] if tuned else "ai4bharat/indictrans2-indic-en-dist-200M"
print("Konkani -> English model:", KOK_EN)
"""),
    code(script("translit.py")),
    code(script("translate.py")),
    md("**Test**: 512 sentences on one GPU, a few minutes. Check that the English makes sense; the speed sets the full run's size."),
    code("""
import json, subprocess
log = subprocess.run(["python", "translate.py", *INPUTS, "--out", "/kaggle/working/test.jsonl", "--max", "512",
                      "--device", "cuda:0", "--kok-en", KOK_EN], capture_output=True, text=True)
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
                           "--max", str(MAX), "--shard", f"{k}/2", "--device", f"cuda:{k}", "--kok-en", KOK_EN],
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

train_cells = [
    md("""
# Fine-tune IndicTrans2 on Kannada-script Konkani (corpus v0)

Trains the distilled 200M IndicTrans2 models on Kannada-script Konkani pairs and scores them.

* **Round 1** (inputs: `translit.jsonl` only): Konkani → English on the BPCC pairs converted to Kannada
  script. Output `kok-en-v1/`, used by `kaggle_translate.ipynb` for a better translation run.
* **Round 2** (also add the output of the translation notebook, which holds `bt_raw.jsonl`): filters
  those translations (`bt.jsonl`, also kept in the Output), then trains two models at the same time,
  one per GPU: English → Konkani `en-kok-v1/` and Konkani → English `kok-en-v2/`, each on the BPCC
  pairs plus the machine pairs. The English → Konkani model learns real Mangalorean Konkani this way,
  because the Konkani side of the machine pairs is the books and Veez text.

At the end every model is scored on IN22-Gen, IN22-Conv and FLORES+ (converted to Kannada script),
next to the ready-made models and any earlier fine-tuned model added as an input (`bench_scores.json`).

**Before running (once):**
1. On Hugging Face, accept the terms of the two IndicTrans2 models and of
   [IN22-Gen](https://huggingface.co/datasets/ai4bharat/IN22-Gen),
   [IN22-Conv](https://huggingface.co/datasets/ai4bharat/IN22-Conv) and
   [FLORES+](https://huggingface.co/datasets/openlanguagedata/flores_plus). A test set whose terms
   are not accepted is skipped.
2. **Add Input**: the dataset with `translit.jsonl` (`konkani-pairs-v0`), `konkani-mt-v0` (to compare the
   models on real Mangalorean sentences), for round 2 the translation notebook's output, and optionally
   the notebook whose output holds `kok-en-v1` (to score it too).
3. **Accelerator: GPU T4 x2**, **Internet on**, and the `HF_TOKEN` secret as in the translation notebook.

Use **Save Version → Save & Run All (Commit)**. A short test runs first (about 10 minutes); if it
fails, the run stops there (it starts with the longest batch, so running out of GPU memory shows up
in the test). Round 1 takes about 1 hour, round 2 about 3 to 4 hours.
"""),
    code(PIP),
    code("""
import os, glob, json, collections
from kaggle_secrets import UserSecretsClient
os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")
found = glob.glob("/kaggle/input/**/*.jsonl", recursive=True)
named = lambda name: sorted(f for f in found if os.path.basename(f) == name)
TRANSLIT = named("translit.jsonl")
BT_RAW = named("bt_raw.jsonl")
PROBE = (sorted(f for f in found if os.path.basename(f).startswith("mt_")) + [""])[0]
# fine-tuned models added as inputs: scored at the end next to the new ones
EARLIER = {}
for p in glob.glob("/kaggle/input/**/konkani.json", recursive=True):
    EARLIER.setdefault(json.load(open(p))["direction"], []).append(os.path.dirname(p))
print("translit:", TRANSLIT, "\\nbt_raw:", BT_RAW, "\\nprobe:", PROBE, "\\nearlier models:", EARLIER)
assert TRANSLIT, "add the dataset with translit.jsonl as an input"
if BT_RAW:
    with open(BT_RAW[0]) as f:
        made_by = collections.Counter(json.loads(next(f))["model"] for _ in range(2000))
    print("bt_raw.jsonl was translated by:", dict(made_by))
"""),
    md("""
What to train. Each run: direction, output folder, the lowest round-trip score a machine pair needs,
and the GPU. English → Konkani takes more machine pairs (its Konkani side is real text, so a weaker
English side does less harm); Konkani → English learns from the English side, so it takes only the
better ones.
"""),
    code("""
if BT_RAW:   # round 2
    RUNS = [("en-kok", "en-kok-v1", 20, 0), ("kok-en", "kok-en-v2", 30, 1)]
else:        # round 1
    RUNS = [("kok-en", "kok-en-v1", 0, 0)]
"""),
    code(script("translit.py")),
    code(script("translate.py")),
    code(script("filter_bt.py")),
    code(script("train.py")),
    code(script("benchmarks.py")),
    code(script("evaluate.py")),
    md("**Machine pairs** (round 2): drop leaked words, wrong lengths and repeats; the round-trip score is kept for each run to use."),
    code("""
import subprocess, shutil, time
W = "/kaggle/working"
PAIRS = list(TRANSLIT)
if BT_RAW:
    r = subprocess.run(["python", "filter_bt.py", BT_RAW[0], "--min-chrf", "0", "--out", f"{W}/bt.jsonl"],
                       capture_output=True, text=True)
    print(r.stdout[-3000:], r.stderr[-3000:])
    assert r.returncode == 0
    PAIRS.append(f"{W}/bt.jsonl")
"""),
    md("**Test sets**: IN22-Gen, IN22-Conv and FLORES+ devtest, Goan Konkani converted to Kannada script."),
    code("""
r = subprocess.run(["python", "benchmarks.py", "--out", f"{W}/test"], capture_output=True, text=True)
print(r.stdout, r.stderr[-3000:])
TESTS = sorted(glob.glob(f"{W}/test/*.jsonl"))
"""),
    code("""
def train(direction, out, min_rt, gpu, extra, log):
    probe = ["--probe", PROBE] if PROBE and direction == "kok-en" else []
    # checkpoints go to /tmp: two runs' worth would crowd the 20 GB Output folder
    cmd = ["python", "train.py", "--direction", direction, "--pairs", *PAIRS, "--out", f"{W}/{out}",
           "--checkpoints", f"/tmp/{out}_checkpoints", "--min-rt", str(min_rt), "--batch", "16", "--accum", "4",
           *probe, *extra]
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
    return subprocess.Popen(cmd, env=env, stdout=open(log, "w"), stderr=subprocess.STDOUT)

def wait(procs, logs, every):
    while any(p.poll() is None for p in procs):
        time.sleep(every)
        for log in logs:
            tail = open(log, errors="replace").read().replace("\\r", "\\n").strip().splitlines()[-1:]
            print(os.path.basename(log), tail)
    return [p.returncode for p in procs]
"""),
    md("**Test**: 60 training steps of every run, then the scores. Checks that everything works before the long run."),
    code("""
logs = [f"{W}/test_{d}.txt" for d, *_ in RUNS]
procs = [train(d, f"test-{d}", m, g, ["--max-steps", "60", "--eval-steps", "30", "--dev-size", "200",
                                       "--eval-sentences", "50", "--probe-sentences", "50"], log)
         for (d, _, m, g), log in zip(RUNS, logs)]
codes = wait(procs, logs, 30)
for log in logs:
    print(f"==== {log}\\n" + open(log, errors="replace").read().replace("\\r", "\\n")[-5000:])
assert codes == [0] * len(RUNS), f"the test failed (exit codes {codes}): see the log above"
for d, *_ in RUNS:
    shutil.rmtree(f"{W}/test-{d}", ignore_errors=True)
    shutil.rmtree(f"/tmp/test-{d}_checkpoints", ignore_errors=True)
"""),
    md("**Full training**: 2 passes over the pairs, keeping the best model by held-out loss."),
    code("""
logs = [f"{W}/train_{out}.txt" for _, out, *_ in RUNS]
procs = [train(d, out, m, g, ["--epochs", "2"], log) for (d, out, m, g), log in zip(RUNS, logs)]
codes = wait(procs, logs, 600)
print("exit codes:", codes)
for (d, out, *_), log in zip(RUNS, logs):
    shutil.rmtree(f"/tmp/{out}_checkpoints", ignore_errors=True)
    print(f"==== {out}\\n" + open(log, errors="replace").read().replace("\\r", "\\n")[-8000:])
"""),
    md("**Scores on the test sets**: the ready-made models, earlier fine-tuned models added as inputs, and the new ones."),
    code("""
BASE = {"kok-en": "ai4bharat/indictrans2-indic-en-dist-200M", "en-kok": "ai4bharat/indictrans2-en-indic-dist-200M"}
new = {d: f"{W}/{out}" for (d, out, *_), c in zip(RUNS, codes) if c == 0}
procs, logs = [], []
for gpu, d in enumerate(["en-kok", "kok-en"]):
    models = [BASE[d], *EARLIER.get(d, []), *([new[d]] if d in new else [])]
    if TESTS and len(models) > 1:
        logs.append(f"{W}/bench_{d}.txt")
        procs.append(subprocess.Popen(
            ["python", "evaluate.py", *TESTS, f"--{d}", *models, "--out", f"{W}/bench_{d}.json",
             "--outputs", f"{W}/bench_{d}_outputs.jsonl"], env=dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu)),
            stdout=open(logs[-1], "w"), stderr=subprocess.STDOUT))
print("exit codes:", wait(procs, logs, 120))
bench = {}
for d in ("kok-en", "en-kok"):
    if os.path.exists(f"{W}/bench_{d}.json"):
        bench.update(json.load(open(f"{W}/bench_{d}.json")))
json.dump(bench, open(f"{W}/bench_scores.json", "w"), indent=2)
for d, tests in bench.items():
    for test, models in tests.items():
        for name, s in models.items():
            print(f"{d:7} {test:10} {name:55} " + "  ".join(f"{k} {v}" for k, v in s.items() if k != "sentences"))
for _, out, *_ in RUNS:
    if os.path.exists(f"{W}/{out}/scores.json"):
        print(out, open(f"{W}/{out}/scores.json").read())
"""),
]


mangalorean_cells = [
    md("""
# Mangalorean-only English → Konkani

Trains English → Konkani on Mangalorean pairs only: no Goan (BPCC) pairs and no Saraswat/GSB pairs.
Two models train at the same time, one per GPU, on the same pairs:

* `en-kok-mlr-v1` starts from the ready-made IndicTrans2 model.
* `en-kok-mlr-v2` goes on from `en-kok-v1`, which had learned from Goan and Mangalorean pairs together.

Then the ready-made model, `en-kok-v1` and the two new ones translate Mangalorean sentences that none
of them was trained on (`mangalorean_scores.json`, and `compare.csv` to read them side by side).

**Before running:**
1. **Add Input → Your Work → Notebooks → `3-TRAIN-ROUND-2`**. Its output has everything needed
   (`bt.jsonl` and `en-kok-v1`).
2. **Add-ons → Secrets**: switch on `HF_TOKEN` for this notebook.
3. **Settings**: Accelerator **GPU T4 x2**, **Internet on**.
4. **Save Version → Save & Run All (Commit)**. It takes about 2 to 3 hours, and the browser can be closed.

A 10-minute test runs first; if something is wrong, the run stops there.

**Later, when volunteers have answered:** download the answers (CSV) from the review site's coordinator
page, upload the file as a private Kaggle dataset, and add it as an input together with this notebook's
own output. The notebook then skips training and scores the models on the sentences people corrected.
"""),
    code(PIP),
    code("""
import os, glob, json, shutil, subprocess, time
from kaggle_secrets import UserSecretsClient
os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")
W = "/kaggle/working"
BT = sorted(glob.glob("/kaggle/input/**/bt.jsonl", recursive=True))
ANSWERS = sorted(glob.glob("/kaggle/input/**/konkani-check-answers*.csv", recursive=True))
EARLIER = {}   # English -> Konkani models among the inputs, by name
for p in sorted(glob.glob("/kaggle/input/**/konkani.json", recursive=True)):
    if json.load(open(p))["direction"] == "en-kok":
        EARLIER[os.path.basename(os.path.dirname(p))] = os.path.dirname(p)
print("pairs:", BT, "\\nanswers:", ANSWERS, "\\nmodels:", EARLIER)
assert BT and "en-kok-v1" in EARLIER, "Add the output of the notebook 3-TRAIN-ROUND-2 as an input (Add Input > Your Work)"
TRAIN = not any(name.startswith("en-kok-mlr") for name in EARLIER)   # False: only score
DROP = []   # sources the volunteers found weak, for example ["veez/", "archive_org/pintra0000amar"]
print("training" if TRAIN else "new models found among the inputs: scoring only")
"""),
    code(script("translit.py")),
    code(script("translate.py")),
    code(script("train.py")),
    code(script("evaluate.py")),
    code(script("select_mangalorean.py")),
    code(script("volunteer_test.py")),
    code(script("review_ids.txt")),
    md("**Pairs**: keep the Mangalorean ones, without the sentences the volunteers review."),
    code("""
def run(*cmd):
    r = subprocess.run(["python", *cmd], capture_output=True, text=True)
    print(r.stdout[-4000:], r.stderr[-3000:])
    assert r.returncode == 0, f"{cmd[0]} failed: see above"

run("select_mangalorean.py", BT[0], "--out", f"{W}/mangalorean", *(["--drop", *DROP] if DROP else []))
shutil.copy(f"{W}/mangalorean/test.jsonl", f"{W}/books_and_veez.jsonl")
TESTS = [f"{W}/books_and_veez.jsonl"]
if ANSWERS:
    run("volunteer_test.py", *ANSWERS, "--bt", BT[0], "--out", f"{W}/volunteers.jsonl")
    if os.path.getsize(f"{W}/volunteers.jsonl"):
        TESTS.append(f"{W}/volunteers.jsonl")
"""),
    code("""
RUNS = [("en-kok-mlr-v1", [], 0), ("en-kok-mlr-v2", ["--init", EARLIER["en-kok-v1"]], 1)]

def train(out, start, gpu, extra, log):
    cmd = ["python", "train.py", "--direction", "en-kok", "--pairs", f"{W}/mangalorean/train.jsonl",
           "--dev", f"{W}/mangalorean/dev.jsonl", "--out", out, "--checkpoints", f"/tmp/{os.path.basename(out)}_checkpoints",
           "--batch", "16", "--accum", "4", *start, *extra]
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
    return subprocess.Popen(cmd, env=env, stdout=open(log, "w"), stderr=subprocess.STDOUT)

def tail(log, n):
    return open(log, errors="replace").read().replace("\\r", "\\n")[-n:]

def wait(procs, logs, every):
    while any(p.poll() is None for p in procs):
        time.sleep(every)
        for log in logs:
            print(os.path.basename(log), tail(log, 400).strip().splitlines()[-1:])
    return [p.returncode for p in procs]
"""),
    md("**Test**: 60 training steps of both models, then their scores. Checks that everything works before the long run."),
    code("""
if TRAIN:
    logs = [f"{W}/test_{out}.txt" for out, *_ in RUNS]
    procs = [train(f"/tmp/test-{out}", start, gpu, ["--max-steps", "60", "--eval-steps", "30", "--dev-size", "200",
                                                    "--eval-sentences", "50"], log)
             for (out, start, gpu), log in zip(RUNS, logs)]
    codes = wait(procs, logs, 30)
    for log in logs:
        print(f"==== {log}\\n" + tail(log, 4000))
    assert codes == [0, 0], f"the test failed (exit codes {codes}): see the log above"
    for out, *_ in RUNS:
        shutil.rmtree(f"/tmp/test-{out}", ignore_errors=True)
        shutil.rmtree(f"/tmp/test-{out}_checkpoints", ignore_errors=True)
"""),
    md("**Full training**: up to 4 passes over the pairs, keeping the best model by held-out loss."),
    code("""
new = {}
if TRAIN:
    logs = [f"{W}/train_{out}.txt" for out, *_ in RUNS]
    procs = [train(f"{W}/{out}", start, gpu, ["--epochs", "4"], log) for (out, start, gpu), log in zip(RUNS, logs)]
    codes = wait(procs, logs, 600)
    print("exit codes:", codes)
    for (out, *_), log, c in zip(RUNS, logs, codes):
        shutil.rmtree(f"/tmp/{out}_checkpoints", ignore_errors=True)
        print(f"==== {out}\\n" + tail(log, 5000))
        if c == 0:
            new[out] = f"{W}/{out}"
    assert new, "training failed: see the log above"
"""),
    md("""
**Old against new**, on Mangalorean sentences no model was trained on. `books_and_veez` is the text of the
books and Veez with machine-made English; `volunteers` (when there are answers) was checked by people.
Higher is better. chrF++ is the main number.
"""),
    code("""
MODELS = ["ai4bharat/indictrans2-en-indic-dist-200M", *EARLIER.values(), *new.values()]
half = (len(MODELS) + 1) // 2
procs, logs = [], []
for gpu, models in enumerate([MODELS[:half], MODELS[half:]]):
    logs.append(f"{W}/score_{gpu}.txt")
    procs.append(subprocess.Popen(
        ["python", "evaluate.py", *TESTS, "--en-kok", *models, "--out", f"/tmp/scores_{gpu}.json",
         "--outputs", f"/tmp/outputs_{gpu}.jsonl"], env=dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu)),
        stdout=open(logs[-1], "w"), stderr=subprocess.STDOUT))
codes = wait(procs, logs, 60)
if codes != [0, 0]:
    print(*[tail(log, 3000) for log in logs])
scores = {}
for gpu in range(2):
    if os.path.exists(f"/tmp/scores_{gpu}.json"):
        for test, models in json.load(open(f"/tmp/scores_{gpu}.json"))["en-kok"].items():
            scores.setdefault(test, {}).update(models)
json.dump(scores, open(f"{W}/mangalorean_scores.json", "w"), indent=2)
for test, models in scores.items():
    print(f"\\n{test}")
    for name, s in models.items():
        print(f"  {name:36}" + "  ".join(f"{k} {v}" for k, v in s.items()))
"""),
    md("**To read**: 100 sentences with every model's Konkani, in Kannada script (`compare.csv`)."),
    code("""
import csv, sys
sys.path.insert(0, W)
from translit import devanagari_to_kannada
rows = {}
for gpu in range(2):
    if os.path.exists(f"/tmp/outputs_{gpu}.jsonl"):
        for line in open(f"/tmp/outputs_{gpu}.jsonl"):
            r = json.loads(line)
            ready_made = r["model"].startswith("indictrans2")   # writes Goan spelling, without inner viramas
            rows.setdefault((r["test"], r["id"]), {"english": r["src"]})[r["model"]] = \\
                devanagari_to_kannada(r["hyp"], schwa_deletion=ready_made)
reference = {(os.path.basename(t)[:-6], r["id"]): r["kok"] for t in TESTS for r in map(json.loads, open(t))}
names = [os.path.basename(m) for m in MODELS]
picked = []
for t in TESTS:
    picked += [k for k in rows if k[0] == os.path.basename(t)[:-6]][:100]
with open(f"{W}/compare.csv", "w", newline="", encoding="utf-8-sig") as f:
    out = csv.writer(f)
    out.writerow(["test", "english", "original konkani", *names])
    for k in picked:
        out.writerow([k[0], rows[k]["english"], reference[k], *[rows[k].get(n, "") for n in names]])
for k in picked[:12]:
    print("\\n" + rows[k]["english"], "\\n  original:", reference[k], *[f"\\n  {n}: {rows[k].get(n, '')}" for n in names])
"""),
]


def save(cells, name):
    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                       "language_info": {"name": "python"}},
          "nbformat": 4, "nbformat_minor": 5}
    out = os.path.join(ROOT, "notebooks", name)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print("wrote", out)


save(cells, "kaggle_translate.ipynb")
save(train_cells, "kaggle_train.ipynb")
save(mangalorean_cells, "kaggle_mangalorean.ipynb")
