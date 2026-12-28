// Volunteer review page: one sentence at a time, answers kept in this browser
// and sent to the server every few sentences (each send is one storage write).

const CONTACT = 'Merel';
const STORE_KEY = 'kreview.v1';
const SAVE_EVERY = 8; // send after this many changed answers
const SAVE_AFTER_MS = 5 * 60 * 1000; // or when the oldest unsent change is this old
const HIDDEN_GAP_MS = 60 * 1000; // at most one send a minute when the page is left

const TR = [
  { r: 4, label: 'Correct', hint: 'Same meaning, good English', cls: 'good' },
  { r: 3, label: 'Small mistakes', hint: 'The meaning is still clear', cls: 'ok' },
  { r: 2, label: 'Big mistakes', hint: 'Important parts are wrong or missing', cls: 'poor' },
  { r: 1, label: 'Wrong', hint: 'Unrelated or made up', cls: 'bad' },
  { r: 'kbad', label: 'The Konkani is bad', hint: 'Broken letters, wrong words or not real Konkani', cls: 'kbad' },
];
const SP = [
  { r: 3, label: 'Reads fine', hint: 'Easy to read, even if some words are Goan', cls: 'good' },
  { r: 2, label: 'Some spellings look odd', hint: 'Readable, but some words look wrong', cls: 'poor' },
  { r: 1, label: 'Hard to read', hint: 'Many words look wrong', cls: 'bad' },
  { r: 'kbad', label: 'The Konkani is bad', hint: 'Broken letters, wrong words or not real Konkani', cls: 'kbad' },
];
const KBAD = 'kbad'; // the Konkani itself is bad, so the English is not rated

const $ = (id) => document.getElementById(id);
const pad = (n) => String(n).padStart(2, '0');

let state = readState();
let wanted = Number(new URLSearchParams(location.search).get('set')) || null;
let shownAt = Date.now();
let saving = null;
let saveAgain = false;
let lastFailed = false;
let advanceTimer = null;
let lastHiddenSave = 0;

function readState() {
  try {
    return JSON.parse(localStorage.getItem(STORE_KEY)) || {};
  } catch {
    return {};
  }
}

function persist() {
  try {
    localStorage.setItem(STORE_KEY, JSON.stringify(state));
  } catch {
    /* storage full or blocked: answers still go to the server */
  }
}

function show(id) {
  for (const s of ['welcome', 'review', 'finish']) $(s).hidden = s !== id;
  sessionStorage.setItem('kreview.screen', id);
  window.scrollTo(0, 0);
}

