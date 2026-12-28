// Storage for review answers: a private Vercel Blob store in production,
// a plain folder when REVIEW_STORE_DIR is set (local testing).
//
// The Hobby plan allows 2,000 writes and lists a month, so every write here
// is deliberate: one per claim, one per batch of answers, one when a set ends.
import { promises as fs } from 'node:fs';
import path from 'node:path';

const DIR = process.env.REVIEW_STORE_DIR;

async function blob() {
  return import('@vercel/blob');
}

async function walk(dir, base, out) {
  let entries = [];
  try {
    entries = await fs.readdir(dir, { withFileTypes: true });
  } catch {
    return out;
  }
  for (const e of entries) {
    const full = path.join(dir, e.name);
    if (e.isDirectory()) await walk(full, base, out);
    else {
      const st = await fs.stat(full);
      out.push({ pathname: path.relative(base, full).split(path.sep).join('/'), uploadedAt: st.mtime, size: st.size });
    }
  }
  return out;
}

export async function listAll(prefix) {
  if (DIR) {
    const all = await walk(path.join(DIR, prefix), DIR, []);
    return all.filter((b) => b.pathname.startsWith(prefix));
  }
  const { list } = await blob();
  const out = [];
  let cursor;
  do {
    const page = await list({ prefix, cursor, limit: 1000 });
    out.push(...page.blobs);
    cursor = page.hasMore ? page.cursor : undefined;
  } while (cursor);
  return out;
}

export async function readJSON(pathname, { fresh = false } = {}) {
  if (DIR) {
    try {
      return JSON.parse(await fs.readFile(path.join(DIR, pathname), 'utf8'));
    } catch {
      return null;
    }
  }
  const { get } = await blob();
  let result;
  try {
    result = await get(pathname, { access: 'private', useCache: !fresh });
  } catch (err) {
    if (err && /not.?found/i.test(String(err.name) + String(err.message))) return null;
    throw err;
  }
  if (!result || result.statusCode !== 200 || !result.stream) return null;
  return JSON.parse(await new Response(result.stream).text());
}

export async function writeJSON(pathname, data) {
  const body = JSON.stringify(data);
  if (DIR) {
    const full = path.join(DIR, pathname);
    await fs.mkdir(path.dirname(full), { recursive: true });
    await fs.writeFile(full, body);
    return;
  }
  const { put } = await blob();
  await put(pathname, body, {
    access: 'private',
    addRandomSuffix: false,
    allowOverwrite: true,
    contentType: 'application/json',
    cacheControlMaxAge: 60,
  });
}
