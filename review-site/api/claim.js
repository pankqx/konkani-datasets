// POST {name, wanted?} -> {ok, set, resumed, finished}
// Gives a volunteer their unfinished set, the set Merel linked them to, or the
// set fewest people are working on. When every set has a reviewer, sets go out
// a second time, so two people check the same sentences.
import { IDLE_MS, SETS, answersPath, claimsFrom, cleanName, fail, json, readBody, setNumber, slugOf } from '../lib/common.js';
import { listAll, writeJSON } from '../lib/store.js';

export async function POST(request) {
  const body = await readBody(request, 5000);
  if (!body) return fail('bad request');
  const name = cleanName(body.name);
  if (name.length < 2) return fail('name');
  const me = slugOf(name);
  const wanted = setNumber(body.wanted);

  try {
    const claims = claimsFrom(await listAll('r/'));
    const mine = claims.filter((c) => c.slug === me);

    let pick = null;
    if (wanted) {
      const had = mine.find((c) => c.set === wanted);
      if (had) return json({ ok: true, set: wanted, resumed: true, finished: had.done });
      pick = wanted;
    } else {
      const open = mine.filter((c) => !c.done).sort((a, b) => a.set - b.set)[0];
      if (open) return json({ ok: true, set: open.set, resumed: true, finished: false });

      const now = Date.now();
      const load = new Array(SETS + 1).fill(0);
      for (const c of claims) {
        if (c.slug !== me && (c.done || now - c.updated < IDLE_MS)) load[c.set] += 1;
      }
      const taken = new Set(mine.map((c) => c.set));
      let best = Infinity;
      for (let s = 1; s <= SETS; s += 1) {
        if (!taken.has(s) && load[s] < best) {
          best = load[s];
          pick = s;
        }
      }
      if (!pick) return json({ ok: false, error: 'all done' });
    }

    const now = Date.now();
    await writeJSON(answersPath(pick, me), {
      v: 1, name, slug: me, set: pick, started: now, updated: now, done: 0, finished: false, answers: {},
    });
    return json({ ok: true, set: pick, resumed: false, finished: false });
  } catch (err) {
    console.error('claim failed', err);
    return fail('storage', 500);
  }
}
