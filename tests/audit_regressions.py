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
    targets = page.evaluate("s.plans[0].weeks[0].sessions.map((_, slot) => prescription(s.plans[0], 0, slot))")
    check("A beginner's 60-minute availability produces varied, bounded calendar sessions",
          len(labels) == 3 and len({target["minutes"] for target in targets}) >= 2
          and all(10 <= target["minutes"] <= 30 for target in targets)
          and labels == [target["name"] + " · " + str(target["minutes"]) + " min" for target in targets])
    act(page, "tab", "Train")
    act(page, "guided", plan_id)
    check("The guided beginner duration matches the calendar's actual first prescription",
          page.locator('#log [name="minutes"]').input_value() == str(targets[0]["minutes"])
          and "Target " + str(targets[0]["minutes"]) + " min" in page.locator("#app").inner_text())


def marathon_guided_variety(page, check):
    """Use the real builder and every visible calendar Start control for this plan."""
    act(page, "tab", "Train")
    act(page, "start", "Running")
    check("The marathon option states its foundation scope before generation",
          page.locator('#plan [name="goal"] option[value="Marathon"]').inner_text() == "Marathon foundation")
    fill_form(page, "plan", {"goal": "Marathon", "level": "Beginner", "environment": "Road",
                             "days": 3, "duration": 60, "weeks": 12})
    submit(page, "plan")
    plan = saved_state(page)["plans"][0]
    act(page, "planOverview")
    card = page.locator(".plan-summary").filter(has_text="Running")
    check("The saved marathon program shows foundation scope and does not claim race readiness",
          "Marathon foundation" in card.inner_text()
          and "does not establish race readiness" in card.inner_text())
    pending = pending_calendar(page)
    check("All three distinct beginner run sessions have spaced calendar dates",
          len(pending) == 3 and [row["day"] for row in pending] == ["Wed", "Fri", "Sun"]
          and page.evaluate("weekDates()[0] === today()"))
    actual_blocks = []
    actual_minutes = []
    roles = []
    for row in pending:
        act(page, "calendarStart", row["key"])
        target = page.evaluate("sessionPrescription(s.plans[0], guided.week, guided.slot)")
        check("Calendar Start opens the exact " + target["role"] + " prescription",
              page.locator("#app .hero h2").first.inner_text() == target["name"]
              and page.locator('#log [name="minutes"]').input_value() == str(target["minutes"])
              and target["effort"] <= 4 and not target.get("intervals"))
        summary = page.get_by_text("Session blocks", exact=True)
        # This summary is already visible. reveal(summary) would open its own
        # details first, so clicking again would immediately close the phases.
        summary.click()
        block_rows = summary.locator("..").locator("ol li")
        check("The " + target["role"] + " workout exposes its actual timed phases",
              block_rows.first.is_visible() and block_rows.count() > 2
              and block_rows.first.inner_text().startswith("Warm up · ")
              and block_rows.last.inner_text().startswith("Cool down · "))
        actual_blocks.append(block_rows.all_text_contents())
        actual_minutes.append(int(page.locator('#log [name="minutes"]').input_value()))
        roles.append(target["role"])
        act(page, "planOverview")
        open_panel(page, "weekly-calendar")
    check("The marathon week contains easy, rhythm and longer sessions with different executed work",
          roles == ["easy", "skill", "long"] and len({tuple(rows) for rows in actual_blocks}) == 3
          and actual_minutes[2] > actual_minutes[0] > actual_minutes[1])
    check("Inspecting all marathon sessions leaves the saved program and completion history unchanged",
          saved_state(page)["plans"] == [plan] and saved_state(page)["logs"] == [])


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