async function api(path, body) {
  try {
    const res = await fetch(path, body === undefined ? {} : {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    return await res.json();
  } catch {
    return { ok: false, error: 'network' };
  }
}

const items = () => state.items || [];
const answered = () => items().filter((it) => state.answers?.[it.id]?.r).length;
const dirtyCount = () => Object.keys(state.dirty || {}).length;
const firstOpen = () => {
  const i = items().findIndex((it) => !state.answers?.[it.id]?.r);
  return i === -1 ? items().length - 1 : i;
};

function message(error) {
  return {
    name: 'Please type your name (at least two letters).',
    'all done': 'You have already checked every set. Thank you so much!',
    network: 'Could not connect. Check your internet and try again.',
    storage: 'Something went wrong on our side. Please try again in a minute.',
  }[error] || 'Something went wrong. Please try again.';
}

/* ---------- welcome ---------- */

function showWelcome() {
  const active = state.name && state.set && items().length && !state.finished;
  $('resume-box').hidden = !active;
  $('start-form').hidden = !!active;
  if (active) {
    $('resume-name').textContent = state.name;
    $('resume-count').textContent = answered();
    $('resume-size').textContent = items().length;
    $('resume-set').textContent = state.set;
  } else if (state.name) {
    $('name').value = state.name;
  }
  show('welcome');
}

async function claimSet(name) {
  const res = await api('/api/claim', { name, wanted });
  if (!res.ok) return res;
  const data = await fetch(`/data/sets/s${pad(res.set)}.json`).then((r) => r.json()).catch(() => null);
  if (!data) return { ok: false, error: 'network' };
  let answers = {};
  if (state.name === name && state.set === res.set && state.answers) answers = state.answers;
  else if (res.resumed) {
    const saved = await api(`/api/load?set=${res.set}&name=${encodeURIComponent(name)}`);
    if (saved.ok) answers = saved.answers || {};
  }
  if (wanted) {
    wanted = null;
    history.replaceState(null, '', location.pathname);
  }
  const doneSets = state.doneSets || [];
  state = {
    name,
    set: res.set,
    items: data.items,
    answers,
    dirty: {},
    started: Date.now(),
    finished: !!res.finished,
    finishSent: !!res.finished,
    lastSave: Date.now(),
    doneSets,
  };
  state.pos = state.finished ? 0 : firstOpen();
  persist();
  return { ok: true };
}

$('start-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const name = $('name').value.replace(/\s+/g, ' ').trim();
  const err = $('start-error');
  err.hidden = true;
  if (name.length < 2) {
    err.textContent = message('name');
    err.hidden = false;
    return;
  }
  $('start-btn').disabled = true;
  $('start-btn').textContent = 'Getting your sentences…';
  const res = await claimSet(name);
  $('start-btn').disabled = false;
  $('start-btn').textContent = 'Start';
  if (!res.ok) {
    err.textContent = message(res.error);
    err.hidden = false;
    return;
  }
  if (state.finished) showFinish();
  else showReview();
});

$('resume-btn').addEventListener('click', showReview);
$('switch-btn').addEventListener('click', async () => {
  if (dirtyCount()) await save();
  if (dirtyCount()) {
    alertBox('Some answers have not been sent yet. Connect to the internet first, then try again.');
    return;
  }
  state = { doneSets: state.doneSets || [] };
  persist();
  $('name').value = '';
  showWelcome();
  $('name').focus();
});

function alertBox(text) {
  const err = $('start-error');
  $('start-form').hidden = false;
  err.textContent = text;
  err.hidden = false;
}

/* ---------- review ---------- */

function showReview() {
  show('review');
  render();
}

function current() {
  return items()[state.pos];
}

function answerFor(it, create = false) {
  state.answers ||= {};
  if (create && !state.answers[it.id]) state.answers[it.id] = {};
  return state.answers[it.id] || {};
}

function touch(it) {
  state.dirty ||= {};
  state.rev = (state.rev || 0) + 1;
  state.dirty[it.id] = state.rev;
  state.firstDirty ||= Date.now();
  persist();
  updateSync();
}

function render() {
  clearTimeout(advanceTimer);
  const it = current();
  if (!it) return;
  const a = answerFor(it);
  const sp = it.type === 'sp';
  const n = items().length;

  $('bar').style.width = `${(100 * answered()) / n}%`;
  $('pos').textContent = `Set ${state.set} · ${state.pos + 1} of ${n}`;
  $('tag').hidden = !sp;
  $('kok-label').textContent = sp ? 'Konkani, converted to Kannada script by a computer' : 'Konkani';
  $('kok').textContent = it.kok;
  $('en-label').textContent = sp ? 'What it means' : 'English, written by a computer';
  $('en').textContent = it.en;
  $('question').textContent = sp ? 'Can you read this Konkani easily?' : 'How good is this English?';

  const box = $('ratings');
  box.replaceChildren();
  for (const opt of sp ? SP : TR) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = `rating ${opt.cls}`;
    b.setAttribute('role', 'radio');
    b.setAttribute('aria-checked', String(a.r === opt.r));
    b.dataset.r = opt.r;
    const dot = document.createElement('span');
    dot.className = 'dot';
    const text = document.createElement('span');
    const l = document.createElement('span');
    l.className = 'r-label';
    l.textContent = opt.label;
    const h = document.createElement('span');
    h.className = 'r-hint';
    h.textContent = opt.hint;
    text.append(l, h);
    b.append(dot, text);
    b.addEventListener('click', () => choose(opt.r));
    box.append(b);
  }
  $('skip').setAttribute('aria-pressed', String(a.r === 'skip'));

  // The edit box holds the English for translations, the Konkani for spelling checks.
  const original = sp ? it.kok : it.en;
  const edited = sp ? a.kok : a.en;
  $('fix-summary').textContent = sp ? 'Write it the way you would spell it' : 'Correct the English';
  $('fix-hint').textContent = sp
    ? 'Type the sentence in Kannada script the way you would write it.'
    : 'Write the English the way you would say it. Simple English is fine.';
  const fix = $('fix');
  fix.lang = sp ? 'gom' : 'en';
  fix.value = edited ?? original;
  $('fix-edited').hidden = !edited;
  $('fix-box').open = !!edited || (typeof a.r === 'number' && a.r < (sp ? 3 : 4)) || (sp && a.r === KBAD);

  $('kok-box').hidden = sp;
  $('kok-fix').value = (!sp && a.kok) || it.kok;
  $('kok-box').open = !sp && (!!a.bad || !!a.kok);
  $('note').value = a.note || '';
  $('note-box').open = !!a.note;

  $('back').disabled = state.pos === 0;
  $('next').disabled = !a.r;
  $('next').textContent = state.pos === n - 1 ? 'Finish' : 'Next';
  shownAt = Date.now();
  updateSync();
  requestAnimationFrame(fitAll);
}

