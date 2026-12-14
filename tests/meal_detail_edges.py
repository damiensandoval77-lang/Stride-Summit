"""Meal disclosure and input regressions through real, isolated browser controls.

Run locally or set SITE_URL and EXPECTED_RELEASE_SHA for the published app.
All data is synthetic. Chromium and WebKit runs are browser emulation, not
physical-phone acceptance.
"""

from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import copy
import json
import os
import threading

from playwright.sync_api import sync_playwright

from audit_regressions import CLOCK_SCRIPT, act, saved_state
from ui_helpers import open_panel, reveal, wait_local_writes


ROOT = Path(__file__).resolve().parents[1]
SITE_URL = os.environ.get("SITE_URL", "").strip()
EXPECTED_SHA = os.environ.get("EXPECTED_RELEASE_SHA")
REPORT_PATH = Path(os.environ.get(
    "MEAL_DETAIL_REPORT_PATH", ROOT / "audit-results" / "meal-detail-edges.json"))


def set_open(panel, opened=True):
    summary = reveal(panel.locator(":scope > summary"))
    if (panel.get_attribute("open") is not None) != opened:
        summary.click()


def is_open(panel):
    return panel.get_attribute("open") is not None


def recipe_panel(parent):
    return parent.locator(":scope > details").filter(
        has=parent.page.get_by_text("Recipe & ingredients", exact=True))


def nutrition_panel(parent):
    return parent.locator(":scope > details").filter(
        has=parent.page.get_by_text("Nutrition estimate & source", exact=True))