def meal_rotation_and_goal(page, check):
    act(page, "tab", "Fuel")
    act(page, "generateMenu")
    first = saved_state(page)
    check("A generated meal week has seven different daily menus and 21 visible recipe cards",
          len({tuple(day["recipes"]) for day in first["mealPlan"]}) == 7
          and page.locator(".plan-meal").count() == 21
          and first["profile"]["menuGoal"] == "Balanced")
    act(page, "tab", "Today")
    act(page, "tab", "Fuel")
    page.reload(wait_until="domcontentloaded")
    act(page, "tab", "Fuel")
    check("Meal navigation and reload preserve the exact saved menu and rotation",
          saved_state(page) == first)
    original = first["mealPlan"][0]["recipes"][0]
    act(page, "swapMenu", "1:0")
    chosen = page.locator('[data-action="chooseSwap"]').first.get_attribute("data-value")
    act(page, "chooseSwap", chosen)
    custom = saved_state(page)
    check("A visible recipe swap saves only the chosen meal",
          custom["mealPlan"][0]["recipes"][0] != original
          and custom["mealPlan"][0]["recipes"][1:] == first["mealPlan"][0]["recipes"][1:]
          and custom["mealPlan"][1:] == first["mealPlan"][1:])
    act(page, "mealGoal", "Higher protein")
    notice = page.locator("#menu-preference-notice")
    check("Changing fuel preference preserves custom meals and explains regeneration is needed",
          saved_state(page)["mealPlan"] == custom["mealPlan"] and notice.is_visible()
          and "Balanced" in notice.inner_text() and "Higher protein" in notice.inner_text())
    page.reload(wait_until="domcontentloaded")
    act(page, "tab", "Fuel")
    check("The pending fuel preference and exact custom menu survive reload",
          saved_state(page)["mealPlan"] == custom["mealPlan"]
          and saved_state(page)["profile"]["fuelGoal"] == "Higher protein"
          and page.locator("#menu-preference-notice").is_visible())
    act(page, "generateMenu")
    generated = saved_state(page)
    check("Explicit regeneration applies the selected goal and clears its pending notice",
          generated["profile"]["menuGoal"] == "Higher protein"
          and generated["profile"]["menuRevision"] == first["profile"]["menuRevision"] + 1
          and generated["mealPlan"] != custom["mealPlan"]
          and page.locator("#menu-preference-notice").count() == 0)
    act(page, "generateMenu")
    regenerated = saved_state(page)
    check("Regenerate really offers another weekly menu without fabricating meal consumption",
          regenerated["mealPlan"] != generated["mealPlan"]
          and len({tuple(day["recipes"]) for day in regenerated["mealPlan"]}) == 7
          and regenerated["meals"] == [] and regenerated["logs"] == [])
    act(page, "mealGoal", "More endurance fuel")
    check("The endurance preference also preserves the current menu until requested",
          saved_state(page)["mealPlan"] == regenerated["mealPlan"]
          and "More endurance fuel" in page.locator("#menu-preference-notice").inner_text())
    act(page, "generateMenu")
    check("Explicit endurance regeneration records the chosen preference",
          saved_state(page)["profile"]["menuGoal"] == "More endurance fuel"
          and page.locator("#menu-preference-notice").count() == 0)


def meal_grocery_changes(page, check):
    act(page, "tab", "Fuel")
    act(page, "generateMenu")
    # Keep this exact stale-list regression independent of which recipes the
    # larger rotating library happens to select this week. Use ordinary swaps
    # to give it an oats meal and an unchanged bread requirement on another day.
    for day, recipe in ((1, "oats"), (2, "eggs")):
        if saved_state(page)["mealPlan"][day - 1]["recipes"][0] != recipe:
            act(page, "swapMenu", f"{day}:0")
            act(page, "chooseSwap", f"{day}:0:{recipe}")
    act(page, "weeklyShopping")
    data = saved_state(page)
    bread = next(row for row in data["shopping"] if " · Wholegrain bread — " in row["name"])
    signature = data["profile"]["shoppingSignature"]
    for row in data["shopping"]:
        if row["id"] != bread["id"]:
            act(page, "deleteShopping", row["id"])
    act(page, "toggleShopping", bread["id"])
    warning = page.get_by_text("Your shopping list may no longer match the current menu or portions.", exact=False)
    check("Deleting already-owned groceries and marking the remaining row keeps the list current",
          len(saved_state(page)["shopping"]) == 1 and saved_state(page)["shopping"][0]["done"]
          and saved_state(page)["profile"]["shoppingSignature"] == signature and warning.count() == 0)
    day = 1
    act(page, "swapMenu", f"{day}:0")
    act(page, "chooseSwap", f"{day}:0:yogurt")
    check("A recipe change flags a trimmed grocery list even when its sole retained row still matches",
          saved_state(page)["shopping"][0]["name"] == bread["name"]
          and warning.is_visible() and page.locator("#shopping-panel").get_attribute("open") is not None)
    act(page, "weeklyShopping")
    check("Refreshing groceries replaces stale requirements and records the new source",
          len(saved_state(page)["shopping"]) > 1 and warning.count() == 0
          and saved_state(page)["profile"]["shoppingSignature"] != signature)
    fill_form(page, "servings", {"servings": 2})
    submit(page, "servings")
    check("Changing recipe servings updates the meal amount and warns that groceries need refresh",
          saved_state(page)["profile"]["portionOverride"] == 2 and warning.is_visible()
          and page.get_by_text("Recipe amount for this meal: 2 servings", exact=False).count() == 21)
    for invalid in (0, 9):
        before = saved_state(page)
        fill_form(page, "servings", {"servings": invalid})
        submit(page, "servings")
        check("Invalid visible recipe servings cannot change saved data: " + str(invalid),
              saved_state(page) == before
              and not page.locator('#servings [name="servings"]').evaluate("element => element.checkValidity()"))
    fill_form(page, "servings", {"servings": 2})
    act(page, "twoNightPrep", "1")
    check("Two-night prep explains four total recipe servings while preserving two per night",
          saved_state(page)["mealPlan"][0]["recipes"][2] == saved_state(page)["mealPlan"][1]["recipes"][2]
          and reveal(page.get_by_text("Make 4 recipe servings total: 2 for each night", exact=False).first).is_visible()
          and "double them for the batch" in page.get_by_text("Make 4 recipe servings total", exact=False).first.inner_text())
    act(page, "weeklyShopping")
    check("Refreshing after two-night prep includes the resulting menu without a stale warning",
          warning.count() == 0 and saved_state(page)["profile"]["shoppingSignature"])


