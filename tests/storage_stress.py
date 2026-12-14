"""Bounded local-storage stress tests in real Chromium and WebKit contexts.

No accounts, remote writes, traffic generation, or real user data. At most three
windows contend over synthetic browser-local records. SITE_URL selects the live
app; otherwise an isolated local HTTP fixture is used. Service workers are
blocked here so Chromium's intercepted write barrier never becomes a network
request. WebKit uses an asynchronous gate after acquisition of the real app
Web Lock, keeping its renderer responsive while competing windows queue saves.
This suite does not establish power-loss atomicity across localStorage keys.
"""

import asyncio
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
from urllib.parse import urljoin
from uuid import uuid4

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[1]
SITE_URL = os.environ.get("SITE_URL", "").strip()
EXPECTED_SHA = os.environ.get("EXPECTED_RELEASE_SHA")
REPORT_PATH = Path(os.environ.get("STORAGE_REPORT_PATH", ROOT / "audit-results" / "storage-stress.json"))
MAIN = "stride-summit-v1"
DRAFT = "stride-summit-draft-v2"
TIMER = "stride-endurance-timer-v1"
KEYS = [MAIN, DRAFT, TIMER]
GUARD_DB = "stride-summit-local-commits-v1"
FEEDBACK = r"another.*(?:window|tab)|changed|reload|could not|cannot|unavailable|try again|storage.*full"

# The hook preserves synchronous Storage semantics: it blocks immediately
# before the original native write. The response is fulfilled by Playwright,
# entirely locally, after the other windows have dispatched their own actions.
PROBE = r"""(() => {
  const tracked = new Set(['stride-summit-v1','stride-summit-draft-v2','stride-endurance-timer-v1']);
  const state = window.__storageStress = {writes:[],notices:[],submits:{},actions:{},faults:{},injected:0,gate:null,
    staleReads:null,staleReadCalls:0,abortGuardPut:0,guardAborts:[]};
  const nativeGet = Storage.prototype.getItem;
  state.readNative = key => nativeGet.call(localStorage, key);
  Storage.prototype.getItem = function(key) {
    if (this === localStorage && state.staleReads && Object.hasOwn(state.staleReads, String(key))) {
      state.staleReadCalls++;
      return state.staleReads[String(key)];
    }
    return nativeGet.call(this, key);
  };
  const nativePut = IDBObjectStore.prototype.put;
  IDBObjectStore.prototype.put = function(...args) {
    const request = nativePut.apply(this, args);
    if (this.transaction.db.name === 'stride-summit-local-commits-v1'
        && this.name === 'commits' && args[1] === 'snapshot' && state.abortGuardPut > 0) {
      state.abortGuardPut--;
      state.guardAborts.push({key:args[1],nativeWritesBeforeAbort:state.writes.slice()});
      this.transaction.abort();
    }
    return request;
  };
  for (const method of ['setItem','removeItem']) {
    const native = Storage.prototype[method];
    Storage.prototype[method] = function(key, ...args) {
      const local = this === localStorage && tracked.has(String(key));
      if (local) {
        const fault = method + ':' + key;
        if (state.faults[fault] > 0) {
          state.faults[fault]--; state.injected++;
          throw new DOMException('Synthetic storage quota failure', 'QuotaExceededError');
        }
        if (state.gate && state.gate.key === key && !state.gate.used) {
          state.gate.used = true;
          const request = new XMLHttpRequest();
          request.open('GET', state.gate.url, false);
          request.send();
          if (request.status !== 200 || request.responseText !== 'release')
            throw Error('Storage stress barrier failed');
        }
      }
      const result = native.call(this, key, ...args);
      if (local) state.writes.push({method,key:String(key)});
      return result;
    };
  }
  document.addEventListener('submit', event => {
    const id = event.target.id;
    state.submits[id] = (state.submits[id] || 0) + 1;
  }, true);
  document.addEventListener('click', event => {
    const action = event.target.closest('[data-action]')?.dataset.action;
    if (action) state.actions[action] = (state.actions[action] || 0) + 1;
  }, true);
  document.addEventListener('DOMContentLoaded', () => {
    const toast = document.getElementById('toast');
    if (toast) new MutationObserver(() => {
      const text = toast.textContent.trim();
      if (text) state.notices.push(text);
    }).observe(toast, {childList:true,subtree:true,characterData:true});
  });
})();"""


