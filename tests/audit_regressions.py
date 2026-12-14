"""Adversarial training regressions, using synthetic isolated browser profiles.

Run locally with ``python3 tests/audit_regressions.py``. Set SITE_URL for the
published app; EXPECTED_RELEASE_SHA optionally enforces its running version.
Chromium and WebKit are browser tests, not physical-device acceptance.
"""

from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import threading

from playwright.sync_api import sync_playwright
from ui_helpers import open_panel, reveal, wait_local_writes


ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = Path(os.environ.get("AUDIT_REPORT_PATH", ROOT / "audit-results" / "audit-regressions.json"))
SITE_URL = os.environ.get("SITE_URL", "").strip()
EXPECTED_SHA = os.environ.get("EXPECTED_RELEASE_SHA")

# Keep the calendar on Wednesday while allowing elapsed timers to run normally.
CLOCK_OFFSET_MS = int((datetime(2026, 12, 9, 12, tzinfo=timezone.utc)
                       - datetime.now(timezone.utc)).total_seconds() * 1000)
CLOCK_SCRIPT = """(() => {
  const NativeDate = Date;
  const offset = __AUDIT_OFFSET_MS__;
  class AuditDate extends NativeDate {
    constructor(...args) { super(...(args.length ? args : [NativeDate.now() + offset])); }
    static now() { return NativeDate.now() + offset; }
  }
  window.Date = AuditDate;
})();""".replace("__AUDIT_OFFSET_MS__", str(CLOCK_OFFSET_MS))


def act(page, action, value=None):
    selector = f'[data-action="{action}"]'
    if value is not None:
        selector += f'[data-value="{value}"]'
    reveal(page.locator(selector).first).click()
    wait_local_writes(page)


def submit(page, form_id):
    selector = f'#{form_id} button[type="submit"], #{form_id} button:not([type]):not([data-action])'
    reveal(page.locator(selector).last).click()
    wait_local_writes(page)


def fill_form(page, form_id, values):
    for name, value in values.items():
        control = reveal(page.locator(f'#{form_id} [name="{name}"]'))
        if control.evaluate("element => element.tagName") == "SELECT":
            control.select_option(str(value))
        else:
            control.fill(str(value))


def form_values(page, form_id, names):
    return {name: page.locator(f'#{form_id} [name="{name}"]').input_value() for name in names}


def saved_state(page):
    return page.evaluate('JSON.parse(localStorage.getItem("stride-summit-v1"))')


def seed_plan(page, sport, completed_monday=False, duration=30):
    """Seed only synthetic saved data; exercise all subsequent changes through UI."""
    plan_id = page.evaluate("""({sport, completedMonday, duration}) => {
      const options = {
        Strength: {goal:'Build strength', environment:'Gym'},
        Running: {goal:'5K', environment:'Road'},
        Climbing: {goal:'Technique', environment:'Indoor bouldering'}
      };
      const data = initial();
      const plan = buildPlan({...options[sport], sport, days:3, duration,
        weeks:4, level:completedMonday ? 'Intermediate' : 'Beginner'});
      plan.id = 'audit-' + sport.toLowerCase();
      data.plans = [plan];
      if (completedMonday) data.logs.push({id:'audit-monday', sport:'Running',
        environment:'Road', date:weekDates()[0], distance:3, unit:'mi', minutes:30,
        incline:0, elevation:0, rpe:5, planId:plan.id, planWeek:0, planSlot:0});
      localStorage.setItem(KEY, JSON.stringify(data));
      localStorage.removeItem(DRAFT_KEY);
      localStorage.removeItem(ENDURANCE_KEY);
      return plan.id;
    }""", {"sport": sport, "completedMonday": completed_monday, "duration": duration})
    page.reload(wait_until="domcontentloaded")
    page.locator('nav [data-value="Train"]').wait_for()
    return plan_id


def pending_calendar(page):
    open_panel(page, "weekly-calendar")
    return page.locator('#weekly-calendar [data-action="calendarStart"]').evaluate_all("""buttons => buttons.map(button => {
      const row = button.closest('.calendar-session');
      return {key:button.dataset.value,
        day:button.closest('.calendar-day').querySelector('.calendar-date strong').textContent,
        title:row.querySelector('.small').textContent.split(' · ')[0]};
    })""")


