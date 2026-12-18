/** Synthetic meal arithmetic/persistence tests. No network or production data. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const context = vm.createContext({ Date, Intl, Math, WeakMap, Map, Set });
vm.runInContext(fs.readFileSync(path.join(root, 'daily-check-in/meal-tools.js'), 'utf8'), context);
const M = context.DailyMeals;
const plain = value => JSON.parse(JSON.stringify(value));
const food = (name, calories = 100, protein = 10, carbs = 12, fat = 2) => ({ name, calories, protein, carbs, fat, source: 'Synthetic label', assumptions: 'One recorded portion' });
const stamp = '2026-05-14T18:00:00.000Z';
const checks = [];
const test = (name, fn) => checks.push({ name, fn });
test('Saving selected foods remembers exact portions without adding intake', () => {
  const data = { status: 'Saved', meals: [food('A'), food('B', 200), food('C')], notes: 'Keep this' };
  const original = JSON.stringify(data);
  const next = M.saveTemplate(data, [1, 0, 1], 'Lunch', { id: 'lunch', now: stamp, date: '2026-05-14' });
  assert.deepEqual(plain(next.meals), data.meals);
  assert.equal(next.status, 'Saved');
  assert.equal(next.savedMeals[0].items.length, 2);
  assert.deepEqual(plain(next.savedMeals[0].items), [data.meals[1], data.meals[0]]);
  assert.equal(JSON.stringify(data), original);
});
test('Repeat appends scaled foods and reopens only the edited day', () => {
  const data = { status: 'Saved', finishedAt: '2026-05-14T17:00:00Z', meals: [food('Existing', 50)], strength: [{ name: 'Synthetic lift' }], ratings: [{ name: 'Carbohydrates', reason: 'Synthetic prior review.' }] };
  const template = { id: 'pair', items: [food('A', 100), food('B', 200)] };
  const next = M.repeatTemplate(data, template, 0.5, { operationId: 'repeat-once', now: stamp });
  assert.equal(next.meals.length, 3);
  assert.equal(M.totals(next.meals).calories, 200);
  assert.equal(next.status, 'In progress');
  assert.equal(next.nutritionEditedAt, stamp);
  assert.equal(next.finishedAt, undefined);
  assert.equal(data.finishedAt, '2026-05-14T17:00:00Z');
  assert.equal(next.nutritionReviewSnapshot, JSON.stringify(data.ratings));
  assert.deepEqual(plain(next.ratings), data.ratings);
  assert.deepEqual(plain(next.strength), data.strength);
  assert.equal(template.items[0].calories, 100);
  assert.equal(data.meals.length, 1);
});
test('Repeat operation identifier prevents a duplicate retry', () => {
  const template = { id: 'single', items: [food('A')] };
  const once = M.repeatTemplate({ meals: [] }, template, 1, { operationId: 'one' });
  const twice = M.repeatTemplate(once, template, 1, { operationId: 'one' });
  assert.equal(twice.meals.length, 1);
});
test('Portion changes use the original basis rather than compounding old multipliers', () => {
  const data = { meals: [food('A', 200)] };
  const half = M.changePortion(data, 0, 0.5);
  const double = M.changePortion(half, 0, 2);
  const reset = M.changePortion(double, 0, 1);
  assert.equal(half.meals[0].calories, 100);
  assert.equal(double.meals[0].calories, 400);
  assert.equal(reset.meals[0].calories, 200);
  assert.equal(half.meals[0].name, 'A');
  assert.equal(half.meals[0].portionBase.assumptions, 'One recorded portion');
});
test('Repeating a saved half-portion doubles the saved portion when requested', () => {
  const half = M.setPortion(food('A', 200), 0.5);
  const next = M.repeatTemplate({ meals: [] }, { id: 'half', items: [half] }, 2);
  assert.equal(next.meals[0].calories, 200);
  assert.equal(next.meals[0].portionMultiplier, 1);
});
test('Swap replaces only the chosen item, including multiple replacements', () => {
  const data = { status: 'Saved', meals: [food('Keep A'), food('Replace', 300), food('Keep B')], weight: 180 };
  const original = JSON.stringify(data);
  const next = M.swapFood(data, 1, [food('Side A', 120), food('Side B', 60)], 1, { operationId: 'swap-once' });
  assert.deepEqual(plain(next.meals.map(x => x.name)), ['Keep A', 'Side A', 'Side B', 'Keep B']);
  assert.equal(M.totals(next.meals).calories, 380);
  assert.equal(next.weight, 180);
  assert.equal(next.status, 'In progress');
  assert.equal(JSON.stringify(data), original);
  assert.equal(M.swapFood(next, 1, [food('Side A', 120)], 1, { operationId: 'swap-once' }).meals.length, 4);
});
test('Unknown macro values remain unknown; explicit zero remains zero', () => {
  const next = M.setPortion(food('Unknown', null, '', 0, undefined), 2);
  assert.equal(next.calories, null);
  assert.equal(next.protein, null);
  assert.equal(next.carbs, 0);
  assert.equal(M.totals([next, food('Known')]).calories, null);
  assert.equal(M.totals([]).calories, null);
});
test('Saved templates merge across dates by stable id and latest update', () => {
  const a = { id: 'same', name: 'Meal', items: [food('Old')], updatedAt: '2026-05-13T12:00:00Z' };
  const b = { ...a, items: [food('New')], updatedAt: stamp };
  const records = [{ entry_date: '2026-05-14', data: { savedMeals: [b] } }, { entry_date: '2026-05-13', data: { savedMeals: [a] } }];
  assert.equal(M.collectTemplates(records).length, 1);
  assert.equal(M.collectTemplates(records)[0].items[0].name, 'New');
  const deleted = { ...b, updatedAt: '2026-05-15T12:00:00Z', deletedAt: '2026-05-15T12:00:00Z' };
  assert.equal(M.collectTemplates([...records, { data: { savedMeals: [deleted] } }]).length, 0);
});
test('Malformed or impossible portions are rejected', () => {
  for (const f of [0, -1, '', null, 'nope', Infinity, 101]) assert.throws(() => M.setPortion(food('A'), f), /multiplier/);
  assert.throws(() => M.changePortion({ meals: [food('A')] }, 2, 1), /no longer/);
  assert.throws(() => M.saveTemplate({ meals: [food('A')] }, [5], 'Lunch'), /Choose/);
  assert.throws(() => M.saveTemplate({ meals: [food('A')] }, [0], ' '), /name/);
});
test('Rendering escapes food and template values and keeps controls inside one section', () => {
  const html = M.render({ meals: [food('<img onerror=bad>')] }, [], '2026-05-14');
  assert.ok(html.includes('&lt;img onerror=bad&gt;'));
  assert.ok(!html.includes('<img'));
  assert.ok(html.includes('data-meal-action="portion"'));
  assert.ok(html.includes('<details class="meal-actions"'));
  assert.ok(!html.includes('class="card"'));
});
test('History foods retain source notes and distinguish changed nutrition', () => {
  const choices = M.foodChoices([{ entry_date: '2026-05-14', data: { meals: [food('A', 100)] } }, { entry_date: '2026-05-13', data: { meals: [food('A', 200), food('A', 100)] } }]);
  assert.equal(choices.length, 2);
  assert.equal(choices[0].item.source, 'Synthetic label');
  assert.equal(choices[0].date, '2026-05-14');
});
let passed = 0;
for (const { name, fn } of checks) { try { fn(); passed++; console.log('PASS ' + name); } catch (error) { console.error('FAIL ' + name); throw error; } }
console.log(`Daily Check-In meals: ${passed}/${checks.length} passed.`);