# WebKit's synchronous XHR interception can stall its automation process before
# a route event reaches Playwright. This gate instead holds the browser's real
# acquired lock; it does not substitute a mock lock, alter Storage semantics, or
# serialize the competing UI actions in Python. All native writes remain traced
# by PROBE. The test also requires the other windows to appear in the native
# lock manager's pending queue before releasing this holder.
LOCK_BARRIER = r"""() => {
  const manager = navigator.locks;
  if (typeof manager?.request !== 'function' || typeof manager?.query !== 'function')
    throw Error('Real Web Locks are required for WebKit contention testing');
  const prototype = Object.getPrototypeOf(manager);
  const descriptor = Object.getOwnPropertyDescriptor(prototype, 'request');
  if (typeof descriptor?.value !== 'function')
    throw Error('The native LockManager request method was not found');
  const request = descriptor.value;
  const state = window.__storageStress;
  const gate = state.lockGate = {used:false,entered:false,released:false,timedOut:false};
  const interceptedRequest = function(name, options, callback) {
    if (name !== 'stride-summit-local-write-v1' || gate.used)
      return Reflect.apply(request, this, arguments);
    gate.used = true;
    return Reflect.apply(request, this, [name, options, async lock => {
      gate.entered = true;
      await new Promise((resolve, reject) => {
        const deadline = setTimeout(() => {
          gate.timedOut = true;
          reject(Error('WebKit acquired-lock barrier was not released'));
        }, 8000);
        state.releaseLockGate = () => {
          clearTimeout(deadline);
          gate.released = true;
          resolve();
        };
      });
      return callback(lock);
    }]);
  };
  // Instrument the page's native prototype, not one temporary navigator.locks
  // wrapper. Retain the hook and verify it through the getter the app uses.
  // The real request still owns acquisition, queuing, cancellation and release.
  Object.defineProperty(prototype, 'request', {...descriptor,value:interceptedRequest});
  state.lockInterception = {manager,prototype,request:interceptedRequest};
  if (navigator.locks.request !== interceptedRequest)
    throw Error('The acquired-lock barrier is not installed on the app request path');
}"""


async def reveal(locator):
    await locator.wait_for(state="attached")
    for _ in range(8):
        parents = locator.locator("xpath=ancestor::details[not(@open)]")
        if not await parents.count():
            await locator.wait_for(state="visible")
            return locator
        await parents.first.locator(":scope > summary").click()
    raise AssertionError("Disclosure nesting exceeded eight levels")


async def act(page, action, value=None):
    selector = f'[data-action="{action}"]'
    if value is not None:
        selector += f'[data-value="{value}"]'
    await (await reveal(page.locator(selector).first)).click()


async def submit(page, form):
    selector = f'#{form} button[type="submit"], #{form} button:not([type]):not([data-action])'
    await (await reveal(page.locator(selector).last)).click()


async def fill(page, form, values):
    for name, value in values.items():
        control = await reveal(page.locator(f'#{form} [name="{name}"]'))
        if await control.evaluate("element => element.tagName") == "SELECT":
            await control.select_option(str(value))
        else:
            await control.fill(str(value))


async def values(page, form, names):
    return {name: await page.locator(f'#{form} [name="{name}"]').input_value() for name in names}


async def snapshot(page):
    return await page.evaluate("keys => Object.fromEntries(keys.map(key=>[key,localStorage.getItem(key)]))", KEYS)


async def native_snapshot(page):
    return await page.evaluate("keys => Object.fromEntries(keys.map(key=>[key,__storageStress.readNative(key)]))", KEYS)


async def read_guard(page):
    """Read a committed real IndexedDB record; never create or seed the guard."""
    return await page.evaluate("""name => new Promise((resolve,reject) => {
      const request = indexedDB.open(name, 1);
      request.onupgradeneeded = () => {
        request.transaction.abort();
        reject(Error('The app has not initialized its canonical commit database'));
      };
      request.onerror = () => reject(request.error);
      request.onsuccess = () => {
        const db = request.result;
        let transaction;
        try { transaction = db.transaction('commits', 'readonly'); }
        catch (error) { db.close(); reject(error); return; }
        let value;
        const get = transaction.objectStore('commits').get('snapshot');
        get.onsuccess = () => { value = get.result || null; };
        transaction.oncomplete = () => { db.close(); resolve(value); };
        transaction.onabort = () => { db.close(); reject(transaction.error || Error('Guard read aborted')); };
      };
    })""", GUARD_DB)


async def wait_acknowledged(page):
    await page.wait_for_function("__storageStress.notices.includes('Session saved')", polling=100)


async def state(page):
    return json.loads((await snapshot(page))[MAIN])


async def feedback(page):
    return await page.evaluate("pattern => new RegExp(pattern,'i').test(__storageStress.notices.join(' ')+' '+(document.querySelector('#app h1')?.textContent||''))", FEEDBACK)


async def wait_feedback(page, *, polling="raf"):
    await page.wait_for_function("pattern => new RegExp(pattern,'i').test(__storageStress.notices.join(' ')+' '+(document.querySelector('#app h1')?.textContent||''))", arg=FEEDBACK, polling=polling)


async def wait_saved(page, expression):
    await page.wait_for_function(expression)


