// POST {name, set, started, finished, mark, answers} -> {ok, saved}
// The page sends all answers of the set at once, every few sentences, so
// each call is one write however many sentences it carries.
import { answersPath, cleanAnswers, cleanName, donePath, fail, json, readBody, setNumber, slugOf } from '../lib/common.js';
import { writeJSON } from '../lib/store.js';

export async function POST(request) {
  const body = await readBody(request);
  if (!body) return fail('bad request');
  const name = cleanName(body.name);
  const set = setNumber(body.set);
  if (!set || name.length < 2) return fail('bad request');
  const slug = slugOf(name);
  const answers = cleanAnswers(body.answers);
  const now = Date.now();
  const finished = body.finished === true;

  try {
    await writeJSON(answersPath(set, slug), {
      v: 1,
      name,
      slug,
      set,
      started: Number.isFinite(body.started) ? body.started : now,
      updated: now,
      done: Object.keys(answers).length,
      finished,
      answers,
    });
    if (finished && body.mark === true) {
      await writeJSON(donePath(set, slug), { name, set, at: now });
    }
    return json({ ok: true, saved: Object.keys(answers).length });
  } catch (err) {
    console.error('save failed', err);
    return fail('storage', 500);
  }
}