def check_start_destination(page, plan_id, expected, check, label):
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    key_id, week, slot = expected["key"].rsplit(":", 2)
    actual = page.evaluate("guided && ({id:guided.id, week:guided.week, slot:guided.slot})")
    check(label, actual == {"id": key_id, "week": int(week), "slot": int(slot)}
          and page.locator("#log").is_visible()
          and page.locator("#app .hero h2").first.inner_text() == expected["title"])


def calendar_order(page, check):
    plan_id = seed_plan(page, "Running", completed_monday=True)
    act(page, "tab", "Train")
    pending = pending_calendar(page)
    check("Default three-session calendar keeps remaining workouts on Wednesday and Friday",
          [entry["day"] for entry in pending] == ["Wed", "Fri"])
    check_start_destination(page, plan_id, pending[0], check,
                            "Start next follows the first pending calendar workout")
    act(page, "planOverview")
    pending = pending_calendar(page)
    moved_key = pending[0]["key"]
    act(page, "calendarMove", moved_key)
    act(page, "calendarPlace", moved_key + "|6")
    reordered = pending_calendar(page)
    check("Moving Wednesday to Sunday leaves Friday next and preserves the other date",
          [entry["day"] for entry in reordered] == ["Fri", "Sun"]
          and reordered[0]["key"] != moved_key and reordered[1]["key"] == moved_key)
    check_start_destination(page, plan_id, reordered[0], check,
                            "Start next follows calendar chronology after a user move")


def calendar_prescribed_duration(page, check):
    plan_id = seed_plan(page, "Running", duration=60)
    act(page, "tab", "Train")
    open_panel(page, "weekly-calendar")
    labels = page.locator("#weekly-calendar .calendar-session > .small").all_text_contents()
    check("Beginner 60-minute request displays the actual 30-minute prescriptions in the calendar",
          len(labels) == 3 and all(label.endswith(" · 30 min") for label in labels))
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    check("The guided beginner session duration matches the calendar's 30-minute prescription",
          page.locator('#log [name="minutes"]').input_value() == "30"
          and "Target 30 min" in page.locator("#app").inner_text())


def running_input_preservation(page, check):
    plan_id = seed_plan(page, "Running")
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    values = {"date": "2026-12-08", "environment": "Trail", "distance": "2.37",
              "unit": "km", "minutes": "27.4", "incline": "3.5", "elevation": "125",
              "rpe": "6", "notes": "Synthetic audit: keep my actual running results."}
    fill_form(page, "log", values)
    for operation, expected_label in (("start", "Pause timer"), ("pause", "Resume timer"),
                                      ("resume", "Pause timer")):
        act(page, "enduranceToggle", plan_id)
        check("Actual running values survive timer " + operation,
              form_values(page, "log", values) == values
              and page.locator('[data-action="enduranceToggle"]').inner_text() == expected_label)
    submit(page, "log")
    log = saved_state(page)["logs"][-1]
    check("Saved running record contains the user's actual values, not prescription defaults",
          log["date"] == values["date"] and log["environment"] == "Trail"
          and log["distance"] == 2.37 and log["unit"] == "km" and log["minutes"] == 27.4
          and log["incline"] == 3.5 and log["elevation"] == 125 and log["rpe"] == 6
          and log["notes"] == values["notes"])


