"""Daily Check-In compact tools acceptance with a wholly synthetic private API.

Run after `python -m playwright install chromium`:
    python tests/daily_checkin_compact_browser.py
Set SITE_URL to the deployed /daily-check-in/ URL to verify published assets.
All journal requests are intercepted. No real account, key, or private write is used.
Optional CHECKIN_BROWSERS=chromium,webkit exercises both installed engines.
"""

from __future__ import annotations

import copy
import functools
import json
import os
from pathlib import Path
import re
import threading
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "audit-results" / "daily-checkin-compact"
TODAY = "2026-05-14"
YESTERDAY = "2026-05-13"
NOW = datetime(2026, 5, 14, 16, 0, tzinfo=timezone.utc)
DEVICE_CODE = "SyntheticJournalFixtureOnly12345"
assert len(DEVICE_CODE) == 32


def food(name, calories, protein, carbs, fat):
    return {"name": name, "calories": calories, "protein": protein,
            "carbs": carbs, "fat": fat, "source": "Synthetic test label"}


def exercise(sets, reps, weight, equipment="fixture-station-a"):
    return {"name": "Example cable row", "equipment": equipment,
            "sets": sets, "reps": reps, "weight": weight, "multiplier": 1}


def fixtures():
    base = {"calorieGoal": 2300, "proteinGoal": 140, "tdee": 2600,
            "cardio": [], "sources": [], "ratings": []}
    return [
        {"entry_date": TODAY, "updated_at": "2026-05-14T15:00:00Z", "data": {
            **copy.deepcopy(base), "weight": 179.8, "status": "In progress",
            "meals": [food("Example protein — two portions", 200, 40, 0, 4),
                      food("Example grain — one serving", 300, 6, 60, 2),
                      food("Example vegetables — whole package", 120, 4, 20, 1)],
            "strength": [exercise(2, 10, 55), exercise(2, 6, 70)],
            "notes": "Synthetic current-day fixture.",
        }},
        {"entry_date": YESTERDAY, "updated_at": "2026-05-13T20:00:00Z", "data": {
            **copy.deepcopy(base), "weight": 180, "status": "Saved",
            "meals": [food("Example previous supper", 2100, 135, 230, 70)],
            "strength": [exercise(2, 10, 50), exercise(2, 6, 65),
                         exercise(2, 8, 999, "fixture-station-b")],
            "notes": "Synthetic prior-day fixture.",
        }},
        {"entry_date": "2026-05-15", "updated_at": "2026-05-15T10:00:00Z", "data": {
            **copy.deepcopy(base), "weight": 178, "status": "Saved", "meals": [],
            "strength": [exercise(2, 10, 888)],
        }},
    ]


class JournalAPI:
    def __init__(self, origin):
        self.origin = origin
        self.records = fixtures()
        self.saves = []
        self.lists = 0
        self.sequence = 0
        self.fail_lists = False
        self.fail_next_save = False
        self.errors = []

    def row(self, date=TODAY):
        return next(row for row in self.records if row["entry_date"] == date)

    def stamp(self):
        self.sequence += 1
        return f"2026-05-14T16:{self.sequence // 60:02}:{self.sequence % 60:02}Z"

    def change(self, **fields):
        self.row()["data"].update(copy.deepcopy(fields))
        self.row()["updated_at"] = self.stamp()

    def route(self, route):
        request = route.request
        url = urlsplit(request.url)
        if url.path.endswith("/functions/v1/daily-checkin-personal"):
            headers = {"access-control-allow-origin": "*",
                       "access-control-allow-headers": "apikey, content-type, x-journal-code",
                       "access-control-allow-methods": "POST, OPTIONS"}
            if request.method == "OPTIONS":
                route.fulfill(status=204, headers=headers)
                return
            try:
                body = request.post_data_json
                assert request.method == "POST"
                assert request.headers.get("x-journal-code") == DEVICE_CODE
                if body["action"] == "list":
                    self.lists += 1
                    result = copy.deepcopy(self.records)
                    status = 503 if self.fail_lists else 200
                    if self.fail_lists:
                        result = {"message": "Synthetic network interruption"}
                elif body["action"] == "save":
                    date = body["date"]
                    current = next((r for r in self.records if r["entry_date"] == date), None)
                    expected = body.get("expected_updated_at")
                    stale = "expected_updated_at" in body and expected != (current or {}).get("updated_at")
                    if self.fail_next_save or stale:
                        self.fail_next_save = False
                        result, status = {"message": "This day changed elsewhere. Refresh and try again."}, 409
                    else:
                        entry = {"entry_date": date, "data": copy.deepcopy(body["data"]),
                                 "updated_at": self.stamp()}
                        if current:
                            self.records[self.records.index(current)] = entry
                        else:
                            self.records.insert(0, entry)
                        self.saves.append(copy.deepcopy(body))
                        result, status = {"saved": True, "entry": copy.deepcopy(entry)}, 200
                else:
                    raise AssertionError("Unexpected synthetic API action")
                route.fulfill(status=status, content_type="application/json",
                              headers=headers, body=json.dumps(result))
            except Exception as exc:
                self.errors.append(str(exc))
                route.abort()
            return
        if (url.scheme, url.netloc) == self.origin:
            route.continue_()
        else:
            # No unexpected external service is reachable through this harness.
            self.errors.append(f"Unexpected request blocked: {url.scheme}://{url.netloc}{url.path}")
            route.abort()


