// Coordinator page: invite link, live progress, and a download of every answer.

const KEY_STORE = 'kreview.coordkey';
const IDLE_MS = 48 * 3600 * 1000;
const RATING_TEXT = {
  tr: { 4: 'Correct', 3: 'Small mistakes', 2: 'Big mistakes', 1: 'Wrong', notmlr: 'Konkani, but not Mangalorean', kbad: 'Konkani is bad', skip: 'Skipped' },
  sp: { 3: 'Reads fine', 2: 'Some spellings look odd', 1: 'Hard to read', notmlr: 'Konkani, but not Mangalorean', kbad: 'Konkani is bad', skip: 'Skipped' },
};
const SOURCE_ORDER = ['Mangalorean books', 'Veez', 'GSB/Saraswat books', 'Goan (BPCC)'];

const $ = (id) => document.getElementById(id);
const pad = (n) => String(n).padStart(2, '0');
let key = '';
let manifest = { sets: 40, size: 40 };

function takeKey() {
  const fromHash = new URLSearchParams(location.hash.slice(1)).get('key');
  if (fromHash) {
    localStorage.setItem(KEY_STORE, fromHash);
    history.replaceState(null, '', location.pathname);
  }
  return fromHash || localStorage.getItem(KEY_STORE) || '';
}

async function call(path) {
  try {
    const res = await fetch(`${path}${path.includes('?') ? '&' : '?'}key=${encodeURIComponent(key)}`);
    return await res.json();
  } catch {
    return { ok: false, error: 'network' };
  }
}

function ago(ms) {
  const s = Math.max(0, (Date.now() - ms) / 1000);
  if (s < 90) return 'just now';
  if (s < 5400) return `${Math.round(s / 60)} min ago`;
  if (s < 129600) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} days ago`;
}

function cell(text, cls) {
  const td = document.createElement('td');
  if (cls) td.className = cls;
  td.textContent = text;
  return td;
}

function renderStatus(data) {
  const rows = data.rows || [];
  const sets = data.sets || manifest.sets;
  $('t-checked').textContent = rows.reduce((n, r) => n + r.done, 0).toLocaleString('en-IN');
  const finishedSets = new Set(rows.filter((r) => r.finished).map((r) => r.set));
  $('t-sets').textContent = `${finishedSets.size} / ${sets}`;
  $('t-people').textContent = new Set(rows.map((r) => r.name.toLowerCase())).size;

  const grid = $('setgrid');
  grid.replaceChildren();
  for (let s = 1; s <= sets; s += 1) {
    const mine = rows.filter((r) => r.set === s);
    const done = mine.filter((r) => r.finished).length;
    const live = mine.filter((r) => !r.finished && Date.now() - r.updated < IDLE_MS).length;
    const div = document.createElement('div');
    div.className = `setcell ${done >= 2 ? 'twice' : done ? 'done' : live ? 'active' : ''}`;
    div.textContent = s;
    div.title = mine.length ? mine.map((r) => `${r.name}: ${r.done}/${manifest.size}`).join('\n') : `Set ${s}: not started`;
    grid.append(div);
  }

  const body = $('people');
  body.replaceChildren();
  for (const r of rows) {
    const tr = document.createElement('tr');
    const idle = !r.finished && Date.now() - r.updated >= IDLE_MS;
    const who = cell(r.name);
    const pill = document.createElement('span');
    pill.className = `pill ${r.finished ? 'done' : idle ? 'idle' : 'active'}`;
    pill.textContent = r.finished ? 'Finished' : idle ? 'Stopped' : 'In progress';
    const sub = document.createElement('span');
    sub.className = 'sub';
    sub.append(pill);
    who.append(sub);
    const done = cell(`${r.done} / ${manifest.size}`, 'n');
    if (r.fixes) {
      const fx = document.createElement('span');
      fx.className = 'sub';
      fx.textContent = `${r.fixes} ${r.fixes === 1 ? 'fix' : 'fixes'}`;
      done.append(fx);
    }
    tr.append(who, cell(String(r.set), 'n'), done, cell(ago(r.updated), 'n'));
    body.append(tr);
  }
  $('nobody').hidden = rows.length > 0;
  $('updated').textContent = `Updated ${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
}

