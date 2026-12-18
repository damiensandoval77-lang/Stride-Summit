/** Synthetic Daily Check-In exercise-history regressions. No API or private data. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const context = vm.createContext({ Intl, Date });
vm.runInContext(fs.readFileSync(path.join(root, 'daily-check-in/training-tools.js'), 'utf8'), context);
const api = context.DailyTraining;
const today = '2026-05-14';
const options = { today };
const lift = (weight = 20, extra = {}) => ({ name: 'Cable row', sets: 2, reps: 8, weight, ...extra });
const row = (date, strength, extra = {}) => ({ entry_date: date, data: { strength }, ...extra });
const tests = [];
const test = (name, run) => tests.push({ name, run });

test('Current sets group by exact normalized exercise and preserve actual reps and loads', () => {
  const result = api.snapshot({ strength: [lift(20), lift(25, { name: '  CABLE   ROW ', sets: 2, reps: 6 })] }, [], today, options);
  assert.equal(result.length, 1);
  assert.equal(result[0].sets.length, 2);
  assert.equal(api.setsText(result[0].sets, result[0].load), '2 × 8 at 20 lb total · 2 × 6 at 25 lb total');
  assert.equal(result[0].previous, null);
  assert.equal(result[0].highestRecorded.weight, 25);
  assert.equal(result[0].highestRecorded.reps, 6);
});

test('Previous session is the latest earlier matching date, not the largest workout', () => {
  const records = [row('2026-05-09', [lift(40)]), row('2026-05-12', [lift(25), lift(30, { reps: 6 })])];
  const result = api.snapshot({ strength: [lift(28)] }, records, today, options)[0];
  assert.equal(result.previous.date, '2026-05-12');
  assert.equal(result.previous.sets.length, 2);
  assert.equal(result.previous.sets[0].weight, 25);
  assert.equal(result.highestRecorded.weight, 40);
  assert.equal(result.highestRecorded.date, '2026-05-09');
});

test('Future, same-day, and invalid dates cannot become previous sessions', () => {
  const records = [row(today, [lift(500)]), row('2026-05-15', [lift(600)]), row('2026-02-30', [lift(700)]), row('bad', [lift(800)]), row('2026-05-10', [lift(15)])];
  const result = api.snapshot({ strength: [lift(20)] }, records, today, options)[0];
  assert.equal(result.previous.date, '2026-05-10');
  assert.equal(result.highestRecorded.weight, 20);
  const futureSelection = api.snapshot({ strength: [lift(900)] }, records, '2026-05-20', options)[0];
  assert.equal(futureSelection.previous.date, today);
  assert.equal(futureSelection.highestRecorded.weight, 500);
});

test('Different equipment and each-side versus total load are isolated', () => {
  const current = { strength: [lift(20, { equipment: 'Machine A' }), lift(15, { equipment: 'Machine A', multiplier: 2 })] };
  const records = [row('2026-05-12', [lift(90, { equipment: 'Machine B' }), lift(30, { equipment: 'Machine A', multiplier: 2 })]), row('2026-05-10', [lift(18, { equipment: 'Machine A' })])];
  const result = api.snapshot(current, records, today, options);
  assert.equal(result.length, 2);
  assert.equal(result[0].previous.date, '2026-05-10');
  assert.equal(result[0].previous.sets[0].weight, 18);
  assert.equal(result[1].previous.sets[0].weight, 30);
  assert.match(api.setsText(result[1].sets, result[1].load), /each side/);
});

test('Explicit equipment never falls back to unrecorded equipment', () => {
  const result = api.snapshot({ strength: [lift(20, { machineId: 'a', equipment: 'Row machine' })] }, [row('2026-05-12', [lift(40)])], today, options)[0];
  assert.equal(result.previous, null);
});

test('Stable exercise and machine IDs permit renamed display labels', () => {
  const current = { strength: [lift(22, { name: 'Seated cable row', exerciseId: 'row-1', machineId: 'machine-1', equipment: 'Cable station' })] };
  const records = [row('2026-05-12', [lift(20, { name: 'Old row label', exerciseId: 'row-1', machineId: 'machine-1', equipment: 'Old equipment label' })])];
  const result = api.snapshot(current, records, today, options)[0];
  assert.equal(result.previous.sets[0].weight, 20);
  assert.equal(result.name, 'Seated cable row');
});

test('Pounds and kilograms are not compared or silently converted', () => {
  const current = { strength: [lift(20, { unit: 'kg' })] };
  const result = api.snapshot(current, [row('2026-05-12', [lift(40)])], today, options)[0];
  assert.equal(result.previous, null);
  assert.match(api.setsText(result.sets, result.load), /20 kg/);
});

test('Zero external load stays recorded, unknown and negative load stay unknown', () => {
  const data = { strength: [lift(0), lift(null), lift('', { name: 'Pull-up' }), lift(-5, { name: 'Other' })] };
  const result = api.snapshot(data, [], today, options);
  assert.equal(result[0].sets[0].weight, 0);
  assert.equal(result[0].sets[1].weight, null);
  assert.equal(result[0].highestRecorded.weight, 0);
  assert.equal(result[1].highestRecorded, null);
  assert.equal(result[2].highestRecorded, null);
  const html = api.render(data, [], today, options);
  assert.match(html, /0 lb external load/);
  assert.match(html, /load not logged/);
});

test('Empty or zero-repetition entries do not establish previous performance', () => {
  const records = [row('2026-05-13', [lift(90, { sets: 0 })]), row('2026-05-12', [lift(80, { reps: 0 })]), row('2026-05-11', [lift(15)])];
  const result = api.snapshot({ strength: [lift(20)] }, records, today, options)[0];
  assert.equal(result.previous.date, '2026-05-11');
  assert.equal(result.highestRecorded.weight, 20);
});

test('Duplicate-date records use the latest recorded revision once', () => {
  const records = [row('2026-05-12', [lift(99)], { updated_at: '2026-05-12T15:00:00Z' }), row('2026-05-12', [lift(18)], { updated_at: '2026-05-12T16:00:00Z' })];
  const result = api.snapshot({ strength: [lift(20)] }, records, today, options)[0];
  assert.equal(result.previousSessions, 1);
  assert.equal(result.previous.sets[0].weight, 18);
});

test('First sessions show a baseline; all user-supplied text is escaped', () => {
  const html = api.render({ strength: [lift(20, { name: '<img src=x onerror=alert(1)>', equipment: '<script>bad</script>', unit: '<svg>' })] }, [], today, options);
  assert.match(html, /First matching session · baseline/);
  assert.match(html, /&lt;img/);
  assert.match(html, /&lt;script&gt;/);
  assert.match(html, /&lt;svg&gt;/);
  assert.doesNotMatch(html, /<img|<script|<svg/);
});

test('Rendering exposes previous and current exact set values without editing source records', () => {
  const data = { strength: [lift(25, { reps: 6 })] };
  const records = [row('2026-05-12', [lift(20)])];
  const before = JSON.stringify({ data, records });
  const html = api.render(data, records, today, options);
  assert.match(html, /data-training-current>This session · 2 × 6 at 25 lb total/);
  assert.match(html, /data-training-previous>Previous · 2026-05-12: 2 × 8 at 20 lb total/);
  assert.equal(JSON.stringify({ data, records }), before);
});

test('Unnamed exercises do not invent a history match', () => {
  const result = api.snapshot({ strength: [lift(20, { name: '' })] }, [row('2026-05-12', [lift(99, { name: '' })])], today, options)[0];
  assert.equal(result.previous, null);
  assert.equal(result.comparable, false);
});

for (const { name, run } of tests) {
  run();
  console.log('PASS ' + name);
}
console.log(`Daily Check-In training checks: ${tests.length} passed.`);