async def seed(page, *, draft=False, timer=None, baseline_log=True):
    await page.evaluate("""({draft,timer,baselineLog}) => {
      const data = initial(); data.profile.name = 'Synthetic stress fixture';
      const strength = buildPlan({sport:'Strength',goal:'Build strength',level:'Beginner',environment:'Gym',days:3,duration:30,weeks:4});
      const running = buildPlan({sport:'Running',goal:'5K',level:'Beginner',environment:'Road',days:3,duration:30,weeks:4});
      strength.id='stress-strength'; running.id='stress-running'; data.plans=[strength,running];
      if (baselineLog) data.logs=[{id:'stress-baseline',sport:'Running',date:today(),environment:'Road',distance:1,unit:'mi',minutes:12,incline:0,elevation:0,rpe:5,notes:'Preserve this baseline'}];
      localStorage.setItem(KEY,JSON.stringify(data));
      localStorage.removeItem(DRAFT_KEY); localStorage.removeItem(ENDURANCE_KEY);
      if (draft) {
        const target=prescription(strength,0,0);
        localStorage.setItem(DRAFT_KEY,JSON.stringify({restUntil:0,draft:{id:strength.id,sessionId:'stress-draft-session',date:today(),week:0,slot:0,target,exercises:target.exercises.slice(),index:0,set:1,skipped:0,records:[{exercise:target.exercises[0],reps:6,load:10,unit:'lb',rpe:7}]}}));
      }
      if (timer) {
        const target=prescription(running,0,0);
        localStorage.setItem(ENDURANCE_KEY,JSON.stringify({id:running.id,week:0,slot:0,target,targetMinutes:target.minutes,elapsed:90000,started:timer==='running'?Date.now()-2000:null}));
      }
    }""", {"draft": draft, "timer": timer, "baselineLog": baseline_log})
    await page.reload(wait_until="domcontentloaded")
    await page.locator('nav [data-value="Train"]').wait_for()


async def manual_run(page, note):
    await act(page, "tab", "Train")
    await act(page, "sport", "Running")
    await act(page, "section", "log")
    entered = {"distance": "2.37", "unit": "km", "minutes": "27.4", "incline": "3.5",
               "elevation": "125", "rpe": "6", "notes": note}
    await fill(page, "log", entered)
    return entered


class Barrier:
    def __init__(self, context, url):
        self.context = context
        self.url = urljoin(url, "__stride_storage_stress_barrier__?id=" + uuid4().hex)
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.errors = []

    async def route(self, route):
        self.entered.set()
        try:
            await asyncio.wait_for(self.release.wait(), timeout=8)
            await route.fulfill(status=200, content_type="text/plain", body="release")
        except Exception as error:
            self.errors.append(str(error))
            await route.fulfill(status=500, content_type="text/plain", body="barrier timeout")


