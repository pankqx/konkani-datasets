// GET ?key=... -> progress per volunteer and set, for the coordinator page.
import { SETS, claimsFrom, fail, inBatches, isCoordinator, json } from '../lib/common.js';
import { listAll, readJSON } from '../lib/store.js';

export async function GET(request) {
  if (!isCoordinator(request)) return fail('key', 401);
  try {
    const claims = claimsFrom(await listAll('r/'));
    const rows = await inBatches(claims, 8, async (c) => {
      const saved = (await readJSON(c.pathname)) || {};
      const answers = Object.values(saved.answers || {});
      return {
        set: c.set,
        name: saved.name || c.slug,
        done: answers.length,
        fixes: answers.filter((a) => a.en || a.kok).length,
        finished: c.done || !!saved.finished,
        started: saved.started || null,
        updated: c.updated,
      };
    });
    rows.sort((a, b) => b.updated - a.updated);
    return json({ ok: true, sets: SETS, rows });
  } catch (err) {
    console.error('status failed', err);
    return fail('storage', 500);
  }
}