def no_overflow(page):
    measurements = page.evaluate("""() => ({
        viewport: innerWidth,
        page: document.documentElement.scrollWidth,
        body: document.body.scrollWidth,
        dialogs: [...document.querySelectorAll('dialog[open]')].map(x => {
            const r=x.getBoundingClientRect(); return {left:r.left,right:r.right};
        })
    })""")
    assert measurements["page"] <= measurements["viewport"] + 1, measurements
    assert measurements["body"] <= measurements["viewport"] + 1, measurements
    for dialog in measurements["dialogs"]:
        assert dialog["left"] >= -1 and dialog["right"] <= measurements["viewport"] + 1, measurements


def open_food(page):
    details = page.locator("details").filter(
        has=page.locator("summary", has_text=re.compile(r"^Food, drinks"))).first
    if details.get_attribute("open") is None:
        details.locator("summary").first.click()
    return details


def open_item_action(page, index, action):
    open_food(page)
    button = page.locator(f'[data-meal-action="{action}"][data-meal-index="{index}"]')
    button.evaluate("el => { let p=el.parentElement; while(p){if(p.tagName==='DETAILS')p.open=true;p=p.parentElement;} }")
    button.click()
    expect(page.locator("#meal-panel")).to_be_visible()


def refresh(page):
    page.evaluate("async () => { await refreshProgress(); }")


def save_count(page, api, expected):
    # Let fetch/response rendering settle without tying assertions to networkidle.
    expect(page.locator("#journal-sync")).to_be_visible()
    assert len(api.saves) == expected, (len(api.saves), expected)
    assert not api.errors, api.errors


def new_page(browser, base, width):
    context = browser.new_context(viewport={"width": width, "height": 844},
                                  is_mobile=True, has_touch=True, service_workers="block")
    parsed = urlsplit(base)
    api = JournalAPI((parsed.scheme, parsed.netloc))
    context.route("**/*", api.route)
    context.add_init_script(
        "localStorage.setItem('daily-check-in:private-device:v1', " + json.dumps(DEVICE_CODE) + ");")
    page = context.new_page()
    page.clock.install(time=NOW)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base, wait_until="domcontentloaded")
    expect(page.get_by_text("Daily overview", exact=True)).to_be_visible()
    return context, page, api, errors


