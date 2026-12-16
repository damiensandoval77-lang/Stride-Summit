"""Real UI regressions for interrupted workouts and small training details.

Synthetic isolated Chromium/WebKit profiles; never physical-device approval.
SITE_URL selects the published app. EXPECTED_RELEASE_SHA checks its identity.
"""

from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import threading

from playwright.sync_api import sync_playwright
from audit_regressions import (CLOCK_SCRIPT, act, fill_form, form_values,
                               saved_state, seed_plan, submit)
from ui_helpers import reveal, wait_local_writes


ROOT = Path(__file__).resolve().parents[1]
SITE_URL = os.environ.get("SITE_URL", "").strip()
EXPECTED_SHA = os.environ.get("EXPECTED_RELEASE_SHA")
REPORT_PATH = Path(os.environ.get("TRAINING_REPORT_PATH", ROOT / "audit-results" / "training-edges.json"))


def saved_draft(page):
    return page.evaluate("JSON.parse(localStorage.getItem(DRAFT_KEY))")


def fail_next_write(page, key):
    """One genuine browser-storage failure in an isolated synthetic profile."""
    page.evaluate("""key => {
      const original=Storage.prototype.setItem;
      Storage.prototype.setItem=function(name,value) {
        if(name===key) {
          Storage.prototype.setItem=original;
          throw new DOMException('Synthetic storage exhaustion','QuotaExceededError');
        }
        return original.call(this,name,value);
      };
    }""", key)


def skipped_strength_restart(page, check, dialogs):
    plan_id = seed_plan(page, "Strength")
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    act(page, "exerciseSwap")
    act(page, "chooseExercise", "Bodyweight squat")
    original = saved_draft(page)["draft"]
    for _ in original["exercises"]:
        act(page, "skipExercise")
    skipped = saved_draft(page)
    planned_sets = len(original["exercises"]) * original["target"]["sets"]
    check("Skipping every strength movement offers a way to restart without false completion",
          page.locator('[data-action="restartSkippedStrength"]').is_visible()
          and skipped["draft"]["records"] == []
          and skipped["draft"]["skipped"] == planned_sets
          and saved_state(page)["logs"] == [])
    page.reload(wait_until="domcontentloaded")
    act(page, "resumeDraft")
    check("A fully skipped workout remains recoverable after reloading the page",
          saved_draft(page) == skipped
          and page.locator('[data-action="restartSkippedStrength"]').is_visible())
    act(page, "restartSkippedStrength")
    check("Cancelling restart retains the exact skipped workout and saved history",
          saved_draft(page) == skipped and saved_state(page)["logs"] == [])
    dialogs["restart"] = True
    fail_next_write(page, "stride-summit-draft-v2")
    act(page, "restartSkippedStrength")
    check("A failed restart save restores the skipped draft and leaves the action available",
          saved_draft(page) == skipped and saved_state(page)["logs"] == []
          and page.locator('[data-action="restartSkippedStrength"]').is_visible()
          and "Could not save this change" in page.locator("#toast").inner_text())
    act(page, "restartSkippedStrength")
    restarted = saved_draft(page)["draft"]
    check("Restart preserves the prescription and chosen exercises while resetting only empty progress",
          restarted["target"] == original["target"]
          and restarted["exercises"] == original["exercises"]
          and restarted["sessionId"] != original["sessionId"]
          and restarted["index"] == restarted["set"] == restarted["skipped"] == 0
          and restarted["records"] == [] and saved_state(page)["logs"] == []
          and page.locator("#current-exercise").inner_text() == "Bodyweight squat")
    page.reload(wait_until="domcontentloaded")
    act(page, "resumeDraft")
    check("The restarted workout survives another reload with its new session identity",
          saved_draft(page)["draft"] == restarted and page.locator("#guided-set").is_visible())
    for _ in range(planned_sets):
        fill_form(page, "guided-set", {"reps": "6", "load": "0", "unit": "kg", "rpe": "7"})
        submit(page, "guided-set")
    act(page, "finishGuided")
    logs = saved_state(page)["logs"]
    check("Completing a restarted workout saves exactly one session for the original plan slot",
          len(logs) == 1 and logs[0]["id"] == restarted["sessionId"]
          and logs[0]["planId"] == plan_id and logs[0]["planWeek"] == 0
          and logs[0]["planSlot"] == 0 and len(logs[0]["sets"]) == planned_sets
          and saved_draft(page) is None)


