/** Focused Daily Check-In weekly model and refresh regressions.
 * All fixtures are synthetic. No production credentials or API calls are used.
 * Run: node tests/daily_checkin_weekly.mjs
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const html = fs.readFileSync(path.join(root, 'daily-check-in/index.html'), 'utf8');
const inline = html.match(/<script>([\s\S]*?)<\/script>/);
assert.ok(inline, 'Daily Check-In inline application script exists');
new vm.Script(inline[1], { filename: 'daily-check-in/index.html' });

const checks = [];
function test(name, fn) { checks.push({ name, fn }); }
const instant = '2026-05-14T16:00:00Z';
const row = (date, data = {}) => ({ entry_date: date, data });
const meal = (calories, protein = 0) => ({ calories, protein, carbs: 0, fat: 0 });
const set = (sets = 2, reps = 8, weight = 20) => ({ name: 'Synthetic exercise', sets, reps, weight, multiplier: 1 });
function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}
function response(value) { return { ok: true, status: 200, json: async () => value }; }

function harness() {
  const storage = new Map();
  const nodes = new Map();
  const dom = { editor: false, mealDialog: false, finishDialog: false, details: [], renders: 0, scrollCalls: [], requests: [], events: new Map(), intervals: [], timers: new Map() };
  let timerId = 0;
  function node(selector) {
    if (!nodes.has(selector)) nodes.set(selector, { hidden: false, disabled: false, textContent: '', innerHTML: '', querySelectorAll: () => [] });
    return nodes.get(selector);
  }
  const document = {
    hidden: false,
    querySelector(selector) {
      if (selector === '#editor') return dom.editor ? node(selector) : null;
      if (selector === '#meal-panel[open]') return dom.mealDialog ? node(selector) : null;
      if (selector === '#finish-panel[open]') return dom.finishDialog ? node(selector) : null;
      return node(selector);
    },
    querySelectorAll(selector) {
      if (selector === '[data-weekly-research][open]') return dom.details.filter(item => item.open);
      if (selector === '[data-weekly-research]' || selector === 'details') return dom.details;
      return [];
    },
    addEventListener(name, callback) { dom.events.set('document:' + name, callback); },
    createElement() { return { click() {} }; },
  };
  const window = {
    scrollY: 240,
    scrollTo(x, y) { this.scrollY = y; dom.scrollCalls.push([x, y]); },
    addEventListener(name, callback) { dom.events.set('window:' + name, callback); },
  };
  class TestDate extends Date {
    constructor(...args) { super(...(args.length ? args : [instant])); }
    static now() { return Date.parse(instant); }
  }
  const context = vm.createContext({
    Date: TestDate, Intl, AbortController, URLSearchParams, URL, document, window,
    navigator: {}, location: { hash: '', pathname: '/daily-check-in/', search: '' },
    history: { replaceState() {} }, confirm: () => true,
    localStorage: { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value), removeItem: key => storage.delete(key) },
    setTimeout(callback, milliseconds) { const id = ++timerId; dom.timers.set(id, { callback, milliseconds }); return id; },
    clearTimeout(id) { dom.timers.delete(id); },
    setInterval(callback, milliseconds) { dom.intervals.push({ callback, milliseconds }); return dom.intervals.length; },
    fetch: async (url, options) => {
      const request = { url, options, body: JSON.parse(options.body) };
      dom.requests.push(request);
      if (!dom.fetchHandler) throw new Error('Unexpected synthetic test request');
      return dom.fetchHandler(request);
    },
  });
  for (const helper of ['meal-tools.js','training-tools.js']) vm.runInContext(fs.readFileSync(path.join(root,'daily-check-in',helper),'utf8'),context,{filename:helper});
  vm.runInContext(inline[1], context, { filename: 'daily-check-in/index.html' });
  context.__renderSpy = () => {
    dom.renders++;
    // A real render creates fresh disclosure elements; exercise restoration.
    dom.details = ['weight', 'calories', 'protein', 'strength'].map(kind => ({ dataset: { weeklyResearch: kind }, open: false }));
  };
  vm.runInContext(`
    render = () => __renderSpy();
    globalThis.testAPI = {
      snapshot: (rows, iso) => weeklySnapshot(rows, new Date(iso)),
      today: iso => journalToday(new Date(iso)),
      bounds: weekBounds,
      footer: weeklyGoal,
      refresh: refreshProgress,
      save,
      load,
      connect: connectDevice,
      logout: () => logout.onclick(),
      seed: (items, date='2026-05-12') => {
        session={code:'synthetic-test-session'}; records=items; tab='Progress'; selected=date;
        lastSyncAt=new Date('2026-05-14T15:55:00Z'); syncError=''; refreshBusy=false; dataGeneration=0; progressDay=journalToday();
      },
      setTab: value => { tab=value; },
      state: () => ({ records, selected, session, lastSyncAt, syncError, refreshBusy, dataGeneration }),
      getSync: syncText,
      finishData: completedDay,
      review: reviewRatings,
      htmlToday: today,
      dateLabel: selectedDayLabel,
      setSelected: value => { selected=value; },
      setRenderedDay: value => { renderedDay=value; },
      commitMeal,
      getMetrics: metrics
    };
  `, context);
  return { api: context.testAPI, dom, document, window, storage, node };
}

test('New York Monday boundary uses the journal date, not the UTC date', () => {
  const { api } = harness();
  assert.equal(api.today('2026-05-18T03:59:59Z'), '2026-05-17');
  assert.equal(api.snapshot([], '2026-05-18T03:59:59Z').start, '2026-05-11');
  assert.equal(api.snapshot([], '2026-05-18T04:00:00Z').start, '2026-05-18');
});

test('Spring DST and year boundaries retain seven calendar days', () => {
  const { api } = harness();
  const before = api.snapshot([], '2026-03-09T03:59:59Z');
  assert.equal(before.start, '2026-03-02');
  assert.equal(before.end, '2026-03-08');
  assert.equal(api.snapshot([], '2026-03-09T04:00:00Z').start, '2026-03-09');
  const year = api.snapshot([], '2027-01-01T17:00:00Z');
  assert.equal(year.start, '2026-12-28');
  assert.equal(year.end, '2027-01-03');
});

test('Future, invalid and missing records do not become zero-valued days', () => {
  const { api } = harness();
  const w = api.snapshot([
    row('2026-05-12', { weight: 180, status: 'Saved', meals: [meal(2300, 145)] }),
    row('2026-05-14', { weight: 179.7, status: 'In progress', meals: [meal(1100, 80)] }),
    row('2026-05-15', { weight: 160, status: 'Saved', meals: [meal(9000, 900)] }),
    row('2026-02-30', { weight: 180 }), row('bad-date', { weight: 180 }),
  ], instant);
  assert.equal(w.recordedDays, 2);
  assert.equal(w.weight.count, 2);
  assert.equal(w.calories.total, 3400);
  assert.equal(w.calories.completeAverage, 2300);
  assert.equal(w.calories.completeDays, 1);
  assert.equal(w.calories.partialDays, 1);
  assert.equal(w.calories.today.complete, false);
  assert.equal(w.calories.today.value, 1100);
});

test('Explicit zero is distinguishable from an unknown meal total', () => {
  const { api } = harness();
  const w = api.snapshot([
    row('2026-05-11', { status: 'Saved', calories: 0, protein: 0 }),
    row('2026-05-12', { status: 'Saved', meals: [meal(null, null)] }),
    row('2026-05-13', { status: 'Saved' }),
  ], instant);
  assert.equal(w.calories.loggedDays, 1);
  assert.equal(w.calories.completeAverage, 0);
  assert.equal(w.protein.loggedDays, 1);
  assert.equal(w.protein.total, 0);
  const empty = api.snapshot([], instant);
  assert.equal(empty.calories.total, null);
  assert.equal(empty.weight.average, null);
});

test('A two-weigh-in change is not scored as a weekly outcome', () => {
  const { api } = harness();
  const w = api.snapshot([
    row('2026-05-12', { weight: 180 }), row('2026-05-14', { weight: 179.8 }),
  ], instant);
  assert.equal(w.weight.comparable, false);
  assert.equal(w.weight.loss, null);
  assert.equal(w.weight.previousAverage, null);
  assert.match(api.footer('weight', w), /Building your baseline/);
});

test('Weekly means use valid samples and expose the observed change', () => {
  const { api } = harness();
  const w = api.snapshot([
    row('2026-05-04', { weight: 181 }), row('2026-05-06', { weight: 180 }), row('2026-05-08', { weight: 179 }),
    row('2026-05-11', { weight: 179.5 }), row('2026-05-12', { weight: 179 }), row('2026-05-14', { weight: 178.5 }),
    row('2026-05-13', { weight: 0 }),
  ], instant);
  assert.equal(w.weight.comparable, true);
  assert.equal(w.weight.previousAverage, 180);
  assert.equal(w.weight.average, 179);
  assert.equal(w.weight.loss, 1);
  assert.equal(w.weight.count, 3);
});

test('New current-week weigh-ins and goals do not move the weekly reference', () => {
  const { api } = harness();
  const base = [row('2026-05-08', { weight: 180, calorieGoal: 2400, proteinGoal: 160, strengthDaysGoal: 3 }), row('2026-05-11', { weight: 179.5 })];
  const first = api.snapshot(base, instant);
  const next = api.snapshot([...base, row('2026-05-14', { weight: 178, calorieGoal: 1900, proteinGoal: 130, strengthDaysGoal: 5 })], instant);
  assert.equal(next.weight.anchor, first.weight.anchor);
  assert.equal(next.weight.weeklyLossGoal, first.weight.weeklyLossGoal);
  assert.equal(next.calories.goal, 2400);
  assert.equal(next.protein.goal, 160);
  assert.equal(next.strength.goal, 3);
  const firstInWeek = api.snapshot([row('2026-05-11', { weight: 180 }), row('2026-05-14', { weight: 178 })], instant);
  assert.equal(firstInWeek.weight.anchor, 180);
});

test('A new week can adopt an explicitly updated opening plan', () => {
  const { api } = harness();
  const w = api.snapshot([
    row('2026-05-08', { weight: 180, calorieGoal: 2400, proteinGoal: 160, strengthDaysGoal: 3 }),
    row('2026-05-11', { weight: 179.5, calorieGoal: 2300, proteinGoal: 155, strengthDaysGoal: 4 }),
    row('2026-05-14', { calorieGoal: 2100, proteinGoal: 140, strengthDaysGoal: 5 }),
  ], instant);
  assert.equal(w.calories.goal, 2300);
  assert.equal(w.protein.goal, 155);
  assert.equal(w.strength.goal, 4);
  assert.equal(w.weight.anchor, 180);
});

test('Calories separate complete-day averages and partial logged amounts', () => {
  const { api } = harness();
  const w = api.snapshot([
    row('2026-05-11', { status: 'Saved', calorieGoal: 2400, meals: [meal(1000, 70)] }),
    row('2026-05-14', { status: 'In progress', meals: [meal(1200, 80)] }),
  ], instant);
  assert.equal(w.calories.total, 2200);
  assert.equal(w.calories.completeAverage, 1000);
  assert.equal(w.calories.weeklyGoal, 16800);
  assert.equal(w.calories.hitDays, 0);
  const footer = api.footer('calories', w);
  assert.match(footer, /1 unfinished day excluded/);
  assert.doesNotMatch(footer, /target reached|goal met|remaining budget|calories remaining/i);
});

test('A high-protein day cannot complete other days protein goals', () => {
  const { api } = harness();
  const w = api.snapshot([
    row('2026-05-11', { status: 'Saved', proteinGoal: 160, protein: 1000 }),
    row('2026-05-12', { status: 'Saved', protein: 0 }),
    row('2026-05-14', { status: 'In progress', protein: 180 }),
  ], instant);
  assert.equal(w.protein.total, 1180);
  assert.equal(w.protein.hitDays, 1);
  assert.equal(w.protein.completeDays, 2);
  assert.equal(w.protein.partialDays, 1);
  const footer = api.footer('protein', w);
  assert.match(footer, /1 of 2 completed days met/);
  assert.match(footer, /aria-valuemax="7"/, 'Protein goal meter represents seven daily goals, not banked weekly grams');
  assert.match(footer, /aria-valuenow="1"/, 'One high-protein completed day contributes one day of progress');
});

test('Reported strength counts in-progress and bodyweight days only once', () => {
  const { api } = harness();
  const w = api.snapshot([
    row('2026-05-11', { status: 'In progress', strength: [set(2, 10, 0), set(3, 8, 30)] }),
    row('2026-05-11', { status: 'Saved', strength: [set(99, 10, 50)] }),
    row('2026-05-12', { status: 'Saved', strength: [set(0, 8), set(2, 0)] }),
    row('2026-05-14', { status: 'In progress', strength: [set(2, 8, 25)] }),
  ], instant);
  assert.equal(w.strength.days, 2);
  assert.equal(w.strength.sets, 7);
  assert.equal(w.strength.volume, 1120);
  assert.match(api.footer('strength', w), /Major-muscle coverage is not verified/);
});

test('Visible journal registers minute polling and focus/online recovery', () => {
  const { dom } = harness();
  assert.equal(dom.intervals.length, 1);
  assert.equal(dom.intervals[0].milliseconds, 60000);
  assert.ok(dom.events.has('document:visibilitychange'));
  assert.ok(dom.events.has('window:focus'));
  assert.ok(dom.events.has('window:online'));
});

test('Hidden pages, editors and open meal/finish dialogs do not begin refresh requests', async () => {
  const h = harness(); h.api.seed([]);
  h.document.hidden = true; await h.api.refresh();
  h.document.hidden = false; h.dom.editor = true; await h.api.refresh();
  h.dom.editor = false; h.dom.mealDialog = true; await h.api.refresh();
  h.dom.mealDialog = false; h.dom.finishDialog = true; await h.api.refresh();
  assert.equal(h.dom.requests.length, 0);
});

test('Today, Journal and Science receive the same automatic refresh as Progress', async () => {
  for(const tab of ['Today','Journal','Progress','Science']) {
    const h=harness();h.api.seed([]);h.api.setTab(tab);
    h.dom.fetchHandler=()=>response([row('2026-05-14',{weight:179.5})]);
    await h.api.refresh();assert.equal(h.dom.requests.length,1);assert.equal(h.api.state().records[0].data.weight,179.5);
  }
});

test('An editor opened during a refresh keeps its input and loaded snapshot', async () => {
  const h = harness(); const before = [row('2026-05-12', { weight: 180 })]; h.api.seed(before);
  const request = deferred(); h.dom.fetchHandler = () => request.promise;
  const pending = h.api.refresh(); h.dom.editor = true;
  request.resolve(response([row('2026-05-14', { weight: 179 })])); await pending;
  assert.equal(h.api.state().records[0].data.weight, 180);
  assert.equal(h.dom.renders, 0);
  assert.equal(h.api.state().refreshBusy, false);
});

test('A response arriving after logout cannot restore private records', async () => {
  const h = harness(); h.api.seed([row('2026-05-12', { weight: 180 })]);
  const request = deferred(); h.dom.fetchHandler = () => request.promise;
  const pending = h.api.refresh(); h.api.logout();
  const rendersAfterLogout = h.dom.renders;
  request.resolve(response([row('2026-05-14', { weight: 179 })])); await pending;
  assert.equal(h.api.state().session, null);
  assert.equal(h.api.state().records.length, 0);
  assert.equal(h.dom.renders, rendersAfterLogout);
});

test('An old refresh cannot overwrite a successful later save', async () => {
  const h = harness(); h.api.seed([row('2026-05-12', { weight: 180 })], '2026-05-14');
  const oldRead = deferred(); let lists = 0;
  const saved = [row('2026-05-14', { weight: 178.5 })];
  h.dom.fetchHandler = request => request.body.action === 'save' ? response({ saved: true }) : (++lists === 1 ? oldRead.promise : response(saved));
  const pending = h.api.refresh(); h.dom.editor = true;
  await h.api.save({ weight: 178.5 });
  h.dom.editor = false;
  oldRead.resolve(response([row('2026-05-12', { weight: 180 })])); await pending;
  assert.equal(h.api.state().records[0].data.weight, 178.5);
  assert.equal(h.api.state().selected, '2026-05-14');
});

test('Concurrent refresh triggers share a single request', async () => {
  const h = harness(); h.api.seed([]);
  const request = deferred(); h.dom.fetchHandler = () => request.promise;
  const first = h.api.refresh(); await h.api.refresh();
  assert.equal(h.dom.requests.length, 1);
  request.resolve(response([])); await first;
});

test('A failed refresh preserves data and reports its stale status', async () => {
  const h = harness(); h.api.seed([row('2026-05-12', { weight: 180 })]);
  h.dom.fetchHandler = () => Promise.reject(new Error('Synthetic network interruption'));
  await h.api.refresh();
  assert.equal(h.api.state().records[0].data.weight, 180);
  assert.match(h.api.getSync(), /Could not refresh.*last loaded data/);
  assert.equal(h.api.state().refreshBusy, false);
  assert.equal(h.dom.renders, 0);
});

test('Changed results retain selected date, disclosure state and scroll position', async () => {
  const h = harness(); h.api.seed([], '2026-04-02');
  h.dom.details = [{ dataset: { weeklyResearch: 'protein' }, open: true }, { dataset: { weeklyResearch: 'weight' }, open: false }];
  h.window.scrollY = 630;
  h.dom.fetchHandler = () => response([row('2026-05-14', { weight: 180 })]);
  await h.api.refresh();
  assert.equal(h.dom.renders, 1);
  assert.equal(h.api.state().selected, '2026-04-02');
  assert.equal(h.dom.details.find(item => item.dataset.weeklyResearch === 'protein').open, true);
  assert.equal(h.dom.details.find(item => item.dataset.weeklyResearch === 'weight').open, false);
  assert.equal(h.window.scrollY, 630);
});

test('Unchanged refresh updates sync state without recreating the dashboard', async () => {
  const h = harness(); const unchanged = [row('2026-05-14', { weight: 180 })]; h.api.seed(unchanged);
  h.dom.fetchHandler = () => response(unchanged);
  await h.api.refresh();
  assert.equal(h.dom.renders, 0);
  assert.equal(h.api.state().syncError, '');
});

test('Finish and reopen preserve meal/training data and control weekly complete averages', () => {
  const h=harness(), data={weight:180,status:'In progress',meals:[meal(2200,150)],strength:[set()],savedMeals:[{id:'demo'}]};
  const original=JSON.stringify(data),complete=h.api.finishData(data,true,'2026-05-14T16:00:00Z');
  assert.equal(complete.status,'Saved');assert.equal(complete.finishedAt,'2026-05-14T16:00:00Z');
  assert.equal(h.api.snapshot([row('2026-05-14',complete)],instant).calories.completeAverage,2200);
  const reopened=h.api.finishData(complete,false);assert.equal(reopened.status,'In progress');assert.equal('finishedAt' in reopened,false);
  assert.equal(h.api.snapshot([row('2026-05-14',reopened)],instant).calories.completeAverage,null);
  assert.deepEqual(reopened.meals,data.meals);assert.deepEqual(reopened.savedMeals,data.savedMeals);assert.equal(JSON.stringify(data),original);
});

test('Guarded saves send the exact read version and accept the returned entry', async () => {
  const h=harness(), stamp='2026-05-14T15:00:00.123456+00:00';
  h.api.seed([{...row('2026-05-14',{weight:180}),updated_at:stamp}],'2026-05-14');
  h.dom.fetchHandler=request=>{
    assert.equal(request.body.expected_updated_at,stamp);
    return response({saved:true,entry:{...row('2026-05-14',request.body.data),updated_at:'2026-05-14T16:00:00Z'}});
  };
  await h.api.save({weight:179.8});assert.equal(h.dom.requests.length,1);assert.equal(h.api.state().records[0].data.weight,179.8);
});

test('Version conflict preserves current data and reports a clear refresh instruction', async () => {
  const h=harness();h.api.seed([{...row('2026-05-14',{weight:180}),updated_at:'2026-05-14T14:00:00Z'}],'2026-05-14');
  h.dom.fetchHandler=()=>({ok:false,status:409,json:async()=>({message:'This day has a newer update. Refresh before saving.'})});
  await assert.rejects(h.api.save({weight:179}),/newer update/);
  assert.equal(h.api.state().records[0].data.weight,180);assert.match(h.api.getSync(),/newer update/);
});

test('A changed date or mismatched opening snapshot cannot submit a save', async () => {
  const h=harness();h.api.seed([row('2026-05-14',{weight:180})],'2026-05-14');
  await assert.rejects(h.api.save({weight:170},'Saved',{expectedDate:'2026-05-13'}),/date changed/);
  await assert.rejects(h.api.save({weight:170},'Saved',{expectedData:{weight:190}}),/entry changed/);
  assert.equal(h.dom.requests.length,0);
});

test('Meal commit accepts the opening JSON string and rejects changed meals', async () => {
  const h=harness(),data={meals:[meal(500,30)]};h.api.seed([row('2026-05-14',data)],'2026-05-14');
  h.dom.fetchHandler=request=>response({saved:true,entry:{...row('2026-05-14',request.body.data),updated_at:instant}});
  await h.api.commitMeal({...data,notes:'kept'},'Saved',{expectedDate:'2026-05-14',expectedMeals:JSON.stringify(data.meals)});
  await assert.rejects(h.api.commitMeal(data,'Saved',{expectedMeals:JSON.stringify([meal(600)])}),/meals changed/);
  assert.equal(h.dom.requests.length,1);
});

test('Loading yesterday data keeps today selected and shows a blank current day', async () => {
  const h=harness();h.api.seed([],'2026-05-14');h.dom.fetchHandler=()=>response([row('2026-05-13',{weight:180})]);
  await h.api.load();assert.equal(h.api.state().selected,'2026-05-14');assert.match(h.api.dateLabel(),/^Today/);
  assert.doesNotMatch(h.api.htmlToday(),/180 lb/);
  h.api.setSelected('2026-05-13');assert.match(h.api.dateLabel(),/^Viewing/);assert.match(h.api.htmlToday(),/180 lb/);
});

test('Day rollover follows an open today view but preserves an intentionally older date', async () => {
  for(const selected of ['2026-05-13','2026-05-01']) {
    const h=harness();h.api.seed([],selected);h.api.setRenderedDay('2026-05-13');h.dom.fetchHandler=()=>response([]);
    await h.api.refresh();assert.equal(h.api.state().selected,selected==='2026-05-13'?'2026-05-14':selected);
  }
});

test('A meal dialog opened during an in-flight refresh keeps its snapshot', async () => {
  const h=harness();h.api.seed([row('2026-05-14',{meals:[meal(500,30)]})],'2026-05-14');
  const pendingRead=deferred();h.dom.fetchHandler=()=>pendingRead.promise;
  const pending=h.api.refresh();h.dom.mealDialog=true;
  pendingRead.resolve(response([row('2026-05-14',{meals:[meal(700,40)]})]));await pending;
  assert.equal(h.api.state().records[0].data.meals[0].calories,500);assert.equal(h.dom.renders,0);
});

test('Current nutrition feedback updates arithmetic without grading an unfinished day', () => {
  const h=harness(),data={status:'In progress',proteinGoal:150,tdee:3000,meals:[meal(1800,100)],nutritionEditedAt:instant,ratings:[{name:'Protein',rating:'Needs improvement',reason:'Old 80 g'},{name:'Carbohydrates',reason:'Old food'},{name:'Executive summary',reason:'Old total'}]};
  const result=h.api.review(data);
  const protein=result.find(x=>x.name==='Protein');assert.equal(protein.rating,'In progress');assert.match(protein.reason,/100 g/);assert.match(protein.reason,/50 g/);assert.doesNotMatch(protein.reason,/80 g/);
  const energy=result.find(x=>x.name==='Energy balance');assert.match(energy.reason,/provisional/);assert.ok(!result.some(x=>x.name==='Executive summary'));
  h.api.seed([row('2026-05-14',data)],'2026-05-14');assert.match(h.api.htmlToday(),/Balance so far/);assert.match(h.api.htmlToday(),/1,200 provisional/);
});

test('A later revised research review is not permanently hidden after a meal edit', () => {
  const h=harness(),old=[{name:'Carbohydrates',reason:'Earlier review'}],data={status:'Saved',meals:[meal(1800,150)],nutritionEditedAt:instant,nutritionReviewSnapshot:JSON.stringify(old),ratings:[{name:'Carbohydrates',reason:'Fresh review of the new foods'}]};
  assert.equal(h.api.review(data).find(x=>x.name==='Carbohydrates').reason,'Fresh review of the new foods');
});

let failures = 0;
for (const check of checks) {
  try { await check.fn(); console.log('PASS ' + check.name); }
  catch (error) { failures++; console.error('FAIL ' + check.name + '\n' + error.stack); }
}
console.log(`${checks.length - failures}/${checks.length} Daily Check-In checks passed.`);
if (failures) process.exitCode = 1;