async function refresh() {
  $('refresh').disabled = true;
  const data = await call('/api/status');
  $('refresh').disabled = false;
  if (!data.ok) {
    if (data.error === 'key') return lock('That key did not work.');
    $('updated').textContent = 'Could not load. Try Refresh.';
    return;
  }
  renderStatus(data);
}

function lock(error) {
  $('board').hidden = true;
  $('locked').hidden = false;
  $('key-error').textContent = error || '';
  $('key-error').hidden = !error;
}

async function open() {
  $('locked').hidden = true;
  $('board').hidden = false;
  const site = `${location.origin}/`;
  $('site-link').value = site;
  const text = `Hi! Could you help with a Konkani research project? A computer translated Konkani sentences into English, and we need people who know Konkani to check them. It takes about 25 minutes on your phone: ${site}`;
  $('whatsapp').href = `https://wa.me/?text=${encodeURIComponent(text)}`;
  setLink();
  await refresh();
}

function setLink() {
  const n = Math.min(manifest.sets, Math.max(1, Number($('set-no').value) || 1));
  $('set-link').value = `${location.origin}/?set=${n}`;
}

async function copy(input, button) {
  input.select();
  try {
    await navigator.clipboard.writeText(input.value);
  } catch {
    document.execCommand('copy');
  }
  const old = button.textContent;
  button.textContent = 'Copied';
  setTimeout(() => (button.textContent = old), 1500);
}