def backdated_history(page, check, dialogs):
    act(page, "tab", "Train")
    act(page, "start", "Running")
    act(page, "section", "log")
    for date, distance, notes in (("2026-12-09", "2", "First recent session"),
                                   ("2026-12-01", "1", "Backfilled older session"),
                                   ("2026-12-09", "3", "Second recent session")):
        fill_form(page, "log", {"date": date, "distance": distance,
                               "minutes": "25", "notes": notes})
        submit(page, "log")
    before = saved_state(page)
    act(page, "section", "history")
    dates = page.locator('#app .item .row > .small').all_text_contents()
    check("Backfilled history sorts by performed date with latest entries first on the same date",
          dates == ["2026-12-09", "2026-12-09", "2026-12-01"]
          and "Second recent session" in page.locator("#app .item").first.inner_text())
    check("Viewing chronologically sorted history does not reorder or modify saved records",
          saved_state(page) == before)
    older_id = before["logs"][1]["id"]
    act(page, "deleteLog", older_id)
    check("Cancelling deletion from sorted history keeps the original saved records",
          saved_state(page) == before)
    dialogs["remove"] = True
    act(page, "deleteLog", older_id)
    check("Deletion from sorted history removes the selected record, not its former array position",
          saved_state(page)["logs"] == [before["logs"][0], before["logs"][2]]
          and page.locator('#app .item .row > .small').all_text_contents() == ["2026-12-09"] * 2)


def onboarding_weight_units(page, check, dialogs):
    act(page, "onboard")
    weight = page.locator('#onboard [name="bodyWeight"]')
    reveal(weight)
    unit = page.locator('#onboard [name="weightUnit"]')
    for selected, valid, invalid in (("kg", ["35", "39.9", "250"], ["34.9", "250.1"]),
                                     ("lb", ["77.2", "500", "551.1"], ["77.1", "551.2"])):
        unit.select_option(selected)
        outcomes = []
        for value in valid + invalid:
            weight.fill(value)
            outcomes.append(weight.evaluate("input => input.validity.valid"))
        weight.fill("")
        check("Onboarding accepts the supported " + selected + " range and an omitted optional weight",
              outcomes == [True] * len(valid) + [False] * len(invalid)
              and weight.evaluate("input => input.validity.valid"))
    fill_form(page, "onboard", {"weightUnit": "kg", "bodyWeight": "35", "adult": "yes"})
    fail_next_write(page, "stride-summit-v1")
    submit(page, "onboard")
    check("A failed onboarding save preserves kilogram inputs and their matching native bounds",
          page.locator('#onboard [name="weightUnit"]').input_value() == "kg"
          and page.locator('#onboard [name="bodyWeight"]').input_value() == "35"
          and page.locator('#onboard [name="bodyWeight"]').evaluate("input => input.validity.valid")
          and page.evaluate("s.plans.length") == 0)
    submit(page, "onboard")
    check("Retrying the valid lower kilogram boundary creates the program with the exact weight",
          len(saved_state(page)["plans"]) == 1
          and saved_state(page)["profile"]["nutritionWeight"] == 35)
    act(page, "planOverview")
    act(page, "onboard")
    fill_form(page, "onboard", {"weightUnit": "lb", "bodyWeight": "551.1", "adult": "yes"})
    submit(page, "onboard")
    check("The supported upper pound boundary saves its correctly converted kilogram value",
          len(saved_state(page)["plans"]) == 2
          and abs(saved_state(page)["profile"]["nutritionWeight"] - 551.1 / 2.20462262) < 1e-9)


def jump_clock(page, hours):
    """Advance the wall clock while real browser timers continue normally."""
    page.evaluate("""hours => {
      const PreviousDate=Date,anchor=Date.now()+hours*3600000,started=performance.now();
      class LaterDate extends PreviousDate {
        constructor(...args) { super(...(args.length?args:[anchor+performance.now()-started])); }
        static now() { return anchor+performance.now()-started; }
      }
      window.Date=LaterDate;
    }""", hours)