def run_acceptance(browser, base, engine, width):
    context, page, api, errors = new_page(browser, base, width)
    passed = []
    try:
        expect(page.locator("#date")).to_have_value(TODAY)
        expect(page.locator("#journal-sync")).to_be_visible()
        expect(page.locator(".sync-strip")).to_contain_text(re.compile(r"Updated|Synced|Checked", re.I))
        no_overflow(page)
        assert page.locator("nav button").count() == 4
        passed.append("compact current-day layout and shared sync status")

        open_food(page)
        page.locator('[data-meal-action="save-template"]').click()
        expect(page.locator("#meal-panel")).to_be_visible()
        form = page.locator("#meal-save-form")
        form.locator('[name="meal-name"]').fill("Example staple plate")
        for index in range(3):
            box = form.locator(f'[name="meal-item"][value="{index}"]')
            box.set_checked(index < 2)
        no_overflow(page)
        page.screenshot(path=str(OUT / f"{engine}-{width}-save-meal.png"), full_page=True)
        form.get_by_role("button", name="Save meal", exact=True).click()
        expect(page.locator("#meal-panel")).to_have_count(0)
        save_count(page, api, 1)
        assert len(api.row()["data"]["meals"]) == 3
        assert sum(item["calories"] for item in api.row()["data"]["meals"]) == 620
        passed.append("saving a named template does not add food or calories")

        open_food(page)
        page.locator('[data-meal-action="library"]').click()
        page.locator("[data-repeat-template]").first.click()
        form = page.locator("#meal-repeat-form")
        form.locator('[name="factor"]').fill("1.5")
        expect(page.locator("#meal-preview")).to_contain_text("750")
        form.get_by_role("button", name="Add meal", exact=True).click()
        expect(page.locator("#meal-panel")).to_have_count(0)
        save_count(page, api, 2)
        meals = api.row()["data"]["meals"]
        assert len(meals) == 5
        assert sum(item["calories"] for item in meals) == 1370
        assert meals[3]["calories"] == 300 and meals[4]["calories"] == 450
        passed.append("repeat preview and portion multiplier add exactly one meal")

        open_item_action(page, 1, "portion")
        form = page.locator("#meal-portion-form")
        form.locator('[name="factor"]').fill("0.5")
        form.get_by_role("button", name="Save portion", exact=True).click()
        expect(page.locator("#meal-panel")).to_have_count(0)
        save_count(page, api, 3)
        meals = api.row()["data"]["meals"]
        assert len(meals) == 5 and meals[1]["calories"] == 150
        assert meals[3]["calories"] == 300 and meals[4]["calories"] == 450
        assert sum(item["calories"] for item in meals) == 1220
        passed.append("portion edit changes only the selected food")

        open_item_action(page, 1, "swap")
        form = page.locator("#meal-swap-form")
        replacement = form.locator('[name="replacement"]')
        replacement.select_option("new")
        form.locator('[name="new-calories"]').fill("-1")
        option = replacement.locator("option").filter(has_text="Example vegetables").first
        replacement.select_option(option.get_attribute("value"))
        expect(form.locator('[name="new-calories"]')).to_be_disabled()
        form.locator('[name="factor"]').fill("1")
        form.get_by_role("button", name="Replace food", exact=True).click()
        expect(page.locator("#meal-panel")).to_have_count(0)
        save_count(page, api, 4)
        meals = api.row()["data"]["meals"]
        assert len(meals) == 5 and meals[1]["calories"] == 120
        assert "Example vegetables" in meals[1]["name"]
        assert sum(item["calories"] for item in meals) == 1190
        passed.append("food swap replaces a single row without duplicating it")

        exercise_details = page.locator("details").filter(
            has=page.locator("summary", has_text=re.compile(r"^Exercise details"))).first
        exercise_details.locator("summary").first.click()
        comparison = page.locator("[data-training-exercise]").first
        expect(comparison.locator("[data-training-current]")).to_contain_text("55 lb")
        expect(comparison.locator("[data-training-current]")).to_contain_text("70 lb")
        previous = comparison.locator("[data-training-previous]")
        expect(previous).to_contain_text(YESTERDAY)
        expect(previous).to_contain_text("50 lb")
        expect(previous).to_contain_text("65 lb")
        assert "999" not in previous.inner_text() and "888" not in previous.inner_text()
        passed.append("previous exercise compares matching equipment and earlier dates")

        expect(page.locator("#finish-day")).to_be_visible()
        page.locator("#finish-day").click()
        expect(page.locator("#finish-panel")).to_be_visible()
        no_overflow(page)
        page.locator("#confirm-finish").click()
        expect(page.locator("#reopen-day")).to_be_visible()
        assert api.row()["data"]["status"] == "Saved"
        page.locator('[data-tab="Progress"]').click()
        expect(page.locator("#journal-sync")).to_be_visible()
        snapshot = page.evaluate("weeklySnapshot(records).calories")
        assert snapshot["completeDays"] == 2 and snapshot["partialDays"] == 0
        assert snapshot["total"] == 3290
        page.locator('[data-tab="Today"]').click()
        page.locator("#reopen-day").click()
        expect(page.locator("#finish-day")).to_be_visible()
        assert api.row()["data"]["status"] == "In progress"
        snapshot = page.evaluate("weeklySnapshot(records).calories")
        assert snapshot["completeDays"] == 1 and snapshot["partialDays"] == 1
        passed.append("finish and reopen update weekly completion without changing nutrition")

        # Automatic refresh on Today updates data and preserves disclosure state.
        details = open_food(page)
        api.change(weight=179.5, notes="Synthetic update from a second client")
        refresh(page)
        expect(page.locator("#app")).to_contain_text("179.5")
        assert page.locator('[data-view-detail="food"]').get_attribute("open") is not None
        passed.append("Today refresh receives changes and keeps the compact disclosure open")

        # Refresh must not clobber an in-progress editor or a meal-dialog draft.
        page.locator("#edit").click()
        expect(page.locator("#editor")).to_be_visible()
        page.locator('#editor [name="weight"]').fill("181.25")
        api.change(weight=179.2)
        refresh(page)
        expect(page.locator('#editor [name="weight"]')).to_have_value("181.25")
        page.locator("#cancel").click()
        refresh(page)
        open_item_action(page, 0, "portion")
        page.locator('#meal-portion-form [name="factor"]').fill("0.75")
        api.change(notes="A second client changed this day during the meal draft")
        refresh(page)
        expect(page.locator('#meal-portion-form [name="factor"]')).to_have_value("0.75")
        before = copy.deepcopy(api.row()["data"])
        count = len(api.saves)
        api.fail_next_save = True
        page.locator("#meal-portion-form").get_by_role("button", name="Save portion", exact=True).click()
        expect(page.locator("#meal-panel")).to_contain_text(re.compile(r"changed|refresh|try again", re.I))
        assert len(api.saves) == count
        assert api.row()["data"] == before
        page.keyboard.press("Escape")
        passed.append("edit drafts survive refresh; a conflicting save cannot overwrite newer data")

        refresh(page)
        api.fail_lists = True
        refresh(page)
        expect(page.locator("#journal-sync")).to_contain_text(re.compile(r"could not|couldn.t|last loaded|offline", re.I))
        expect(page.get_by_text("Daily overview", exact=True)).to_be_visible()
        api.fail_lists = False
        refresh(page)
        expect(page.locator("#journal-sync")).not_to_contain_text(re.compile(r"could not|couldn.t", re.I))
        passed.append("sync failure retains data and reports stale state, then recovers")

        page.locator("#date").fill(YESTERDAY)
        page.locator("#date").dispatch_event("change")
        expect(page.locator("#app")).to_contain_text(re.compile(r"Viewing|Yesterday", re.I))
        api.change(weight=179.1)
        refresh(page)
        expect(page.locator("#date")).to_have_value(YESTERDAY)
        passed.append("a historical day is labeled clearly and survives refresh")

        page.locator("#date").fill(TODAY)
        page.locator("#date").dispatch_event("change")
        page.reload(wait_until="domcontentloaded")
        expect(page.get_by_text("Daily overview", exact=True)).to_be_visible()
        open_food(page)
        page.locator('[data-meal-action="library"]').click()
        expect(page.locator("#meal-panel")).to_contain_text("Example staple plate")
        no_overflow(page)
        page.keyboard.press("Escape")
        page.screenshot(path=str(OUT / f"{engine}-{width}-today.png"), full_page=True)
        assert not errors, errors
        assert not api.errors, api.errors
        passed.append("saved meal persists after reload; no page errors or mobile overflow")
        return {"engine": engine, "width": width, "passed": passed,
                "mocked_saves": len(api.saves), "mocked_lists": api.lists}
    finally:
        context.close()


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    base = os.environ.get("SITE_URL", "").strip()
    server = None
    if not base:
        server = ThreadingHTTPServer(("127.0.0.1", 0),
                                     functools.partial(QuietHandler, directory=str(ROOT)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}/daily-check-in/"
    if not base.endswith("/"):
        base += "/"
    results = []
    try:
        with sync_playwright() as playwright:
            for name in os.environ.get("CHECKIN_BROWSERS", "chromium").split(","):
                name = name.strip()
                assert name in {"chromium", "webkit"}, name
                options = {"headless": True}
                executable = os.environ.get("CHECKIN_CHROMIUM_EXECUTABLE")
                if name == "chromium" and executable:
                    options["executable_path"] = executable
                browser = getattr(playwright, name).launch(**options)
                try:
                    for width in [320, 390]:
                        result = run_acceptance(browser, base, name, width)
                        results.append(result)
                        print(f"PASS {name} {width}px: {len(result['passed'])} acceptance groups", flush=True)
                finally:
                    browser.close()
        (OUT / "results.json").write_text(json.dumps(results, indent=2) + "\n")
        print(f"PASS {sum(len(r['passed']) for r in results)} compact acceptance groups; API fully mocked")
    finally:
        if server:
            server.shutdown()


if __name__ == "__main__":
    main()
