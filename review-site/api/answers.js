// GET ?key=... -> every stored answer, for the coordinator's download, plus where each
// answered sentence came from (kept on the server so volunteers never see it).
import { claimsFrom, fail, inBatches, isCoordinator, json } from '../lib/common.js';
import { listAll, readJSON } from '../lib/store.js';
import SOURCES from '../lib/sources.js';

export async function GET(request) {
  if (!isCoordinator(request)) return fail('key', 401);
  try {
    const claims = claimsFrom(await listAll('r/'));
    const files = (await inBatches(claims, 8, (c) => readJSON(c.pathname, { fresh: true }))).filter(Boolean);
    const sources = {};
    for (const f of files) {
      for (const id of Object.keys(f.answers || {})) if (SOURCES[id]) sources[id] = SOURCES[id];
    }
    return json({ ok: true, files, sources });
  } catch (err) {
    console.error('answers failed', err);
    return fail('storage', 500);
  }
}