def timer_limit(page, check, sport, background, clear_guided=False):
    plan_id = seed_plan(page, sport)
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    values = {"grade": "V2", "attempts": "7", "completed": "3", "minutes": "37",
              "notes": "Preserve actual climbing results at timer limit."} if sport == "Climbing" else None
    if values:
        fill_form(page, "log", values)
    act(page, "enduranceToggle", plan_id)
    original = page.evaluate("JSON.parse(localStorage.getItem(ENDURANCE_KEY))")
    if background:
        if clear_guided:
            act(page, "tab", "Train")
            check("Returning to My Plan leaves the timer running without an active guided screen",
                  page.evaluate("guided===null && !!enduranceTimer.started"))
        act(page, "tab", "Profile")
        reveal(page.locator('#profile [name="name"]')).fill("Unsaved profile detail")
    jump_clock(page, 25)
    page.wait_for_function("""() => {
      const timer=JSON.parse(localStorage.getItem(ENDURANCE_KEY));
      return timer && timer.started===null && timer.elapsed===86400000;
    }""", timeout=10000)
    wait_local_writes(page)
    capped = page.evaluate("JSON.parse(localStorage.getItem(ENDURANCE_KEY))")
    check(sport + " timer stops and persists at 24 hours " + ("while another screen is open" if background else "on the workout screen"),
          capped["target"] == original["target"] and capped["id"] == original["id"]
          and capped["week"] == original["week"] and capped["slot"] == original["slot"]
          and capped["elapsed"] == 86400000 and capped["started"] is None
          and saved_state(page)["logs"] == [])
    if background:
        check("Automatic background timer stopping does not discard another screen's unsaved form",
              page.locator('#profile [name="name"]').input_value() == "Unsaved profile detail"
              and saved_state(page)["profile"]["name"] == "")
        page.reload(wait_until="domcontentloaded")
        act(page, "enduranceResume")
        check("The capped timer remains recoverable after a reload without restarting its clock",
              page.evaluate("JSON.parse(localStorage.getItem(ENDURANCE_KEY))") == capped
              and page.locator("#endurance-clock").inner_text() == "1440:00")
    else:
        check("Automatic foreground timer stopping retains actual workout results already typed",
              form_values(page, "log", values) == values)
    check(sport + " at the timer limit offers save/reset guidance instead of an ineffective resume button",
          page.get_by_text("Timer stopped at 24 hours. Save your actual results or reset the timer.", exact=True).is_visible()
          and page.locator('[data-action="enduranceToggle"]').count() == 0
          and page.locator('[data-action="enduranceReset"]').is_visible())
    if background:
        act(page, "enduranceUse")
        check("Using the capped timer enters only a valid running-duration value",
              page.locator('#log [name="minutes"]').input_value() == "1440")
        fill_form(page, "log", {"distance": "2.37", "minutes": "27.4"})
    submit(page, "log")
    logs = saved_state(page)["logs"]
    check(sport + " saves only the confirmed actual duration and clears the finished timer",
          len(logs) == 1 and logs[0]["minutes"] == (27.4 if background else 37)
          and logs[0]["planId"] == plan_id
          and page.evaluate("localStorage.getItem(ENDURANCE_KEY)") is None)


def background_running_limit(page, check, dialogs):
    timer_limit(page, check, "Running", True)


def background_running_after_plan_navigation(page, check, dialogs):
    timer_limit(page, check, "Running", True, clear_guided=True)


def foreground_climbing_limit(page, check, dialogs):
    timer_limit(page, check, "Climbing", False)


