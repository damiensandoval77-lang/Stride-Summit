/** Atomic Daily Check-In storage regressions. Synthetic fetchers only. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const source = fs.readFileSync(path.join(root, 'supabase/functions/daily-checkin-personal/storage.js'), 'utf8');
const imported = await import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'));
assert.equal(typeof imported.saveEntry, 'function', 'Storage helper is an importable ES module');
const instant = '2026-05-14T16:00:00.000Z';
const date = '2026-05-14';
const table = 'https://synthetic.invalid/rest/v1/journal';
const priorVersion = '2026-05-14T15:00:00.123456+00:00';
const original = { status: 'In progress', meals: [{ name: 'Synthetic food', calories: 200, protein: 15 }], savedMeals: [], profile: { custom: true }, custom: { nested: ['preserve', null, 0] } };
const clone = value => JSON.parse(JSON.stringify(value));
const input = version => ({ date, data: clone(original), expected_updated_at: version });
const tests = [];
const test = (name, run) => tests.push({ name, run });

function harness(fetcher, clock = instant) {
  const timers = new Map();
  let id = 0;
  const context = vm.createContext({
    Date, URL, Headers, AbortController,
    fetch: () => { throw Error('Unexpected actual fetch'); },
    setTimeout(callback, delay) { const token = ++id; timers.set(token, { callback, delay }); return token; },
    clearTimeout(token) { timers.delete(token); },
  });
  vm.runInContext(source.replace('export async function saveEntry', 'async function saveEntry') + '\nglobalThis.save = saveEntry;', context);
  const headers = new Headers({ apikey: 'synthetic-key', Authorization: 'Bearer synthetic-only', Prefer: 'return=minimal' });
  const requests = [];
  const save = value => context.save(value, {
    table, headers, now: () => new Date(clock), fetcher: async (url, options) => {
      requests.push({ url, options });
      return fetcher(url, options);
    },
  });
  return { save, timers, requests, headers, context };
}

function savedResponse(url, options) {
  return { ok: true, status: options.method === 'POST' ? 201 : 200, json: async () => [JSON.parse(options.body)] };
}

test('Timestamp compare-and-save filters atomically, preserves metadata and returns the saved row', async () => {
  const h = harness(savedResponse);
  const value = input(priorVersion), before = JSON.stringify(value);
  const result = await h.save(value);
  assert.equal(result.status, 200);
  assert.equal(result.body.saved, true);
  assert.deepEqual(clone(result.body.entry.data), original);
  assert.equal(result.body.entry.updated_at, instant);
  const request = h.requests[0], url = new URL(request.url);
  assert.equal(request.options.method, 'PATCH');
  assert.equal(url.searchParams.get('entry_date'), 'eq.' + date);
  assert.equal(url.searchParams.get('updated_at'), 'eq.' + priorVersion);
  assert.match(request.url, /%2B00%3A00/);
  assert.equal(url.searchParams.has('on_conflict'), false);
  assert.equal(request.options.headers.get('prefer'), 'return=representation');
  assert.equal(h.headers.get('prefer'), 'return=minimal');
  assert.equal(JSON.stringify(value), before);
  assert.equal(h.timers.size, 0);
});

test('A changed or deleted row produces 409 without falling back to an upsert', async () => {
  const h = harness(async () => ({ ok: true, status: 200, json: async () => [] }));
  const result = await h.save(input(priorVersion));
  assert.equal(result.status, 409);
  assert.equal(result.body.conflict, true);
  assert.equal(h.requests.length, 1);
  assert.equal(h.requests[0].options.method, 'PATCH');
});

test('Null version is insert-only and duplicate inserts return a conflict', async () => {
  const h = harness(savedResponse);
  const result = await h.save(input(null));
  assert.equal(result.status, 200);
  assert.equal(h.requests[0].options.method, 'POST');
  assert.equal(new URL(h.requests[0].url).search, '');
  assert.equal(h.requests[0].options.headers.get('prefer'), 'return=representation');
  const duplicate = harness(async () => ({ ok: false, status: 409, json: async () => { throw Error('Do not read storage internals'); } }));
  const conflict = await duplicate.save(input(null));
  assert.equal(conflict.status, 409);
  assert.equal(conflict.body.conflict, true);
});

test('Omitted version retains the existing legacy upsert contract', async () => {
  const h = harness(savedResponse);
  const value = { date, data: clone(original) };
  const result = await h.save(value);
  assert.equal(result.status, 200);
  assert.equal(h.requests[0].options.method, 'POST');
  assert.equal(new URL(h.requests[0].url).searchParams.get('on_conflict'), 'entry_date');
  assert.equal(h.requests[0].options.headers.get('prefer'), 'resolution=merge-duplicates,return=representation');
});

test('Invalid real dates, data and timestamps fail before any storage request', async () => {
  const h = harness(savedResponse);
  const invalid = [
    { ...input(null), date: '2026-02-30' }, { ...input(null), date: '2026-13-01' },
    { ...input(null), date: '2026-5-14' }, { ...input(null), date: '0000-01-01' },
    { ...input(null), data: [] }, { ...input(null), data: null }, { ...input(null), data: new Date() },
    input(''), input('2026-02-30T00:00:00Z'), input('2026-05-14T25:00:00Z'),
    input('2026-05-14T15:00:00'), input('2026-05-14T15:00:00Z&entry_date=neq.x'),
    input(false), input(undefined), input(123), null,
  ];
  for (const value of invalid) assert.equal((await h.save(value)).status, 400);
  assert.equal(h.requests.length, 0);
  const leap = await h.save({ ...input(null), date: '2028-02-29' });
  assert.equal(leap.status, 200);
});

test('Cyclic or non-JSON data is rejected without leaking serialization errors', async () => {
  const h = harness(savedResponse);
  const data = {}; data.self = data;
  assert.equal((await h.save({ date, data })).status, 400);
  const bad = await h.save({ date, data: { value: 1n } });
  assert.equal(bad.status, 400);
  assert.doesNotMatch(JSON.stringify(bad), /BigInt|self|stack/);
  assert.equal(h.requests.length, 0);
});

test('Updated timestamp stays later than a microsecond version despite equal or backward clocks', async () => {
  const h = harness(savedResponse, '2026-05-14T14:00:00Z');
  const result = await h.save(input(priorVersion));
  assert.equal(result.body.entry.updated_at, '2026-05-14T15:00:00.124Z');
});

test('Storage failures never echo backend errors, URLs or authorization', async () => {
  for (const status of [400, 401, 403, 404, 429, 500, 503]) {
    const h = harness(async () => ({ ok: false, status, json: async () => ({ message: 'synthetic-secret database internals' }) }));
    const result = await h.save(input(priorVersion));
    assert.equal(result.status, 502);
    assert.doesNotMatch(JSON.stringify(result), /synthetic|Bearer|database|internals/);
  }
  const rejected = harness(async () => { throw Error('synthetic-secret https://synthetic.invalid'); });
  assert.equal((await rejected.save(input(null))).status, 502);
});

test('Malformed or mismatched successful responses do not claim a confirmed save', async () => {
  const values = [null, {}, [], [{}], [{ entry_date: '2026-05-13', data: {}, updated_at: instant }], [{ entry_date: date, data: {}, updated_at: 'bad' }], [{ entry_date: date, data: [], updated_at: instant }]];
  for (const value of values) {
    const h = harness(async () => ({ ok: true, status: 201, json: async () => value }));
    assert.equal((await h.save(input(null))).status, 502);
  }
  const invalidJSON = harness(async () => ({ ok: true, status: 200, json: async () => { throw Error('private body'); } }));
  assert.equal((await invalidJSON.save(input(priorVersion))).status, 502);
});

test('Ten-second deadline aborts a stalled fetch and reports an uncertain save', async () => {
  const h = harness(async () => new Promise(() => {}));
  const pending = h.save(input(null));
  const timer = [...h.timers.values()][0];
  assert.equal(timer.delay, 10000);
  timer.callback();
  const result = await pending;
  assert.equal(result.status, 504);
  assert.equal(h.requests[0].options.signal.aborted, true);
  assert.match(result.body.message, /Refresh to check/);
  assert.equal(h.timers.size, 0);
});

test('The same deadline covers a response whose JSON body never finishes', async () => {
  let started;
  const readingBody = new Promise(resolve => { started = resolve; });
  const h = harness(async () => ({ ok: true, status: 200, json: async () => { started(); return new Promise(() => {}); } }));
  const pending = h.save(input(priorVersion));
  await readingBody;
  [...h.timers.values()][0].callback();
  assert.equal((await pending).status, 504);
  assert.equal(h.requests[0].options.signal.aborted, true);
  assert.equal(h.timers.size, 0);
});

test('A service abort is a timeout, and inherited version properties cannot change the contract', async () => {
  const h = harness(async () => { throw Object.assign(new Error('internal'), { name: 'AbortError' }); });
  assert.equal((await h.save(input(null))).status, 504);
  const legacy = harness(savedResponse);
  const value = Object.assign(Object.create({ expected_updated_at: priorVersion }), { date, data: clone(original) });
  assert.equal((await legacy.save(value)).status, 200);
  assert.equal(legacy.requests[0].options.method, 'POST');
});

for (const { name, run } of tests) {
  await run();
  console.log('PASS ' + name);
}
console.log(`Daily Check-In storage checks: ${tests.length} passed.`);