class Harness:
    def __init__(self, context, url, record, checks, label):
        self.context, self.url, self.record, self.checks, self.label = context, url, record, checks, label

    def check(self, label, condition):
        if not condition:
            raise AssertionError(label)
        self.record["checks"].append(label)
        self.checks.append(self.label + ": " + label)
        print(self.label + ": " + label + " PASS", flush=True)

    async def page(self):
        page = await self.context.new_page()
        page.set_default_timeout(12000)
        page.on("pageerror", lambda error: self.record["page_errors"].append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept())
        response = await page.goto(self.url, wait_until="domcontentloaded", timeout=45000)
        assert response and response.ok, "Application did not load"
        await page.locator('nav [data-value="Train"]').wait_for()
        commit = await page.evaluate("window.STRIDE_APP_VERSION || null")
        self.record.setdefault("running_commits", []).append(commit)
        if SITE_URL and EXPECTED_SHA:
            assert commit == EXPECTED_SHA, f"Expected {EXPECTED_SHA}, got {commit}"
        return page

    async def race_diagnostics(self, pages):
        """Keep evidence when a browser waiter fails; never replace assertions."""
        windows = []
        for page in pages:
            try:
                windows.append(await asyncio.wait_for(page.evaluate("""() => ({
                  visibility:document.visibilityState,
                  heading:document.querySelector('#app h1')?.textContent || '',
                  toast:document.querySelector('#toast')?.textContent || '',
                  notices:__storageStress.notices,
                  native_writes:__storageStress.writes,
                  lock_gate:__storageStress.lockGate || null,
                  lock_hook_installed:__storageStress.lockInterception
                    ? navigator.locks.request === __storageStress.lockInterception.request : null,
                  actions:__storageStress.actions,
                  submits:__storageStress.submits,
                  storage_conflict:storageConflict,
                  mutation_version:localMutationVersion,
                  transaction_active:localTransaction !== null,
                  guided,
                  live_logs:s.logs,
                  durable_logs:JSON.parse(__storageStress.readNative('stride-summit-v1') || 'null')?.logs || null,
                  live_timer:enduranceTimer,
                  durable_timer:JSON.parse(__storageStress.readNative('stride-endurance-timer-v1') || 'null')
                })"""), timeout=2))
            except Exception as error:
                windows.append({"diagnostic_error":type(error).__name__+": "+(str(error) or repr(error))})
        return windows

    async def race(self, first, first_action, contenders, key, observe=None):
        use_lock_gate = self.label == "webkit"
        barrier = None
        self.record["barrier_mechanism"] = ("native-web-lock-acquired-before-mutation" if use_lock_gate
                                            else "native-storage-write-synchronous-xhr")
        self.record["race_stage"] = "arming"
        pages = [first] + [page for page, _, _ in contenders]
        for page in pages:
            await page.evaluate("()=>{__storageStress.writes=[];__storageStress.notices=[];__storageStress.submits={};__storageStress.actions={}}")
        if use_lock_gate:
            await first.evaluate(LOCK_BARRIER)
            self.record["lock_hook_installed_before_action"] = await first.evaluate(
                "navigator.locks.request === __storageStress.lockInterception.request")
            assert self.record["lock_hook_installed_before_action"], "Native lock barrier was lost before the UI action"
        else:
            barrier = Barrier(self.context, self.url)
            await self.context.route("**/__stride_storage_stress_barrier__*", barrier.route)
            await first.evaluate("gate=>__storageStress.gate=gate", {"key": key, "url": barrier.url, "used": False})
        tasks = [asyncio.create_task(first_action())]
        observed = None
        primary_error = None
        try:
            self.record["race_stage"] = "waiting-for-first-writer-barrier"
            if use_lock_gate:
                # This is a lock-state observation, not a rendering condition.
                # A background WebKit page may not deliver animation frames.
                await first.wait_for_function("__storageStress.lockGate.entered", polling=100, timeout=6000)
            else:
                await asyncio.wait_for(barrier.entered.wait(), timeout=6)
            self.record["race_stage"] = "dispatching-competing-actions"
            for page, action, signal in contenders:
                tasks.append(asyncio.create_task(action()))
                await page.wait_for_function("signal => (__storageStress[signal.group][signal.name]||0)>=1", arg=signal, polling=100, timeout=4000)
            if use_lock_gate:
                self.record["race_stage"] = "waiting-for-native-lock-queue"
                queue = await first.evaluate("""async expected => {
                  const app = entry => entry.name === 'stride-summit-local-write-v1';
                  const deadline = performance.now() + 3000;
                  let queue;
                  do {
                    const locks = await navigator.locks.query();
                    queue = {held:locks.held.filter(app).length,pending:locks.pending.filter(app).length};
                    if (queue.held === 1 && queue.pending === expected) return queue;
                  } while (performance.now() < deadline);
                  return queue;
                }""", len(contenders))
                self.record["native_lock_queue_before_release"] = queue
                assert queue == {"held":1,"pending":len(contenders)}, "Competing UI actions did not overlap in the native lock queue"
                assert not await first.evaluate("__storageStress.writes"), "The first writer escaped its acquired-lock barrier"
            self.record["race_stage"] = "inspecting-writes-before-release"
            traces = [await page.evaluate("__storageStress.writes.slice()") for page, _, _ in contenders]
            self.record["contender_native_writes_before_release"] = traces
            if observe:
                observed = await observe()
        except BaseException as error:
            primary_error = error
            self.record["race_primary_error"] = type(error).__name__ + ": " + (str(error) or repr(error))
            if use_lock_gate:
                self.record["race_windows_before_release"] = await self.race_diagnostics(pages)
            raise
        finally:
            try:
                if use_lock_gate:
                    await first.evaluate("()=>__storageStress.releaseLockGate?.()")
                else:
                    barrier.release.set()
                await asyncio.wait_for(asyncio.gather(*tasks), timeout=12)
            except BaseException as error:
                if primary_error is None:
                    raise
                self.record["race_cleanup_error"] = type(error).__name__ + ": " + (str(error) or repr(error))
        if use_lock_gate:
            assert not await first.evaluate("__storageStress.lockGate.timedOut"), "WebKit lock barrier timed out"
        else:
            assert not barrier.errors, barrier.errors
        # These pages intentionally contend while another tab is foregrounded.
        # WebKit may suspend background animation frames, so poll the unchanged
        # predicates on a bounded interval rather than depending on repainting.
        try:
            self.record["race_stage"] = "waiting-for-first-durable-write"
            await first.wait_for_function("__storageStress.writes.length>0", polling=100)
            for index, (page, _, _) in enumerate(contenders, start=1):
                self.record["race_stage"] = f"waiting-for-contender-{index}-conflict-feedback"
                await wait_feedback(page, polling=100)
        finally:
            self.record["race_final_windows"] = await self.race_diagnostics(pages)
        self.record["race_stage"] = "complete"
        return traces, observed


async def simultaneous_logs(h):
    first = await h.page(); await seed(first)
    second, third = await h.page(), await h.page()
    markers = ["Concurrent window A", "Concurrent window B", "Concurrent window C"]
    for page, marker in zip([first, second, third], markers):
        await manual_run(page, marker)
    traces, _ = await h.race(first, lambda: submit(first, "log"),
                           [(second, lambda: submit(second, "log"), {"group":"submits","name":"log"}),
                            (third, lambda: submit(third, "log"), {"group":"submits","name":"log"})], MAIN)
    saved = (await state(first))["logs"]
    notices = [await page.evaluate("__storageStress.notices") for page in [first, second, third]]
    acknowledged = [marker for marker, messages in zip(markers, notices) if "Session saved" in messages]
    h.record["race_outcome"] = {"acknowledged": acknowledged, "durable_notes": [log["notes"] for log in saved]}
    h.check("Every acknowledged concurrent log remains durable exactly once",
            bool(acknowledged) and all(sum(log["notes"] == marker for log in saved) == 1 for marker in acknowledged))
    h.check("Concurrent writers cannot enter native storage while the first write is paused", all(not trace for trace in traces))
    h.check("The baseline log and unique record IDs survive three-window contention",
            sum(log["id"] == "stress-baseline" for log in saved) == 1 and len({log["id"] for log in saved}) == len(saved))
    h.check("Rejected competing windows disclose the conflict", await feedback(second) and await feedback(third))