def daily_coaching_preserves_plan(page, check, dialogs):
    check("Empty profile does not invent a coaching plan",
          page.locator("#today-coach").count() == 0)
    plan_id = seed_plan(page, "Strength")
    before = saved_state(page)
    check("Coaching uses current program and treats missing recovery data as unknown",
          page.locator("#today-coach").is_visible()
          and "readiness unknown" in page.locator("#coach-recovery").inner_text()
          and "0 of 3" in page.locator("#coach-progress").inner_text()
          and page.locator("#today-action [data-action]").count() == 1
          and saved_state(page) == before)
    fill_form(page, "recovery", {"energy": "Low", "soreness": "High", "sleep": "4"})
    submit(page, "recovery")
    check("Low recovery takes priority over makeup training without changing the plan",
          page.locator("#coach-focus").inner_text() == "Recovery comes first"
          and "Low recovery reported" in page.locator("#coach-recovery").inner_text()
          and saved_state(page)["plans"] == before["plans"]
          and saved_state(page)["logs"] == before["logs"])
    fill_form(page, "recovery", {"energy": "Okay", "soreness": "None", "sleep": "8"})
    submit(page, "recovery")
    check("A normal check-in is recorded rather than presented as a measured readiness score",
          page.locator("#coach-recovery").inner_text() == "Recovery check-in recorded"
          and page.locator("#coach-focus").inner_text() != "Recovery comes first"
          and saved_state(page)["plans"] == before["plans"])
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    original = saved_draft(page)
    check("A guided strength draft exists before returning to Today", original is not None)
    page.reload(wait_until="domcontentloaded")
    check("Daily coaching respects the frozen target and the existing resume action",
          page.locator("#coach-focus").inner_text() == "Continue your saved session"
          and page.locator("#today-action [data-action=resumeDraft]").is_visible()
          and saved_draft(page) == original)
    fill_form(page, "recovery", {"energy": "Low", "soreness": "High", "sleep": "4"})
    submit(page, "recovery")
    check("Recovery changes do not rewrite an interrupted workout",
          page.locator("#coach-focus").inner_text() == "Continue your saved session"
          and "Low recovery reported" in page.locator("#coach-recovery").inner_text()
          and saved_draft(page) == original
          and saved_state(page)["logs"] == [])


def personalized_start_and_benchmarks(page, check, dialogs):
    act(page, "onboard")
    check("New plan defaults to the actual local start date",
          page.locator('#onboard [name="startDate"]').input_value() == page.evaluate("today()"))
    fill_form(page, "onboard", {"goal": "Build strength", "level": "Intermediate",
                                "environment": "Gym", "days": "5", "duration": "60",
                                "weeks": "4", "adult": "yes"})
    page.locator('#training-options > summary').click()
    page.locator('#onboard #strength-benchmarks summary').click()
    fill_form(page, "onboard", {"benchmark_bench": "185", "benchmarkReps_bench": "1",
                                "benchmarkUnit_bench": "lb", "benchmark_squat": "225",
                                "benchmarkReps_squat": "1", "benchmarkUnit_squat": "lb",
                                "benchmark_deadlift": "315", "benchmarkReps_deadlift": "1",
                                "benchmarkUnit_deadlift": "lb"})
    submit(page, "onboard")
    state = saved_state(page)
    plan = state["plans"][-1]
    check("Onboarding saves the start date and all entered lifting benchmarks",
          state["profile"]["trainingWeekStart"] == page.evaluate("today()")
          and plan["startsOn"] == page.evaluate("today()")
          and state["profile"]["strengthBenchmarks"]["bench"]["load"] == 185
          and set(plan["barbellLifts"]) == {"bench", "squat", "deadlift"})
    check("Wednesday starts the five-day plan without a fictitious rest day",
          page.evaluate("calendarEntries().dates[0]===today() && calendarEntries().items.filter(x=>x.day>=0).length===5 && calendarEntries().items.some(x=>x.day===0)")
          and "Rest" not in page.locator("#coach-focus").inner_text())
    act(page, "planOverview")
    check("The first day of the visible calendar is Wednesday",
          page.locator(".week-grid .day").first.get_attribute("aria-label").startswith("Wed ")
          and page.locator(".week-grid .day").first.locator("span").inner_text() == "Lift")
    act(page, "guided", plan["id"])
    check("Guided workout actually uses the known squat benchmark",
          page.locator("#current-exercise").inner_text() == "Barbell squat"
          and float(page.locator('#guided-set [name="load"]').input_value()) == 155
          and page.locator('#guided-set [name="unit"]').input_value() == "lb")
    page.reload(wait_until="domcontentloaded")
    act(page, "resumeDraft")
    check("Reload retains the barbell workout draft and initial suggestion",
          page.locator("#current-exercise").inner_text() == "Barbell squat"
          and float(page.locator('#guided-set [name="load"]').input_value()) == 155)