def meal_legacy_restore_and_exclusions(page, check):
    act(page, "tab", "Fuel")
    act(page, "generateMenu")
    act(page, "weeklyShopping")
    legacy = saved_state(page)
    for key in ("menuRevision", "menuGoal", "shoppingSignature", "favoriteRecipeIds", "pinnedMeals"):
        legacy["profile"].pop(key, None)
    act(page, "tab", "Profile")
    page.locator("#toast").wait_for(state="hidden", timeout=6000)
    reveal(page.locator('#restore input[type="file"]')).set_input_files({
        "name": "synthetic-legacy-meals.json", "mimeType": "application/json",
        "buffer": json.dumps(legacy).encode()})
    submit(page, "restore")
    page.get_by_text("Backup restored", exact=True).wait_for()
    check("A legacy menu and grocery backup restores without changing its saved records",
          saved_state(page) == legacy)
    act(page, "tab", "Fuel")
    check("Legacy meals stay visible with honest regeneration and grocery-refresh notices",
          page.locator(".plan-meal").count() == 21
          and page.locator("#menu-preference-notice").is_visible()
          and page.get_by_text("Your shopping list may no longer match the current menu or portions.", exact=False).is_visible())
    act(page, "tab", "Profile")
    fill_form(page, "profile", {"diet": "Vegan", "exclude": "dairy"})
    submit(page, "profile")
    check("Changing diet or exclusions clears the old menu and shopping requirements",
          saved_state(page)["mealPlan"] == [] and saved_state(page)["shopping"] == [])
    act(page, "tab", "Fuel")
    act(page, "generateMenu")
    if saved_state(page)["mealPlan"][0]["recipes"][0] != "peanut-oats":
        act(page, "swapMenu", "1:0")
        act(page, "chooseSwap", "1:0:peanut-oats")
    menu_ids = {recipe for day in saved_state(page)["mealPlan"] for recipe in day["recipes"]}
    check("The dairy-free vegan week retains soy-milk oats while excluding dairy recipes",
          "peanut-oats" in menu_ids and not menu_ids.intersection({"oats", "yogurt", "cottage-toast"}))
    act(page, "tab", "Profile")
    fill_form(page, "profile", {"diet": "Any", "exclude": "blueberries; chickpeas"})
    submit(page, "profile")
    act(page, "tab", "Fuel")
    act(page, "generateMenu")
    open_panel(page, "extra-fuel")
    menu_ids = {recipe for day in saved_state(page)["mealPlan"] for recipe in day["recipes"]}
    blocked_snacks = page.evaluate("snackIdeas.filter(snack => ['snack-cottage-berries','snack-hummus-carrot'].includes(snack.id)).map(snack => snack.name)")
    check("Plural and compound ingredient exclusions apply to the menu and optional snacks",
          not menu_ids.intersection({"oats", "yogurt", "chickpea", "chickpea-breakfast", "chicken-wrap"})
          and len(blocked_snacks) == 2
          and all(page.get_by_text(name, exact=True).count() == 0 for name in blocked_snacks))


