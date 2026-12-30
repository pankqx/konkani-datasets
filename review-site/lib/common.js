import { createHash, timingSafeEqual } from 'node:crypto';

// Must match public/data/manifest.json (written by pipeline/make_review_sets.py).
export const SETS = 40;
export const MAX_ITEMS = 80;
// A claimed set that has had no answers for this long can go to someone else.
export const IDLE_MS = 48 * 3600 * 1000;

export function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' },
  });
}

export function fail(error, status = 400) {
  return json({ ok: false, error }, status);
}

export async function readBody(request, limit = 300_000) {
  const text = await request.text();
  if (!text || text.length > limit) return null;
  try {
    const body = JSON.parse(text);
    return body && typeof body === 'object' ? body : null;
  } catch {
    return null;
  }
}

export function cleanName(value) {
  return String(value ?? '').normalize('NFC').replace(/\s+/g, ' ').trim().slice(0, 60);
}

// A stable, path-safe id for a name: readable Latin part plus a short hash,
// so names typed in Kannada script work too.
export function slugOf(name) {
  const n = cleanName(name).toLowerCase();
  const latin = n.normalize('NFKD').replace(/[^\x00-\x7f]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 30);
  const hash = createHash('sha1').update(n).digest('hex').slice(0, 8);
  return latin ? `${latin}-${hash}` : hash;
}

export function setNumber(value) {
  const n = Number(value);
  return Number.isInteger(n) && n >= 1 && n <= SETS ? n : null;
}

export const pad = (n) => String(n).padStart(2, '0');
export const answersPath = (set, slug) => `r/s${pad(set)}/${slug}.json`;
export const donePath = (set, slug) => `r/s${pad(set)}/${slug}.done`;

// Group the stored blobs into one entry per (set, reviewer).
export function claimsFrom(blobs) {
  const claims = new Map();
  for (const b of blobs) {
    const m = /^r\/s(\d+)\/([a-z0-9-]+)\.(json|done)$/.exec(b.pathname);
    if (!m) continue;
    const key = `${Number(m[1])}|${m[2]}`;
    const c = claims.get(key) || { set: Number(m[1]), slug: m[2], updated: 0, done: false, pathname: null };
    if (m[3] === 'done') c.done = true;
    else {
      c.pathname = b.pathname;
      c.updated = new Date(b.uploadedAt).getTime();
    }
    claims.set(key, c);
  }
  return [...claims.values()].filter((c) => c.pathname);
}

const text = (v, max) => (typeof v === 'string' ? v.normalize('NFC').trim().slice(0, max) : undefined);

// Keep only the fields we expect, with sane sizes.
export function cleanAnswers(raw) {
  const out = {};
  if (!raw || typeof raw !== 'object') return out;
  for (const [id, a] of Object.entries(raw).slice(0, MAX_ITEMS)) {
    if (typeof id !== 'string' || id.length > 200 || !a || typeof a !== 'object') continue;
    const r = ['skip', 'kbad', 'notmlr'].includes(a.r) ? a.r : Number.isInteger(a.r) && a.r >= 1 && a.r <= 4 ? a.r : null;
    if (r === null) continue;
    const clean = { r };
    const en = text(a.en, 2000);
    const kok = text(a.kok, 2000);
    const note = text(a.note, 1000);
    if (en) clean.en = en;
    if (kok) clean.kok = kok;
    if (note) clean.note = note;
    if (a.bad === true) clean.bad = true;
    if (Number.isFinite(a.sec) && a.sec >= 0) clean.sec = Math.min(Math.round(a.sec), 3600);
    if (Number.isFinite(a.t)) clean.t = Math.round(a.t);
    out[id] = clean;
  }
  return out;
}

export function isCoordinator(request) {
  const expected = process.env.COORD_KEY || '';
  const given = new URL(request.url).searchParams.get('key') || request.headers.get('x-key') || '';
  const a = Buffer.from(given);
  const b = Buffer.from(expected);
  if (!expected || a.length !== b.length) return false;
  return timingSafeEqual(a, b);
}

export async function inBatches(items, size, fn) {
  const out = [];
  for (let i = 0; i < items.length; i += size) {
    out.push(...(await Promise.all(items.slice(i, i + size).map(fn))));
  }
  return out;
}