function spend(a) {
  const now = Date.now();
  a.sec = Math.round((a.sec || 0) + Math.min(now - shownAt, 10 * 60 * 1000) / 1000);
  shownAt = now;
}

function choose(r) {
  const it = current();
  const a = answerFor(it, true);
  const sp = it.type === 'sp';
  const was = a.r;
  a.r = r;
  a.t = Date.now();
  if (r === KBAD) a.bad = true;
  else if (was === KBAD && !a.kok) delete a.bad;
  spend(a);
  touch(it);
  const top = sp ? 3 : 4;
  const edited = sp ? a.kok : a.en;
  for (const b of $('ratings').children) b.setAttribute('aria-checked', String(b.dataset.r === String(r)));
  $('skip').setAttribute('aria-pressed', String(r === 'skip'));
  $('next').disabled = false;
  $('bar').style.width = `${(100 * answered()) / items().length}%`;
  if (r === 'skip') {
    next();
  } else if (r === KBAD) {
    // Offer to correct the Konkani; the volunteer moves on with Next.
    if (sp) $('fix-box').open = true;
    else $('kok-box').open = true;
  } else if (was === KBAD && !sp && !a.kok && $('kok-box').open) {
    $('kok-box').open = false;
    if (r < top) $('fix-box').open = true;
  } else if (r === top && !edited && !a.bad && !a.note) {
    advanceTimer = setTimeout(next, 350);
  } else if (r < top) {
    $('fix-box').open = true;
  }
}

function setText(field, value) {
  const it = current();
  const a = answerFor(it, true);
  const sp = it.type === 'sp';
  const v = value.replace(/\s+/g, ' ').trim();
  if (field === 'fix') {
    const original = sp ? it.kok : it.en;
    const key = sp ? 'kok' : 'en';
    if (v && v !== original) a[key] = v;
    else delete a[key];
    $('fix-edited').hidden = !a[key];
  } else if (field === 'kok') {
    if (v && v !== it.kok) a.kok = v;
    else delete a.kok;
    a.bad = true;
  } else if (field === 'note') {
    if (v) a.note = v;
    else delete a.note;
  }
  clearTimeout(advanceTimer);
  touch(it);
}

// Grow text boxes with their content so long sentences stay readable.
function fit(el) {
  if (!el.offsetParent) return;
  el.style.height = 'auto';
  el.style.height = `${el.scrollHeight + 2}px`;
}
const fitAll = () => ['fix', 'kok-fix', 'note'].forEach((id) => fit($(id)));
for (const id of ['fix-box', 'kok-box', 'note-box']) $(id).addEventListener('toggle', fitAll);