async def simultaneous_sets(h):
    first = await h.page(); await seed(first, draft=True)
    second = await h.page()
    for page in [first, second]:
        await act(page, "resumeDraft")
    before = json.loads((await snapshot(first))[DRAFT])["draft"]["records"]
    a = {"reps":"7","load":"11","unit":"kg","rpe":"7"}
    b = {"reps":"9","load":"13","unit":"kg","rpe":"7"}
    await fill(first, "guided-set", a); await fill(second, "guided-set", b)
    async def observe():
        return "2 sets completed" in await second.locator("#app").inner_text()
    traces, claimed = await h.race(first, lambda: submit(first, "guided-set"),
                                  [(second, lambda: submit(second, "guided-set"), {"group":"submits","name":"guided-set"})], DRAFT, observe)
    records = json.loads((await snapshot(first))[DRAFT])["draft"]["records"]
    h.record["draft_race_outcome"] = {"second_claimed_completion_before_release": claimed, "durable_records": records}
    h.check("A competing window never acknowledges a set which the winner overwrites",
            not claimed or any(record["reps"] == 9 and record["load"] == 13 for record in records))
    h.check("Concurrent draft writes are serialized", all(not trace for trace in traces))
    h.check("Prior sets and the accepted new set remain exact without duplicates",
            records == before + [{"exercise":"Goblet squat","reps":7,"load":11,"unit":"kg","rpe":7}])
    await first.reload(wait_until="domcontentloaded"); await act(first, "resumeDraft")
    h.check("The exact winning draft recovers after reload", await first.evaluate("workoutDraft.records") == records)


async def timer_resume_reset_race(h):
    first = await h.page(); await seed(first, timer="paused")
    second = await h.page()
    for page in [first, second]:
        await act(page, "enduranceResume")
    before = json.loads((await snapshot(first))[TIMER])
    async def observe():
        return await second.locator('[data-action="enduranceToggle"]').inner_text() == "Start timer"
    traces, reset_claimed = await h.race(first, lambda: act(first, "enduranceToggle", "stress-running"),
                                       [(second, lambda: act(second, "enduranceReset"), {"group":"actions","name":"enduranceReset"})], TIMER, observe)
    raw = (await snapshot(first))[TIMER]
    after = json.loads(raw) if raw else None
    h.check("A competing acknowledged reset cannot be silently undone by a stale timer write", not reset_claimed or after is None)
    h.check("Timer resume and reset cannot write concurrently", all(not trace for trace in traces))
    h.check("The accepted resume retains the timer identity and elapsed time",
            after is not None and after["id"] == before["id"] and after["elapsed"] == before["elapsed"] and after["started"] is not None)


async def stale_storage_reader(h):
    first = await h.page(); await seed(first)
    contender = await h.page()
    await manual_run(first, "Authoritative winning workout")
    await manual_run(contender, "Previously stale workout retry")
    before = await snapshot(contender)
    # Model the observed WebKit failure deterministically: this renderer keeps
    # returning its old localStorage values, including during storage events.
    # IndexedDB and the browser's Web Lock manager remain completely genuine.
    await contender.evaluate("old=>{__storageStress.staleReads=old;__storageStress.staleReadCalls=0}", before)
    await submit(first, "log"); await wait_acknowledged(first)
    committed = await native_snapshot(first)
    guard = await read_guard(first)
    h.check("The winning save commits a real canonical IndexedDB snapshot",
            guard is not None and guard["schema"] == 1 and isinstance(guard["revision"], str)
            and bool(guard["revision"]) and guard["values"] == [committed[key] for key in KEYS])
    looks_fresh = await contender.evaluate("storageFresh()")
    old_reads = await snapshot(contender)
    h.record["stale_reader_fixture"] = {"ordinary_freshness_passed":looks_fresh,
                                       "old_snapshot_still_observed":old_reads == before,
                                       "read_calls":await contender.evaluate("__storageStress.staleReadCalls")}
    h.check("The stale renderer still passes the old localStorage-only freshness check",
            looks_fresh and old_reads == before and old_reads != committed
            and h.record["stale_reader_fixture"]["read_calls"] >= len(KEYS))
    await contender.evaluate("()=>{__storageStress.writes=[];__storageStress.notices=[]}")
    await submit(contender, "log"); await wait_feedback(contender, polling=100)
    h.check("The canonical guard rejects stale reads before a native write or acknowledgment",
            not await contender.evaluate("__storageStress.writes")
            and not await contender.evaluate("__storageStress.notices.includes('Session saved')")
            and await feedback(contender))
    h.check("Rejecting the stale renderer preserves the exact accepted state and guard",
            await native_snapshot(first) == committed and await read_guard(first) == guard)
    await contender.reload(wait_until="domcontentloaded")
    await manual_run(contender, "Previously stale workout retry")
    await submit(contender, "log"); await wait_acknowledged(contender)
    final = await native_snapshot(contender)
    logs = json.loads(final[MAIN])["logs"]
    final_guard = await read_guard(contender)
    h.check("Reload and retry preserve both acknowledged workouts exactly once",
            len(logs) == 3 and sum(log["id"] == "stress-baseline" for log in logs) == 1
            and sum(log["notes"] == "Authoritative winning workout" for log in logs) == 1
            and sum(log["notes"] == "Previously stale workout retry" for log in logs) == 1
            and final_guard["revision"] != guard["revision"]
            and final_guard["values"] == [final[key] for key in KEYS])


