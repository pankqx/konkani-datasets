// GET ?key=... -> every stored answer, for the coordinator's download.
import { claimsFrom, fail, inBatches, isCoordinator, json } from '../lib/common.js';
import { listAll, readJSON } from '../lib/store.js';

export async function GET(request) {
  if (!isCoordinator(request)) return fail('key', 401);
  try {
    const claims = claimsFrom(await listAll('r/'));
    const files = await inBatches(claims, 8, (c) => readJSON(c.pathname, { fresh: true }));
    return json({ ok: true, files: files.filter(Boolean) });
  } catch (err) {
    console.error('answers failed', err);
    return fail('storage', 500);
  }
}