$('fix').addEventListener('input', (e) => { setText('fix', e.target.value); fit(e.target); });
$('kok-fix').addEventListener('input', (e) => { setText('kok', e.target.value); fit(e.target); });
$('note').addEventListener('input', (e) => { setText('note', e.target.value); fit(e.target); });
$('fix-clear').addEventListener('click', () => {
  $('fix').value = '';
  setText('fix', '');
  $('fix').focus();
});
$('fix-reset').addEventListener('click', () => {
  const it = current();
  $('fix').value = it.type === 'sp' ? it.kok : it.en;
  setText('fix', $('fix').value);
});
$('kok-box').addEventListener('toggle', () => {
  const it = current();
  if (!it || it.type === 'sp') return;
  const a = answerFor(it, true);
  const want = $('kok-box').open || !!a.kok;
  if (!!a.bad !== want) {
    if (want) a.bad = true;
    else delete a.bad;
    touch(it);
  }
});
$('skip').addEventListener('click', () => choose('skip'));
$('next').addEventListener('click', next);
$('back').addEventListener('click', () => {
  if (state.pos > 0) {
    state.pos -= 1;
    persist();
    render();
    window.scrollTo(0, 0);
  }
});

function next() {
  clearTimeout(advanceTimer);
  const it = current();
  if (!answerFor(it).r) return;
  if (state.pos < items().length - 1) {
    state.pos += 1;
    persist();
    render();
    window.scrollTo(0, 0);
    maybeSave();
  } else {
    finish();
  }
}

document.addEventListener('keydown', (e) => {
  if ($('review').hidden || e.metaKey || e.ctrlKey || e.altKey) return;
  if (['TEXTAREA', 'INPUT'].includes(document.activeElement?.tagName)) return;
  const it = current();
  if (!it) return;
  const k = e.key.toLowerCase();
  const max = it.type === 'sp' ? 3 : 4;
  if (/^[1-4]$/.test(k) && Number(k) <= max) choose(Number(k));
  else if (k === 's') choose('skip');
  else if (k === 'k') choose(KBAD);
  else if (k === 'enter' && document.activeElement?.tagName === 'BUTTON') return;
  else if (k === 'enter' || k === 'arrowright') next();
  else if (k === 'arrowleft') $('back').click();
  else return;
  e.preventDefault();
});

/* ---------- sending ---------- */

function maybeSave() {
  const n = dirtyCount();
  if (!n) return;
  if (n >= SAVE_EVERY || Date.now() - (state.firstDirty || Date.now()) > SAVE_AFTER_MS) save();
}

function save({ keepalive = false } = {}) {
  if (!state.set || !state.name) return Promise.resolve();
  if (saving) {
    saveAgain = true;
    return saving;
  }
  const rev = state.rev || 0;
  const mark = !!state.finished && !state.finishSent;
  const body = JSON.stringify({
    name: state.name,
    set: state.set,
    started: state.started,
    finished: !!state.finished,
    mark,
    answers: state.answers || {},
  });
  setSync('Sending…', 'wait');
  saving = fetch('/api/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body,
    keepalive: keepalive && body.length < 60000,
  })
    .then((r) => r.json())
    .catch(() => ({ ok: false }))
    .then((res) => {
      saving = null;
      lastFailed = !res.ok;
      if (res.ok) {
        for (const [id, at] of Object.entries(state.dirty || {})) if (at <= rev) delete state.dirty[id];
        state.firstDirty = dirtyCount() ? Date.now() : null;
        state.lastSave = Date.now();
        if (mark) state.finishSent = true;
        persist();
      }
      updateSync();
      if (saveAgain) {
        saveAgain = false;
        if (dirtyCount() || (state.finished && !state.finishSent)) return save();
      }
      return res;
    });
  return saving;
}

function setSync(text, cls) {
  const el = $('sync');
  el.textContent = text;
  el.className = `sync ${cls || ''}`;
}