async def canonical_commit_abort(h):
    page = await h.page(); await seed(page)
    # Initialize through an acknowledged app save so the injected abort targets
    # the final commit, rather than lazy database creation or baseline seeding.
    await manual_run(page, "Canonical baseline save")
    await submit(page, "log"); await wait_acknowledged(page)
    entered = await manual_run(page, "Retry after canonical transaction abort")
    before = await native_snapshot(page)
    guard_before = await read_guard(page)
    await page.evaluate("()=>{__storageStress.writes=[];__storageStress.notices=[];__storageStress.guardAborts=[];__storageStress.abortGuardPut=1}")
    await submit(page, "log"); await wait_feedback(page, polling=100)
    aborts = await page.evaluate("__storageStress.guardAborts")
    h.record["canonical_commit_aborts"] = aborts
    h.check("The real canonical transaction abort occurs after a native main-record write",
            len(aborts) == 1 and {"method":"setItem","key":MAIN} in aborts[0]["nativeWritesBeforeAbort"])
    h.check("An aborted canonical commit restores all local keys and the prior committed guard",
            await native_snapshot(page) == before and await read_guard(page) == guard_before)
    h.check("Canonical commit failure restores live records and exact entered form values",
            await page.evaluate("s") == json.loads(before[MAIN]) and await values(page, "log", entered) == entered)
    h.check("An aborted canonical commit reports failure without acknowledging a save",
            not await page.evaluate("__storageStress.notices.includes('Session saved')") and await feedback(page))
    await submit(page, "log"); await wait_acknowledged(page)
    final = await native_snapshot(page)
    logs = json.loads(final[MAIN])["logs"]
    guard_after = await read_guard(page)
    h.check("Retry after a canonical abort commits one copy and advances the durable revision",
            len(logs) == 3 and sum(log["notes"] == entered["notes"] for log in logs) == 1
            and sum(log["notes"] == "Canonical baseline save" for log in logs) == 1
            and sum(log["id"] == "stress-baseline" for log in logs) == 1
            and guard_after["revision"] != guard_before["revision"]
            and guard_after["values"] == [final[key] for key in KEYS])


async def fault(page, key, method="setItem"):
    await page.evaluate("({key,method})=>{__storageStress.faults[method+':'+key]=1;__storageStress.notices=[]}",
                        {"key": key, "method": method})


async def main_quota_retry(h):
    page = await h.page(); await seed(page)
    entered = await manual_run(page, "Retry this one actual run")
    before = await snapshot(page)
    await fault(page, MAIN); await submit(page, "log"); await wait_feedback(page)
    h.check("Main-record write failure preserves every durable key", await snapshot(page) == before)
    h.check("Failed log mutation rolls back memory and retains the entered form",
            await page.evaluate("s") == json.loads(before[MAIN]) and await values(page, "log", entered) == entered)
    h.check("The quota failure was actually injected", await page.evaluate("__storageStress.injected") == 1)
    await submit(page, "log")
    await wait_saved(page, "JSON.parse(localStorage.getItem('stride-summit-v1')).logs.some(log=>log.notes==='Retry this one actual run')")
    logs = (await state(page))["logs"]
    h.check("Retry saves exactly one copy and preserves the baseline", len(logs) == 2 and sum(log["notes"] == entered["notes"] for log in logs) == 1)


async def draft_quota_retry(h):
    page = await h.page(); await seed(page, draft=True)
    await act(page, "resumeDraft")
    entered = {"reps":"7","load":"11","unit":"kg","rpe":"7"}
    await fill(page, "guided-set", entered)
    before = await snapshot(page); prior = json.loads(before[DRAFT])["draft"]
    await fault(page, DRAFT); await submit(page, "guided-set"); await wait_feedback(page)
    h.check("Failed set persistence leaves the exact durable draft unchanged", await snapshot(page) == before)
    h.check("Failed set persistence does not advance the live draft or erase typed values",
            await page.evaluate("workoutDraft") == prior and await values(page, "guided-set", entered) == entered)
    await submit(page, "guided-set")
    await wait_saved(page, "JSON.parse(localStorage.getItem('stride-summit-draft-v2')).draft.records.length>=2")
    records = json.loads((await snapshot(page))[DRAFT])["draft"]["records"]
    h.check("Retry records the performed set once without duplicating it",
            records == prior["records"] + [{"exercise":"Goblet squat","reps":7,"load":11,"unit":"kg","rpe":7}])