def meal_favorites_and_pins(page, check):
    act(page, "tab", "Fuel")
    act(page, "generateMenu")
    open_panel(page, "recipe-library")
    check("The expanded recipe library exposes all 44 meals through a visible disclosure",
          page.locator("#recipe-library .recipe-library-item").count() == 44
          and page.locator('#recipe-library [data-recipe="apple-chia-oats"]').is_visible()
          and page.locator('#recipe-library [data-recipe="chicken-potato-soup"]').is_visible())
    before = saved_state(page)
    reveal(page.locator('#recipe-library [data-action="favoriteRecipe"][data-value="oats"]')).click()
    wait_local_writes(page)
    check("Saving a library favorite keeps keyboard focus on that exact recipe control",
          page.evaluate("document.activeElement?.dataset.focusKey") == "favorite:library:oats")
    act(page, "recipeLibraryMode", "Favorites")
    reveal(page.locator('#recipe-library [data-action="favoriteRecipe"][data-value="oats"]')).click()
    wait_local_writes(page)
    check("Removing the last visible favorite moves focus to the active Favorites filter",
          page.locator("#recipe-library .recipe-library-item").count() == 0
          and page.evaluate("document.activeElement?.dataset.action") == "recipeLibraryMode"
          and page.evaluate("document.activeElement?.dataset.value") == "Favorites")
    act(page, "recipeLibraryMode", "All recipes")
    for recipe in ("oats", "tofu", "chicken"):
        reveal(page.locator(f'#recipe-library [data-action="favoriteRecipe"][data-value="{recipe}"]')).click()
        wait_local_writes(page)
    act(page, "recipeLibraryMode", "Favorites")
    check("Saving favorites creates an accessible shortlist without changing the menu",
          saved_state(page)["mealPlan"] == before["mealPlan"]
          and saved_state(page)["profile"]["favoriteRecipeIds"] == ["oats", "tofu", "chicken"]
          and set(page.locator("#recipe-library .recipe-library-item").evaluate_all(
              "items => items.map(item => item.dataset.recipe)")) == {"oats", "tofu", "chicken"}
          and page.locator('#recipe-library [data-action="favoriteRecipe"][aria-pressed="true"]').count() == 3)

    def choose(day, slot, recipe):
        if saved_state(page)["mealPlan"][day - 1]["recipes"][slot] != recipe:
            act(page, "swapMenu", f"{day}:{slot}")
            act(page, "swapMode", "Similar")
            act(page, "chooseSwap", f"{day}:{slot}:{recipe}")

    choose(1, 0, "eggs")
    act(page, "swapMenu", "1:0")
    act(page, "swapMode", "Favorites")
    check("The Favorites swap mode shows only saved compatible breakfast alternatives",
          page.locator('[data-action="chooseSwap"]').evaluate_all(
              "buttons => buttons.map(button => button.dataset.value)") == ["1:0:oats"])
    act(page, "chooseSwap", "1:0:oats")
    choose(1, 2, "tofu")
    choose(2, 2, "chicken")
    act(page, "mealPin", "1:0")
    act(page, "mealPin", "2:2")
    expected_pins = [{"day": 1, "slot": 0, "recipeId": "oats"},
                     {"day": 2, "slot": 2, "recipeId": "chicken"}]
    check("Pin controls save the exact day and meal slot with a pressed state",
          saved_state(page)["profile"]["pinnedMeals"] == expected_pins
          and page.locator('[data-action="mealPin"][data-value="1:0"]').get_attribute("aria-pressed") == "true"
          and page.locator('[data-action="mealPin"][data-value="2:2"]').get_attribute("aria-pressed") == "true")
    old_menu = saved_state(page)["mealPlan"]
    act(page, "generateMenu")
    current = saved_state(page)
    check("Explicit regeneration keeps pinned slots while offering different unpinned meals",
          current["profile"]["pinnedMeals"] == expected_pins
          and current["mealPlan"][0]["recipes"][0] == "oats"
          and current["mealPlan"][1]["recipes"][2] == "chicken"
          and current["mealPlan"] != old_menu)
    choose(1, 0, "yogurt")
    expected_pins[0]["recipeId"] = "yogurt"
    check("An explicit swap updates the pinned recipe in the same slot",
          saved_state(page)["profile"]["pinnedMeals"] == expected_pins
          and saved_state(page)["mealPlan"][0]["recipes"][0] == "yogurt")
    act(page, "generateMenu")
    check("The replaced pinned recipe survives another regeneration",
          saved_state(page)["profile"]["pinnedMeals"] == expected_pins
          and saved_state(page)["mealPlan"][0]["recipes"][0] == "yogurt")
    choose(1, 2, "tofu")
    before_batch = saved_state(page)
    act(page, "twoNightPrep", "1")
    check("Two-night preparation explains and preserves a different pinned dinner",
          saved_state(page) == before_batch
          and "dinner is pinned" in page.locator("#toast").inner_text())
    act(page, "mealPin", "2:2")
    act(page, "twoNightPrep", "1")
    check("Unpinning explicitly allows the next dinner to use the two-night recipe",
          saved_state(page)["mealPlan"][1]["recipes"][2] == "tofu"
          and saved_state(page)["profile"]["pinnedMeals"] == expected_pins[:1])
    act(page, "weeklyShopping")
    persisted = saved_state(page)
    page.reload(wait_until="domcontentloaded")
    act(page, "tab", "Fuel")
    check("Menu customizations, favorites, pins and grocery requirements survive reload exactly",
          saved_state(page) == persisted)
    act(page, "tab", "Profile")
    fill_form(page, "profile", {"diet": "Vegan", "exclude": ""})
    submit(page, "profile")
    filtered = saved_state(page)
    act(page, "tab", "Fuel")
    open_panel(page, "recipe-library")
    act(page, "recipeLibraryMode", "Favorites")
    check("A diet change clears incompatible menus and pins while retaining filtered favorites",
          filtered["mealPlan"] == [] and filtered["shopping"] == []
          and filtered["profile"].get("pinnedMeals", []) == []
          and filtered["profile"]["favoriteRecipeIds"] == ["oats", "tofu", "chicken"]
          and page.locator("#recipe-library .recipe-library-item").evaluate_all(
              "items => items.map(item => item.dataset.recipe)") == ["tofu"])
    act(page, "tab", "Profile")
    fill_form(page, "profile", {"exclude": "soy"})
    submit(page, "profile")
    act(page, "tab", "Fuel")
    open_panel(page, "recipe-library")
    act(page, "recipeLibraryMode", "Favorites")
    check("Ingredient exclusions also filter saved favorites without deleting the user's shortlist",
          page.locator("#recipe-library .recipe-library-item").count() == 0
          and page.get_by_text("None of your saved favorites fit your current food preferences.", exact=False).is_visible()
          and saved_state(page)["profile"]["favoriteRecipeIds"] == ["oats", "tofu", "chicken"])