function updateSync() {
  if (saving) return;
  const n = dirtyCount();
  if (lastFailed && n) setSync('Kept on this phone, will send when online', 'off');
  else if (n) setSync('Saved on this phone', 'wait');
  else if (state.lastSave && answered()) setSync('All sent', 'ok');
  else setSync('', '');
  if (!$('finish').hidden) finishSync();
}

document.addEventListener('visibilitychange', () => {
  if (document.visibilityState !== 'hidden' || !state.set) return;
  const pending = dirtyCount() || (state.finished && !state.finishSent);
  const urgent = state.finished && !state.finishSent;
  if (pending && (urgent || Date.now() - lastHiddenSave > HIDDEN_GAP_MS)) {
    lastHiddenSave = Date.now();
    save({ keepalive: true });
  }
});
window.addEventListener('online', () => {
  if (dirtyCount() || (state.finished && !state.finishSent)) save();
});

/* ---------- finish ---------- */

function finish() {
  state.finished = true;
  persist();
  showFinish();
  save();
}

function showFinish() {
  const all = Object.values(state.answers || {});
  const fixes = all.filter((a) => a.en || a.kok).length;
  $('fin-name').textContent = state.name;
  $('fin-count').textContent = all.filter((a) => a.r && a.r !== 'skip').length;
  $('fin-fixes').textContent = fixes ? ` and corrected ${fixes}` : '';
  show('finish');
  finishSync();
}

function finishSync() {
  const pending = dirtyCount() || !state.finishSent;
  const el = $('fin-sync');
  if (saving) {
    el.textContent = 'Sending your answers…';
    el.className = 'sync-big';
  } else if (pending && lastFailed) {
    el.textContent = 'Your answers are kept on this phone but are not sent yet. Connect to the internet and tap “Try sending again”.';
    el.className = 'sync-big off';
  } else if (pending) {
    el.textContent = 'Sending your answers…';
    el.className = 'sync-big';
  } else {
    el.textContent = 'All your answers have been sent.';
    el.className = 'sync-big';
  }
  $('retry').hidden = !(pending && lastFailed && !saving);
}

$('retry').addEventListener('click', () => save().then(finishSync));
$('look-again').addEventListener('click', () => {
  state.pos = 0;
  persist();
  showReview();
});
$('another').addEventListener('click', async () => {
  const err = $('another-error');
  err.hidden = true;
  if (dirtyCount() || !state.finishSent) await save();
  if (dirtyCount() || !state.finishSent) {
    err.textContent = 'Your answers for this set are not sent yet. Connect to the internet and try again.';
    err.hidden = false;
    return;
  }
  backup();
  state.doneSets = [...new Set([...(state.doneSets || []), state.set])];
  const btn = $('another');
  btn.disabled = true;
  btn.textContent = 'Getting new sentences…';
  const res = await claimSet(state.name);
  btn.disabled = false;
  btn.textContent = 'Check another 40';
  if (!res.ok) {
    err.textContent = message(res.error);
    err.hidden = false;
    return;
  }
  if (state.finished) showFinish();
  else showReview();
});

function backup() {
  try {
    localStorage.setItem(`kreview.backup.s${pad(state.set)}`, JSON.stringify({ name: state.name, set: state.set, answers: state.answers }));
  } catch {
    /* ignore */
  }
}

$('download').addEventListener('click', (e) => {
  e.preventDefault();
  const data = { name: state.name, set: state.set, saved: new Date().toISOString(), answers: state.answers };
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = `konkani-check-set${pad(state.set)}-${(state.name || 'answers').replace(/[^\w-]+/g, '_')}.json`;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
});

/* ---------- start ---------- */

for (const el of document.querySelectorAll('.contact')) el.textContent = CONTACT;
$('contact-line').hidden = false;

if (state.set && items().length) {
  if (dirtyCount() || (state.finished && !state.finishSent)) save();
  const screen = sessionStorage.getItem('kreview.screen');
  if (state.finished) showFinish();
  else if (screen === 'review' && !wanted) showReview();
  else showWelcome();
} else {
  showWelcome();
}