async def timer_quota_retry(h):
    page = await h.page(); await seed(page, timer="running")
    await act(page, "enduranceResume")
    entered = {"distance":"2.37","minutes":"27.4","notes":"Keep actual results during timer failure"}
    await fill(page, "log", entered)
    before = await snapshot(page); timer = json.loads(before[TIMER])
    await fault(page, TIMER); await act(page, "enduranceToggle", "stress-running"); await wait_feedback(page)
    h.check("Failed timer pause preserves durable and live running state",
            await snapshot(page) == before and await page.evaluate("enduranceTimer") == timer
            and await page.locator('[data-action="enduranceToggle"]').inner_text() == "Pause timer")
    h.check("Timer failure preserves actual workout inputs", await values(page, "log", entered) == entered)
    await act(page, "enduranceToggle", "stress-running")
    await wait_saved(page, "JSON.parse(localStorage.getItem('stride-endurance-timer-v1')).started===null")
    paused = json.loads((await snapshot(page))[TIMER])
    h.check("Retry pauses once without resetting elapsed time", paused["elapsed"] >= timer["elapsed"] and paused["elapsed"] < timer["elapsed"] + 120000)
    await page.reload(wait_until="domcontentloaded"); await act(page, "enduranceResume")
    h.check("The paused timer remains exact after reload", await page.evaluate("enduranceTimer") == paused)


async def reset_failure_rollback(h):
    page = await h.page(); await seed(page, draft=True, timer="paused")
    await act(page, "tab", "Profile")
    before = await snapshot(page)
    await fault(page, MAIN); await act(page, "reset"); await wait_feedback(page)
    h.check("Failed reset preserves history, unfinished sets, and timer together", await snapshot(page) == before)
    h.check("Failed reset restores live draft and timer state",
            await page.evaluate("workoutDraft") == json.loads(before[DRAFT])["draft"]
            and await page.evaluate("enduranceTimer") == json.loads(before[TIMER]))
    await page.reload(wait_until="domcontentloaded")
    h.check("Both unfinished sessions remain recoverable after failed reset",
            await page.locator('[data-action="resumeDraft"]').is_visible()
            and await page.locator('[data-action="enduranceResume"]').is_visible())


async def interrupted_restore(h):
    page = await h.page(); await seed(page)
    replacement = await state(page); replacement["profile"]["name"] = "Imported older fixture"
    await page.evaluate("""() => {
      const original=File.prototype.text;
      File.prototype.text=function(...args) {
        if(this.name!=='stress-delayed-restore.json')return original.apply(this,args);
        __storageStress.fileWaiting=true;
        return new Promise((resolve,reject)=>{__storageStress.releaseFile=()=>original.apply(this,args).then(resolve,reject)});
      };
    }""")
    await act(page, "tab", "Profile")
    picker = await reveal(page.locator('#restore input[type="file"]'))
    await picker.set_input_files({"name":"stress-delayed-restore.json", "mimeType":"application/json", "buffer":json.dumps(replacement).encode()})
    await submit(page, "restore")
    await page.wait_for_function("__storageStress.fileWaiting===true")
    await manual_run(page, "Saved while restore was reading")
    await submit(page, "log")
    await wait_saved(page, "JSON.parse(localStorage.getItem('stride-summit-v1')).logs.some(log=>log.notes==='Saved while restore was reading')")
    after_edit = await snapshot(page)
    await page.evaluate("()=>__storageStress.releaseFile()")
    await wait_feedback(page)
    h.check("An interrupted restore cannot overwrite a newer same-window edit", await snapshot(page) == after_edit)
    h.check("Stale restore is disclosed and its older profile is not applied",
            (await state(page))["profile"]["name"] != replacement["profile"]["name"] and await feedback(page))


async def reset_cleanup_failure_rollback(h):
    page = await h.page(); await seed(page, draft=True, timer="paused")
    await act(page, "tab", "Profile")
    before = await snapshot(page)
    await page.evaluate("()=>{__storageStress.writes=[]}")
    await fault(page, TIMER, "removeItem"); await act(page, "reset"); await wait_feedback(page)
    traces = await page.evaluate("__storageStress.writes")
    h.record["compensated_native_writes"] = traces
    h.check("The injected cleanup failure follows real main-record and draft writes",
            traces[:2] == [{"method":"setItem","key":MAIN},{"method":"removeItem","key":DRAFT}]
            and await page.evaluate("__storageStress.injected") == 1)
    h.check("Failed third-key cleanup compensates every earlier durable write", await snapshot(page) == before)
    h.check("Compensation also restores the exact live workout and timer",
            await page.evaluate("s") == json.loads(before[MAIN])
            and await page.evaluate("workoutDraft") == json.loads(before[DRAFT])["draft"]
            and await page.evaluate("enduranceTimer") == json.loads(before[TIMER]))
    await act(page, "reset")
    await wait_saved(page, "JSON.parse(localStorage.getItem('stride-summit-v1')).plans.length===0 && localStorage.getItem('stride-summit-draft-v2')===null && localStorage.getItem('stride-endurance-timer-v1')===null")
    after = await state(page)
    h.check("Retry after compensated failure clears the intended synthetic data once",
            not after["plans"] and not after["logs"] and (await snapshot(page))[DRAFT] is None
            and (await snapshot(page))[TIMER] is None)