def meal_training_day_context(page, check):
    act(page, "tab", "Train")
    act(page, "start", "Running")
    fill_form(page, "plan", {"goal": "Marathon", "level": "Intermediate", "days": 3, "duration": 90})
    submit(page, "plan")
    calendar = page.evaluate("""() => {
      const calendar=calendarEntries();
      return {dates:calendar.dates,items:calendar.items.map(item=>({key:item.key,day:item.day,slot:item.slot}))};
    }""")
    assert len(calendar["items"]) == 3 and all(item["day"] >= 0 for item in calendar["items"])
    act(page, "tab", "Fuel")
    act(page, "generateMenu")
    check("Every meal day has its own accessible training context",
          page.locator("[data-fuel-day]").count() == 7
          and set(page.locator("[data-fuel-day]").evaluate_all(
              "nodes => nodes.map(node => Number(node.dataset.fuelDay))")) == set(range(1, 8)))
    expected_titles = {0: "Easy movement day", 1: "Quality run day", 2: "Longer run day"}
    # Meal pins and recipes retain civil weekdays even when a training cycle begins midweek.
    # Derive the independent expected meal key from the actual calendar date.
    def meal_key(index):
        return datetime.fromisoformat(calendar["dates"][index]).weekday() + 1
    check("Training cycle begins on the chosen Wednesday, not Monday",
          datetime.fromisoformat(calendar["dates"][0]).weekday() == 2
          and calendar["dates"][0] == page.evaluate("today()"))
    for item in calendar["items"]:
        panel = page.locator(f'[data-fuel-day="{meal_key(item["day"])}"]')
        reveal(panel.locator("p").first)
        check("The meal day shows its actual scheduled run role: " + str(item["slot"]),
              panel.locator(":scope > summary").inner_text() == expected_titles[item["slot"]]
              and "Running:" in panel.inner_text()
              and page.evaluate("day => trainingFuelForDay(day).date", meal_key(item["day"]))
              == calendar["dates"][item["day"]])
    occupied = {item["day"] for item in calendar["items"]}
    rest_day = next(day for day in range(7) if day not in occupied)
    rest = page.locator(f'[data-fuel-day="{meal_key(rest_day)}"]')
    reveal(rest.locator("p").first)
    check("A genuine rest day's meal guidance does not borrow the next scheduled run",
          rest.locator(":scope > summary").inner_text() == "Recovery day"
          and "No workout is assigned to this day" in rest.inner_text()
          and "not a reason to skip food" in rest.inner_text())
    check("Training-day guidance exposes HTTPS sources and optional preparation and recovery advice",
          page.locator('[data-fuel-day] a').count() > 0
          and all(url.startswith("https://") for url in page.locator('[data-fuel-day] a').evaluate_all(
              "links => links.map(link => link.href)"))
          and all(page.locator(f'[data-fuel-day="{meal_key(item["day"])}"]').get_by_text(label, exact=True).count() == 1
                  for item in calendar["items"] for label in ("Before", "During", "After")))
    before_menu = saved_state(page)["mealPlan"]
    moving = next(item for item in calendar["items"] if item["slot"] == 0)
    act(page, "tab", "Train")
    open_panel(page, "weekly-calendar")
    act(page, "calendarMove", moving["key"])
    act(page, "calendarPlace", moving["key"] + "|" + str(rest_day))
    act(page, "tab", "Fuel")
    old = page.locator(f'[data-fuel-day="{meal_key(moving["day"])}"]')
    moved = page.locator(f'[data-fuel-day="{meal_key(rest_day)}"]')
    reveal(old.locator("p").first)
    reveal(moved.locator("p").first)
    check("Moving a workout updates the correct two meal-day panels without replacing meals",
          old.locator(":scope > summary").inner_text() == "Recovery day"
          and moved.locator(":scope > summary").inner_text() == "Easy movement day"
          and saved_state(page)["mealPlan"] == before_menu)
    persisted = saved_state(page)
    page.reload(wait_until="domcontentloaded")
    act(page, "tab", "Fuel")
    reveal(page.locator(f'[data-fuel-day="{meal_key(rest_day)}"] p').first)
    check("The saved calendar move and its exact meal-day guidance survive reload",
          saved_state(page) == persisted
          and page.locator(f'[data-fuel-day="{meal_key(rest_day)}"] > summary').inner_text() == "Easy movement day")