def strength_input_preservation(page, check):
    plan_id = seed_plan(page, "Strength")
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    values = {"reps": "11", "load": "17.5", "unit": "kg", "rpe": "9"}
    fill_form(page, "guided-set", values)
    for action, operation in (("guideMotion", "starting movement animation"),
                              ("exerciseSwap", "opening exercise choices"),
                              ("exerciseSwap", "closing exercise choices"),
                              ("guideMotion", "stopping movement animation")):
        act(page, action)
        check("Typed strength values survive " + operation,
              form_values(page, "guided-set", values) == values)
    submit(page, "guided-set")
    recorded = page.evaluate("workoutDraft.records[0]")
    check("Completed set retains the entered reps, load, unit, and effort",
          recorded["reps"] == 11 and recorded["load"] == 17.5
          and recorded["unit"] == "kg" and recorded["rpe"] == 9)
    submit(page, "guided-set")
    check("A new exercise does not inherit unsubmitted load and effort from the prior exercise",
          page.locator("#current-exercise").inner_text() == "Dumbbell bench press"
          and page.locator('#guided-set [name="load"]').input_value() == ""
          and page.locator('#guided-set [name="rpe"]').input_value() == "")


def strength_delete_protection(page, check):
    plan_id = seed_plan(page, "Strength")
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    fill_form(page, "guided-set", {"reps": "6", "load": "10", "rpe": "7"})
    submit(page, "guided-set")
    before = page.evaluate("JSON.parse(localStorage.getItem(DRAFT_KEY)).draft")
    act(page, "planOverview")
    act(page, "start", "Strength")
    # Any generic deletion confirmation is cancelled. The active-work guard
    # must still direct the user to the saved workout rather than strand it.
    act(page, "deletePlan", plan_id)
    after = page.evaluate("JSON.parse(localStorage.getItem(DRAFT_KEY)).draft")
    check("Attempted plan deletion keeps the plan and exact performed-set draft",
          any(plan["id"] == plan_id for plan in saved_state(page)["plans"])
          and after == before and saved_state(page)["logs"] == [])
    check("Active strength deletion returns to the resumable workout instead of orphaning sets",
          page.locator("#guided-set").is_visible()
          and page.locator('[data-action="finishGuided"]').is_visible())
    page.reload(wait_until="domcontentloaded")
    act(page, "resumeDraft")
    check("The protected draft remains recoverable after reload",
          page.evaluate("workoutDraft.records") == before["records"]
          and page.locator("#guided-set").is_visible())


def timer_mutation_protection(page, check):
    plan_id = seed_plan(page, "Running")
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    act(page, "enduranceToggle", plan_id)
    before = page.evaluate("({id:enduranceTimer.id,week:enduranceTimer.week,slot:enduranceTimer.slot,started:enduranceTimer.started})")
    for action in ("advance", "deletePlan"):
        act(page, "planOverview")
        act(page, "start", "Running")
        act(page, action, plan_id)
        after = page.evaluate("enduranceTimer && ({id:enduranceTimer.id,week:enduranceTimer.week,slot:enduranceTimer.slot,started:enduranceTimer.started})")
        plans = saved_state(page)["plans"]
        check("Active timer blocks " + action + " without losing the plan, week, or timer",
              any(plan["id"] == plan_id and plan["currentWeek"] == 0 for plan in plans)
              and after == before)
        check("Blocked " + action + " returns to the active timed workout",
              page.locator("#log").is_visible()
              and page.locator('[data-action="enduranceToggle"]').inner_text() == "Pause timer")


def set_keyboard_focus(page, check):
    plan_id = seed_plan(page, "Strength")
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    fill_form(page, "guided-set", {"reps": "6", "load": "10", "rpe": "7"})
    submit(page, "guided-set")
    focus = page.evaluate("""() => {
      const element = document.activeElement;
      return {heading:/^H[1-6]$/.test(element.tagName) || element.getAttribute('role')==='heading',
        text:element.textContent.trim(), inApp:!!element.closest('#app'),
        visible:!!element.getClientRects().length};
    }""")
    check("Completing a set focuses the visible new rest or exercise heading",
          focus["heading"] and focus["inApp"] and focus["visible"]
          and ("rest" in focus["text"].lower() or "goblet squat" in focus["text"].lower()))
    page.keyboard.press("Tab")
    continuation = page.evaluate("""() => {
      const element = document.activeElement;
      return !!element.closest('#app') && /^(BUTTON|INPUT|SELECT|A|SUMMARY|TEXTAREA)$/.test(element.tagName)
        && !element.matches('[data-action="planOverview"], [data-action="tab"]');
    }""")
    check("The next Tab continues workout controls instead of restarting at Back to My Plan", continuation)