async def rapid_workout_actions(h):
    page = await h.page(); await seed(page, baseline_log=False)
    await act(page, "tab", "Train"); await act(page, "guided", "stress-strength")
    expected = []
    for index in range(4):
        exercise = await page.locator("#current-exercise").inner_text()
        entered = {"reps":str(6+index),"load":str(10+index*2),"unit":"kg","rpe":"7"}
        await fill(page, "guided-set", entered)
        await page.locator("#guided-set").evaluate("form=>{form.requestSubmit();form.requestSubmit();form.requestSubmit()}")
        await page.wait_for_function("count=>JSON.parse(localStorage.getItem('stride-summit-draft-v2')).draft.records.length>=count", arg=index+1)
        expected.append({"exercise":exercise,"reps":6+index,"load":10+index*2,"unit":"kg","rpe":7})
        records = json.loads((await snapshot(page))[DRAFT])["draft"]["records"]
        h.check(f"Burst submission at set {index+1} records exactly one actual set", records == expected)
    finish = await reveal(page.locator('[data-action="finishGuided"]'))
    await finish.evaluate("button=>{button.click();button.click();button.click()}")
    await wait_saved(page, "JSON.parse(localStorage.getItem('stride-summit-v1')).logs.length>0 && localStorage.getItem('stride-summit-draft-v2')===null")
    logs = (await state(page))["logs"]
    h.check("Burst finish saves one exact partial workout without marking the plan complete",
            len(logs) == 1 and logs[0]["sets"] == expected and "planSlot" not in logs[0])


CASES = [simultaneous_logs, simultaneous_sets, timer_resume_reset_race,
         stale_storage_reader, canonical_commit_abort,
         main_quota_retry, draft_quota_retry, timer_quota_retry,
         reset_failure_rollback, reset_cleanup_failure_rollback,
         interrupted_restore, rapid_workout_actions]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


async def run(url, report):
    failures = []
    async with async_playwright() as playwright:
        for engine, device in (("chromium","Pixel 7"),("webkit","iPhone 13")):
            engine_report = {"status":"failed","device":device,"cases":{}}
            report["engines"][engine] = engine_report
            browser = await getattr(playwright, engine).launch()
            try:
                for case in CASES:
                    record = {"status":"failed","checks":[],"page_errors":[]}
                    engine_report["cases"][case.__name__] = record
                    options = {key:value for key,value in playwright.devices[device].items() if key!="default_browser_type"}
                    context = await browser.new_context(**options, timezone_id="UTC", service_workers="block")
                    await context.add_init_script(PROBE)
                    harness = Harness(context,url,record,report["checks"],engine)
                    try:
                        await asyncio.wait_for(case(harness), timeout=90)
                        assert not record["page_errors"], record["page_errors"]
                        record["status"] = "passed"
                    except Exception as error:
                        record["error_type"] = type(error).__name__
                        record["error"] = str(error) or repr(error)
                        # Include early barrier/cleanup failures as well as the
                        # post-release waiters; diagnostics never replace checks.
                        record["failure_windows"] = await harness.race_diagnostics(context.pages)
                        failures.append(engine+": "+case.__name__+": "+record["error_type"]+": "+record["error"])
                        print("FAIL "+failures[-1],flush=True)
                    finally:
                        await context.close()
                if all(case["status"]=="passed" for case in engine_report["cases"].values()):
                    engine_report["status"]="passed"
            finally:
                await browser.close()
    return failures


def main():
    server = None
    url = SITE_URL.rstrip("/")+"/" if SITE_URL else ""
    if not url:
        server = ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=str(ROOT)))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
    report = {"site":url,"mode":"production" if SITE_URL else "predeployment","status":"failed",
              "expected_commit":EXPECTED_SHA,"physical_devices":False,"synthetic_data_only":True,
              "remote_load_test":False,"maximum_concurrent_windows":3,"engines":{},"checks":[]}
    failures = []
    try:
        failures = asyncio.run(run(url,report))
        if not failures:
            report["status"]="passed"
    except Exception as error:
        report["error"]=str(error)
        failures.append("Test infrastructure: "+str(error))
    finally:
        report["assertions_passed"]=len(report["checks"])
        report["checked_at"]=datetime.now(timezone.utc).isoformat()
        REPORT_PATH.parent.mkdir(parents=True,exist_ok=True)
        REPORT_PATH.write_text(json.dumps(report,indent=2)+"\n")
        if server:
            server.shutdown()
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"Storage stress PASS: {len(report['checks'])} checks; report {REPORT_PATH}",flush=True)


if __name__ == "__main__":
    main()