function csvField(v) {
  let s = v === undefined || v === null ? '' : String(v);
  if (/^[=+@]/.test(s)) s = `'${s}`; // keep spreadsheet apps from reading text as a formula
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

async function fetchAll() {
  const data = await call('/api/answers');
  if (!data.ok) throw new Error(data.error === 'key' ? 'That key did not work.' : 'Could not load the answers. Try again.');
  return { files: data.files || [], sources: data.sources || {} };
}

// Every answer with its sentence and source, in set order.
async function allRows() {
  const { files, sources } = await fetchAll();
  const setNos = [...new Set(files.map((f) => f.set))];
  const sets = {};
  await Promise.all(setNos.map(async (s) => {
    sets[s] = await fetch(`/data/sets/s${pad(s)}.json`).then((r) => r.json());
  }));
  files.sort((a, b) => a.set - b.set || a.name.localeCompare(b.name));
  const rows = [];
  for (const f of files) {
    (sets[f.set]?.items || []).forEach((it, i) => {
      const a = f.answers?.[it.id];
      if (a) rows.push({ f, it, a, no: i + 1, src: sources[it.id] || {} });
    });
  }
  return { files, rows };
}

const pct = (n, d) => (d ? `${Math.round((100 * n) / d)}%` : '–');

async function showResults() {
  const btn = $('res-btn');
  const err = $('res-error');
  err.hidden = true;
  btn.disabled = true;
  btn.textContent = 'Loading…';
  try {
    const { rows } = await allRows();
    const by = {};
    for (const { it, a, src } of rows) {
      if (a.r === 'skip') continue;
      const g = (by[src.source || 'Unknown'] ||= { n: 0, good: 0, notmlr: 0, kbad: 0, fixes: 0 });
      g.n += 1;
      if (a.r === 'notmlr') g.notmlr += 1;
      else if (a.r === 'kbad') g.kbad += 1;
      else if (it.type === 'sp' ? a.r === 3 : a.r >= 3) g.good += 1;
      if (a.en || a.kok) g.fixes += 1;
    }
    const body = $('results');
    body.replaceChildren();
    const rank = (n) => (SOURCE_ORDER.includes(n) ? SOURCE_ORDER.indexOf(n) : 99);
    const names = Object.keys(by).sort((x, y) => rank(x) - rank(y));
    for (const name of names) {
      const g = by[name];
      const tr = document.createElement('tr');
      const who = cell(name);
      const sub = document.createElement('span');
      sub.className = 'sub';
      sub.textContent = `${g.n} ${g.n === 1 ? 'answer' : 'answers'}${g.fixes ? `, ${g.fixes} ${g.fixes === 1 ? 'correction' : 'corrections'}` : ''}`;
      who.append(sub);
      tr.append(who, cell(pct(g.good, g.n), 'n'), cell(pct(g.notmlr, g.n), 'n'), cell(pct(g.kbad, g.n), 'n'));
      body.append(tr);
    }
    $('res-table').hidden = !names.length;
    $('res-none').hidden = names.length > 0;
  } catch (e) {
    err.textContent = e.message;
    err.hidden = false;
  }
  btn.disabled = false;
  btn.textContent = 'Show results';
}

async function downloadCsv() {
  const btn = $('dl-csv');
  const err = $('dl-error');
  err.hidden = true;
  btn.disabled = true;
  btn.textContent = 'Preparing…';
  try {
    const { rows } = await allRows();
    const head = ['set', 'volunteer', 'item_no', 'item_id', 'source', 'book_or_issue', 'dialect_label', 'split', 'rt_band', 'rt_chrf',
      'check', 'rating', 'rating_text', 'corrected_english', 'corrected_konkani', 'konkani_has_mistake', 'note', 'seconds', 'answered_at', 'konkani_shown', 'english_shown'];
    const lines = [head.join(',')];
    for (const { f, it, a, no, src } of rows) {
      const sp = it.type === 'sp';
      lines.push([
        f.set, f.name, no, it.id, src.source, src.origin, src.dialect, src.split, src.band, src.rt,
        sp ? 'spelling' : 'translation', a.r, RATING_TEXT[it.type]?.[a.r] || '',
        sp ? '' : a.en, a.kok, a.bad ? 'yes' : '', a.note, a.sec, a.t ? new Date(a.t).toISOString() : '', it.kok, it.en,
      ].map(csvField).join(','));
    }
    const stamp = new Date().toISOString().slice(0, 10);
    download(`konkani-check-answers-${stamp}.csv`, `\ufeff${lines.join('\r\n')}\r\n`, 'text/csv;charset=utf-8');
  } catch (e) {
    err.textContent = e.message;
    err.hidden = false;
  }
  btn.disabled = false;
  btn.textContent = 'Download answers (CSV)';
}

async function downloadJson() {
  const err = $('dl-error');
  err.hidden = true;
  try {
    const { files } = await fetchAll();
    download(`konkani-check-answers-${new Date().toISOString().slice(0, 10)}.json`, JSON.stringify(files, null, 1), 'application/json');
  } catch (e) {
    err.textContent = e.message;
    err.hidden = false;
  }
}

$('key-form').addEventListener('submit', (e) => {
  e.preventDefault();
  key = $('key').value.trim();
  localStorage.setItem(KEY_STORE, key);
  open();
});
$('refresh').addEventListener('click', refresh);
$('copy-link').addEventListener('click', () => copy($('site-link'), $('copy-link')));
$('copy-set').addEventListener('click', () => copy($('set-link'), $('copy-set')));
$('set-no').addEventListener('input', setLink);
$('dl-csv').addEventListener('click', downloadCsv);
$('dl-json').addEventListener('click', downloadJson);
$('res-btn').addEventListener('click', showResults);
$('forget').addEventListener('click', () => {
  localStorage.removeItem(KEY_STORE);
  key = '';
  lock();
});

fetch('/data/manifest.json').then((r) => r.json()).then((m) => {
  manifest = m;
  $('set-no').max = m.sets;
}).catch(() => {});

key = takeKey();
if (key) open();
else lock();