def backup_calendar_dates(page, check):
    outcomes = page.evaluate("""() => {
      const accepts = (date, field) => {
        const data = initial();
        data[field] = field === 'checks' ? [{date,energy:'Okay',soreness:'None',sleep:7}]
          : [{date,weight:75,unit:'kg'}];
        try { validateBackup(data); return true; } catch (_) { return false; }
      };
      return ['checks','measurements'].flatMap(field => ['2026-02-30','2026-02-29','2024-02-29']
        .map(date => ({field,date,accepted:accepts(date,field)})));
    }""")
    for outcome in outcomes:
        check("Backup calendar validation: " + outcome["field"] + " " + outcome["date"],
              outcome["accepted"] == (outcome["date"] == "2024-02-29"))


CASES = [calendar_order, calendar_prescribed_duration, running_input_preservation, strength_input_preservation,
         strength_delete_protection, timer_mutation_protection, set_keyboard_focus,
         backup_calendar_dates]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    server = None
    url = SITE_URL.rstrip("/") + "/" if SITE_URL else ""
    if not url:
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
    report = {"site": url, "mode": "production" if SITE_URL else "predeployment",
              "status": "failed", "physical_devices": False, "synthetic_data_only": True,
              "expected_commit": EXPECTED_SHA, "clock_anchor": "2026-12-09T12:00:00Z",
              "engines": {}, "checks": []}
    failures = []
    try:
        with sync_playwright() as playwright:
            for engine, device in (("chromium", "Pixel 7"), ("webkit", "iPhone 13")):
                engine_report = {"device": device, "status": "failed", "cases": {}}
                report["engines"][engine] = engine_report
                browser = getattr(playwright, engine).launch()
                try:
                    for case in CASES:
                        case_report = {"status": "failed", "checks": [], "page_errors": [], "dialogs": []}
                        engine_report["cases"][case.__name__] = case_report
                        options = {key: value for key, value in playwright.devices[device].items()
                                   if key != "default_browser_type"}
                        context = browser.new_context(**options, timezone_id="UTC")
                        context.add_init_script(CLOCK_SCRIPT)
                        page = context.new_page()
                        page.set_default_timeout(12000)
                        page.on("pageerror", lambda error, target=case_report: target["page_errors"].append(str(error)))

                        def dismiss_dialog(dialog, target=case_report):
                            target["dialogs"].append(dialog.message)
                            dialog.dismiss()

                        page.on("dialog", dismiss_dialog)

                        def check(label, condition, target=case_report):
                            if not condition:
                                raise AssertionError(label)
                            target["checks"].append(label)
                            report["checks"].append(engine + ": " + label)
                            print(engine + ": " + label + " PASS", flush=True)

                        try:
                            response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
                            assert response and response.ok, "Application did not load successfully"
                            page.locator('nav [data-value="Train"]').wait_for()
                            observed = page.evaluate("window.STRIDE_APP_VERSION || null")
                            case_report["running_commit"] = observed
                            if SITE_URL and EXPECTED_SHA:
                                assert observed == EXPECTED_SHA, f"Expected running commit {EXPECTED_SHA}, got {observed}"
                            case(page, check)
                            assert not case_report["page_errors"], case_report["page_errors"]
                            case_report["status"] = "passed"
                        except Exception as error:
                            case_report["error"] = str(error)
                            failures.append(engine + ": " + case.__name__ + ": " + str(error))
                            print("FAIL " + failures[-1], flush=True)
                        finally:
                            context.close()
                    if all(case["status"] == "passed" for case in engine_report["cases"].values()):
                        engine_report["status"] = "passed"
                finally:
                    browser.close()
        if not failures:
            report["status"] = "passed"
    except Exception as error:
        report["error"] = str(error)
        failures.append("Test infrastructure: " + str(error))
    finally:
        report["checked_at"] = datetime.now(timezone.utc).isoformat()
        report["assertions_passed"] = len(report["checks"])
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n")
        if server:
            server.shutdown()
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"Audit regressions PASS: {len(report['checks'])} checks; report {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