def meal_detail_controls(page, check):
    act(page, "tab", "Fuel")
    act(page, "generateMenu")
    initial_state = saved_state(page)
    check("A complete synthetic menu is available before the interaction test",
          len(initial_state["mealPlan"]) == 7
          and page.locator(".plan-meal").count() == 21)

    today_panel = page.locator(".meal-day-today")
    check("The current meal day opens by default", is_open(today_panel))
    set_open(today_panel, False)

    saturday = page.locator('.meal-day[data-meal-day="6"]')
    set_open(saturday)
    meal = page.locator('[data-meal-key="6:1"]')
    recipe_id = meal.locator('[data-action="favoriteRecipe"]').get_attribute("data-value")
    recipe = recipe_panel(meal)
    nutrition = nutrition_panel(meal)
    fuel = page.locator('[data-fuel-day="6"]')
    for panel in (recipe, nutrition, fuel):
        set_open(panel)

    open_panel(page, "recipe-library")
    library_entry = page.locator(f'#recipe-library [data-recipe="{recipe_id}"]')
    library_recipe = recipe_panel(library_entry)
    library_nutrition = nutrition_panel(library_entry)
    check("The library's copy starts closed independently of the weekly recipe",
          not is_open(library_recipe) and not is_open(library_nutrition)
          and is_open(recipe) and is_open(nutrition))

    reveal(meal.locator('[data-action="favoriteRecipe"]')).press("Enter")
    wait_local_writes(page)
    expected = copy.deepcopy(initial_state)
    expected["profile"]["favoriteRecipeIds"] = [recipe_id]
    check("Saving a weekly favorite keeps recipe, nutrition and training guidance open",
          is_open(recipe) and is_open(nutrition) and is_open(fuel)
          and saved_state(page) == expected)
    check("A favorite save respects a deliberately closed Today row and library copy",
          not is_open(today_panel) and not is_open(library_recipe)
          and not is_open(library_nutrition))

    act(page, "mealPin", "6:1")
    check("Pinning retains the exact visible meal instructions without changing the menu",
          is_open(recipe) and is_open(nutrition) and is_open(fuel)
          and saved_state(page)["mealPlan"] == initial_state["mealPlan"]
          and saved_state(page)["profile"]["pinnedMeals"] == [
              {"day": 6, "slot": 1, "recipeId": recipe_id}])

    for panel in (library_recipe, library_nutrition):
        set_open(panel)
    set_open(recipe, False)
    reveal(library_entry.locator('[data-action="favoriteRecipe"]')).press("Enter")
    wait_local_writes(page)
    check("Library and weekly disclosure choices stay independent for the same recipe",
          is_open(library_recipe) and is_open(library_nutrition)
          and not is_open(recipe) and is_open(nutrition) and is_open(fuel)
          and saved_state(page)["profile"]["favoriteRecipeIds"] == [])

    act(page, "weeklyShopping")
    shopping_id = saved_state(page)["shopping"][0]["id"]
    act(page, "toggleShopping", shopping_id)
    check("Collecting a shopping item preserves the open cooking and fuel instructions",
          is_open(library_recipe) and is_open(library_nutrition)
          and is_open(nutrition) and is_open(fuel) and not is_open(recipe)
          and not is_open(today_panel)
          and saved_state(page)["shopping"][0]["done"])

    open_panel(page, "food-preferences")
    servings = page.locator('#servings [name="servings"]')
    before_amount = saved_state(page)
    servings.fill("2")
    servings.press("Enter")
    wait_local_writes(page)
    expected = copy.deepcopy(before_amount)
    expected["profile"]["portionOverride"] = 2
    check("Enter updates servings without losing input focus or unrelated saved data",
          servings.input_value() == "2"
          and servings.evaluate("input => document.activeElement === input")
          and saved_state(page) == expected)
    check("Updated recipe quantities remain readable in the already open panels",
          is_open(library_recipe) and is_open(library_nutrition)
          and is_open(nutrition) and is_open(fuel)
          and meal.get_by_text("Recipe amount for this meal: 2 servings", exact=False).count() == 1
          and "(about " not in library_recipe.inner_text())
    page.keyboard.press("Tab")
    check("Tab after updating servings continues at its submit button",
          page.evaluate("""() => {
            const active = document.activeElement;
            return active?.tagName === 'BUTTON' && active.form?.id === 'servings'
              && active.type === 'submit';
          }"""))

    weight = page.locator('#fuel-weight [name="bodyWeight"]')
    before_weight = saved_state(page)
    weight.fill("80")
    weight.press("Enter")
    wait_local_writes(page)
    expected = copy.deepcopy(before_weight)
    expected["profile"]["nutritionWeight"] = 80
    check("Enter updates optional weight guidance while retaining focus and manual portions",
          weight.input_value() == "80"
          and weight.evaluate("input => document.activeElement === input")
          and saved_state(page) == expected)
    weight.fill("")
    weight.press("Enter")
    wait_local_writes(page)
    check("Clearing optional weight removes its guide without closing recipe instructions",
          saved_state(page)["profile"]["nutritionWeight"] is None
          and weight.input_value() == ""
          and weight.evaluate("input => document.activeElement === input")
          and is_open(library_recipe) and is_open(library_nutrition))

    # An open recipe must not confer its disclosure state on a different meal
    # that replaces it in the same day and slot. The library copy is separate.
    set_open(recipe)
    before_swap = saved_state(page)
    act(page, "swapMenu", "6:1")
    choice = meal.locator('[data-action="chooseSwap"]').first
    new_id = choice.get_attribute("data-value").split(":", 2)[2]
    reveal(choice).press("Enter")
    wait_local_writes(page)
    expected = copy.deepcopy(before_swap)
    expected["mealPlan"][5]["recipes"][1] = new_id
    expected["profile"]["pinnedMeals"][0]["recipeId"] = new_id
    check("A swap opens neither of the replacement recipe's disclosures and preserves the old library copy",
          not is_open(recipe) and not is_open(nutrition)
          and is_open(library_recipe) and is_open(library_nutrition)
          and is_open(fuel) and saved_state(page) == expected)

    before_navigation = saved_state(page)
    act(page, "tab", "Today")
    act(page, "tab", "Fuel")
    check("Re-entering Meals restores its normal opening layout without rewriting saved data",
          is_open(page.locator(".meal-day-today"))
          and not is_open(page.locator('.meal-day[data-meal-day="6"]'))
          and not is_open(page.locator("#recipe-library"))
          and saved_state(page) == before_navigation)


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
                result = {"device": device, "status": "failed", "checks": [], "page_errors": []}
                report["engines"][engine] = result
                browser = getattr(playwright, engine).launch()
                try:
                    options = {key: value for key, value in playwright.devices[device].items()
                               if key != "default_browser_type"}
                    context = browser.new_context(**options, timezone_id="UTC")
                    context.add_init_script(CLOCK_SCRIPT)
                    page = context.new_page()
                    page.set_default_timeout(12000)
                    page.on("pageerror", lambda error, target=result: target["page_errors"].append(str(error)))
                    page.on("dialog", lambda dialog: dialog.dismiss())

                    def check(label, condition, target=result):
                        if not condition:
                            raise AssertionError(label)
                        target["checks"].append(label)
                        report["checks"].append(engine + ": " + label)
                        print(engine + ": " + label + " PASS", flush=True)

                    response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    assert response and response.ok, "Application did not load successfully"
                    page.locator('nav [data-value="Fuel"]').wait_for()
                    result["running_commit"] = page.evaluate("window.STRIDE_APP_VERSION || null")
                    if SITE_URL and EXPECTED_SHA:
                        assert result["running_commit"] == EXPECTED_SHA, result["running_commit"]
                    meal_detail_controls(page, check)
                    assert not result["page_errors"], result["page_errors"]
                    result["status"] = "passed"
                    context.close()
                except Exception as error:
                    result["error"] = str(error)
                    failures.append(engine + ": " + str(error))
                    print("FAIL " + failures[-1], flush=True)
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
    print(f"Meal detail regressions PASS: {len(report['checks'])} checks; report {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