def meal_keyboard_controls(page, check):
    act(page, "tab", "Profile")
    fill_form(page, "profile", {"diet": "Vegan", "exclude": "soy"})
    submit(page, "profile")
    act(page, "tab", "Fuel")
    act(page, "generateMenu")
    open_panel(page, "recipe-library")
    reveal(page.locator('#recipe-library [data-action="favoriteRecipe"][data-value="white-bean-toast"]')).press("Enter")
    wait_local_writes(page)
    act(page, "recipeLibraryMode", "Favorites")
    before_search = saved_state(page)
    search = reveal(page.locator('#recipe-search [name="query"]'))
    search.fill("whole wheat")
    search.press("Enter")
    wait_local_writes(page)
    check("A space-separated ingredient search finds the saved recipe's hyphenated whole-wheat ingredient",
          page.locator("#recipe-library .recipe-library-item").evaluate_all(
              "items => items.map(item => item.dataset.recipe)") == ["white-bean-toast"]
          and saved_state(page) == before_search)
    query = "synthetic unmatched recipe query"
    search = reveal(page.locator('#recipe-search [name="query"]'))
    search.fill(query)
    search.press("Enter")
    wait_local_writes(page)
    check("Enter submits a recipe search without losing the focused input or changing saved meals",
          page.locator('#recipe-search [name="query"]').evaluate("input => document.activeElement === input")
          and page.locator('#recipe-search [name="query"]').input_value() == query
          and page.locator("#recipe-library .recipe-library-item").count() == 0
          and saved_state(page) == before_search)
    page.keyboard.press("Tab")
    check("Tab after a recipe search continues to its submit control",
          page.evaluate("""() => {
            const active=document.activeElement;
            return active?.tagName==='BUTTON' && active.form?.id==='recipe-search' && active.type==='submit';
          }"""))
    reveal(page.locator('[data-action="recipeSearchClear"]')).press("Enter")
    wait_local_writes(page)
    check("Clearing a search retains Favorites, dietary preferences, saved records and input focus",
          page.locator('#recipe-search [name="query"]').input_value() == ""
          and page.locator('#recipe-search [name="query"]').evaluate("input => document.activeElement === input")
          and page.locator('#recipe-library [data-action="recipeLibraryMode"][data-value="Favorites"]').get_attribute("aria-pressed") == "true"
          and page.locator("#recipe-library .recipe-library-item").evaluate_all(
              "items => items.map(item => item.dataset.recipe)") == ["white-bean-toast"]
          and saved_state(page) == before_search)

    # Saturday dinner is deliberately away from the first meal/day so a
    # generic first-Swap focus fallback cannot accidentally satisfy this check.
    act(page, "swapMenu", "6:2")
    act(page, "swapMode", "Similar")
    choose = reveal(page.locator('[data-action="chooseSwap"]').first)
    chosen = choose.get_attribute("data-value").split(":", 2)[2]
    expected = saved_state(page)
    expected["mealPlan"][5]["recipes"][2] = chosen
    choose.press("Enter")
    wait_local_writes(page)
    check("A keyboard meal choice returns focus to the same slot's Swap control and changes only that meal",
          page.locator('[data-action="swapMenu"][data-value="6:2"]').evaluate(
              "button => document.activeElement === button")
          and saved_state(page) == expected)
    page.keyboard.press("Tab")
    check("Tab after a meal choice continues with that day's next control",
          page.evaluate("document.activeElement?.dataset.action") == "twoNightPrep"
          and page.evaluate("document.activeElement?.dataset.value") == "6")

    act(page, "swapMenu", "6:1")
    act(page, "swapMode", "Pantry")
    before_pantry = saved_state(page)
    pantry = reveal(page.locator('#pantry [name="pantry"]'))
    pantry.fill("beans, beans, rice")
    pantry.press("Enter")
    wait_local_writes(page)
    check("Enter ranks pantry choices while retaining the entered text, input focus and saved records",
          page.locator('#pantry [name="pantry"]').input_value() == "beans, beans, rice"
          and page.locator('#pantry [name="pantry"]').evaluate("input => document.activeElement === input")
          and page.locator('[data-action="chooseSwap"]').count() > 0
          and saved_state(page) == before_pantry)
    bean_recipe = "bean-wrap" if before_pantry["mealPlan"][5]["recipes"][1] != "bean-wrap" else "black-bean-sweet-potato"
    bean_choice = page.locator(f'[data-action="chooseSwap"][data-value="6:1:{bean_recipe}"]')
    check("Repeating a pantry word does not inflate the displayed match count",
          bean_choice.locator("xpath=..").locator("p.small").first.inner_text().endswith("1 pantry match"))
    page.keyboard.press("Tab")
    check("Tab after pantry ranking continues to its submit control",
          page.evaluate("""() => {
            const active=document.activeElement;
            return active?.tagName==='BUTTON' && active.form?.id==='pantry' && active.type==='submit';
          }"""))


CASES = [calendar_order, calendar_prescribed_duration, marathon_guided_variety, running_input_preservation, strength_input_preservation,
         strength_delete_protection, timer_mutation_protection, set_keyboard_focus,
         backup_calendar_dates, meal_rotation_and_goal, meal_grocery_changes, meal_legacy_restore_and_exclusions,
         meal_favorites_and_pins, meal_training_day_context, meal_keyboard_controls]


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
                            meal_confirmation = case.__name__.startswith("meal_") and dialog.message.startswith((
                                "Replace this weekly menu?", "Regenerate the unpinned meals?",
                                "Replace your shopping list with the current weekly menu?",
                                "Remove this item?", "Use this dinner tomorrow too?", "Replace all local data with this backup?"))
                            if meal_confirmation:
                                dialog.accept()
                            else:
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