def quick_start(page, check, dialogs):
    act(page, "onboard")
    check("Six visible plan inputs plus adult confirmation",
          page.locator('#onboard :is(select,input):visible').count() == 7)
    fill_form(page,"onboard",{"days":"4","duration":"45"})
    act(page, "onboardSport", "Running")
    check("Running hides lifting controls and keeps available time",
          page.locator('#strength-benchmarks').is_hidden()
          and page.locator('#onboard [name=duration]').input_value()=="45")
    act(page, "onboardSport", "Strength")
    fill_form(page,"onboard",{"adult":"yes","priority":"Chest","includeMeals":"Training only"})
    submit(page,"onboard")
    check("Training-only starts today and preserves the selected focus",
          saved_state(page)["mealPlan"]==[] and saved_state(page)["plans"][0]["priority"]=="Chest"
          and page.locator('#today-action [data-action=calendarStart]').is_visible())
    act(page, "calendarStart")
    check("Direct start exposes one exercise plus optional explanation",
          page.locator('#current-exercise').count()==1 and page.get_by_text("Why am I doing this?",exact=True).count()==1)
    act(page, "exerciseSwap")
    act(page, "chooseExercise")
    check("Equipment swap stays temporary", not saved_state(page)["profile"].get("avoidMoves"))
    act(page, "exerciseSwap")
    before=page.locator('#current-exercise').inner_text()
    act(page, "avoidMove")
    check("Dislike saves a replacement",before in saved_state(page)["profile"]["avoidMoves"]
          and page.locator('#current-exercise').inner_text()!=before)
    act(page, "planOverview")
    act(page, "restoreMove")
    check("Restoring a movement clears its avoidance",saved_state(page)["profile"]["avoidMoves"]==[])


CASES = [quick_start, personalized_start_and_benchmarks, daily_coaching_preserves_plan, skipped_strength_restart, backdated_history, onboarding_weight_units,
         background_running_limit, background_running_after_plan_navigation,
         foreground_climbing_limit]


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
                        result = {"status": "failed", "checks": [], "page_errors": [], "dialogs": []}
                        engine_report["cases"][case.__name__] = result
                        options = {key: value for key, value in playwright.devices[device].items()
                                   if key != "default_browser_type"}
                        context = browser.new_context(**options, timezone_id="UTC")
                        context.add_init_script(CLOCK_SCRIPT)
                        page = context.new_page()
                        page.set_default_timeout(12000)
                        page.on("pageerror", lambda error, target=result: target["page_errors"].append(str(error)))
                        policy = {"restart": False, "remove": False}

                        def dialog_handler(dialog, choices=policy, target=result):
                            message = dialog.message
                            target["dialogs"].append(message)
                            accept = (message.startswith("Skip the remaining sets of this exercise?")
                                      or message.startswith("Restart this skipped workout?") and choices["restart"]
                                      or message.startswith("Remove this item?") and choices["remove"])
                            dialog.accept() if accept else dialog.dismiss()

                        page.on("dialog", dialog_handler)

                        def check(label, condition, target=result):
                            if not condition:
                                raise AssertionError(label)
                            target["checks"].append(label)
                            report["checks"].append(engine + ": " + label)
                            print(engine + ": " + label + " PASS", flush=True)

                        try:
                            response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
                            assert response and response.ok, "Application did not load successfully"
                            page.locator('nav [data-value="Train"]').wait_for()
                            result["running_commit"] = page.evaluate("window.STRIDE_APP_VERSION || null")
                            if SITE_URL and EXPECTED_SHA:
                                assert result["running_commit"] == EXPECTED_SHA, result["running_commit"]
                            case(page, check, policy)
                            assert not result["page_errors"], result["page_errors"]
                            result["status"] = "passed"
                        except Exception as error:
                            result["error"] = str(error)
                            failures.append(engine + ": " + case.__name__ + ": " + str(error))
                            print("FAIL " + failures[-1], flush=True)
                        finally:
                            context.close()
                    if all(result["status"] == "passed" for result in engine_report["cases"].values()):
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
    print(f"Training edge regressions PASS: {len(report['checks'])} checks; report {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
