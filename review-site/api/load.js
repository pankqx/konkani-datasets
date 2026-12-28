// GET ?set=N&name=... -> {ok, answers, started, finished}
// Lets a volunteer continue on another phone by typing the same name.
import { answersPath, cleanName, fail, json, setNumber, slugOf } from '../lib/common.js';
import { readJSON } from '../lib/store.js';

export async function GET(request) {
  const url = new URL(request.url);
  const set = setNumber(url.searchParams.get('set'));
  const name = cleanName(url.searchParams.get('name'));
  if (!set || name.length < 2) return fail('bad request');
  try {
    const saved = await readJSON(answersPath(set, slugOf(name)), { fresh: true });
    return json({
      ok: true,
      answers: saved?.answers || {},
      started: saved?.started || null,
      finished: !!saved?.finished,
    });
  } catch (err) {
    console.error('load failed', err);
    return fail('storage', 500);
  }
}
