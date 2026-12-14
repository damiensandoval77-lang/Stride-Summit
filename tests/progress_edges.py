"""Progress corrections and cross-time-zone backup acceptance with synthetic data.

Run against local source, or set SITE_URL and EXPECTED_RELEASE_SHA for the exact
published release. Browser emulation is not physical-device acceptance.
"""
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import base64
import json
import os
import threading

from playwright.sync_api import sync_playwright
from ui_helpers import open_panel, reveal, wait_local_writes

ROOT = Path(__file__).resolve().parents[1]
SITE_URL = os.environ.get("SITE_URL", "").strip()
EXPECTED_SHA = os.environ.get("EXPECTED_RELEASE_SHA")
REPORT = Path(os.environ.get("PROGRESS_REPORT_PATH", ROOT / "audit-results/progress-edges.json"))
KEY = "stride-summit-v1"
PASSPHRASE = "synthetic-progress-backup-only"
CLOCK_SCRIPT = """(() => {
  const NativeDate = Date, instant = NativeDate.parse('2026-12-14T10:30:00Z');
  class AuditDate extends NativeDate {
    constructor(...args) { super(...(args.length ? args : [instant])); }
    static now() { return instant; }
  }
  window.Date = AuditDate;
})();"""


def act(page, action, value=None):
    selector = f'[data-action="{action}"]'
    if value is not None:
        selector += f'[data-value="{value}"]'
    reveal(page.locator(selector).first).click()
    wait_local_writes(page)


def submit(page, form):
    reveal(page.locator(f'#{form} button:not([type="button"])').last).click()
    wait_local_writes(page)


def saved(page):
    return page.evaluate("JSON.parse(localStorage.getItem('stride-summit-v1'))")


def enter(page, form, name, value):
    control = reveal(page.locator(f'#{form} [name="{name}"]'))
    if control.evaluate("element => element.tagName") == "SELECT":
        control.select_option(str(value))
    else:
        control.fill(str(value))


def load(page, url):
    response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
    assert response and response.ok, "Application response failed"
    page.locator('nav [data-value="Progress"]').wait_for()
    observed = page.evaluate("window.STRIDE_APP_VERSION || null")
    if EXPECTED_SHA:
        assert observed == EXPECTED_SHA, f"Expected {EXPECTED_SHA}; running {observed}"
    return observed


def progress_corrections(browser, options, url, check, engine_report):
    context = browser.new_context(**options, timezone_id="UTC", service_workers="block")
    page = context.new_page()
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    decision = {"accept": True}
    page.on("dialog", lambda dialog: dialog.accept() if decision["accept"] else dialog.dismiss())
    try:
        engine_report["running_commit"] = load(page, url)
        page.evaluate("""() => {
          const data = initial(); data.profile.name = 'Progress audit fixture';
          data.logs = [{id:'keep-run',date:'2020-01-01',sport:'Running',environment:'Road',distance:2,unit:'mi',minutes:24,incline:0,elevation:0,rpe:5}];
          data.measurements = [{date:'2020-01-01',weight:900,unit:'kg'},
            ...Array.from({length:24},(_,i)=>({date:'2020-01-'+String(i+2).padStart(2,'0'),weight:70+i%4,unit:'kg'})),
            {date:'2020-01-25',weight:170,unit:'lb'}, {date:'2020-01-25',weight:170,unit:'lb'},
            {date:'2020-01-25',weight:171,unit:'lb'}];
          const canvas=document.createElement('canvas'); canvas.width=8; canvas.height=8;
          canvas.getContext('2d').fillRect(0,0,8,8); const photo=canvas.toDataURL('image/jpeg');
          data.photos=[{id:'middle-photo',date:'2020-01-20',data:photo},
            {id:'latest-photo',date:'2020-01-25',data:photo}];
          localStorage.setItem(KEY,JSON.stringify(data));
        }""")
        page.reload(wait_until="domcontentloaded")
        act(page, "tab", "Progress")
        initial = saved(page)
        weight_chart = page.locator('#measure').locator('xpath=..').locator('.chart')
        heights = weight_chart.locator('i').evaluate_all("bars=>bars.map(bar=>parseFloat(bar.style.height))")
        check("Recent chart scales its eight visible entries independently of an older outlier",
              len(heights) == 8 and abs(max(heights) - 85) < 0.001 and min(heights) > 60)
        check("Measurement corrections stay in a collapsed disclosure until opened",
              page.locator('#measurement-history').get_attribute('open') is None)
        open_panel(page, "measurement-history")
        check("Legacy measurements without IDs show a bounded page of twenty entries",
              page.locator('[data-measurement-index]').count() == 20
              and all('id' not in entry for entry in initial['measurements']))
        decision["accept"] = False
        act(page, "deleteMeasurement", "27")
        check("Canceling a measurement removal preserves the entire saved state", saved(page) == initial)
        decision["accept"] = True
        reveal(page.locator('[data-action="deleteMeasurement"][data-value="27"]')).focus()
        page.keyboard.press('Enter')
        wait_local_writes(page)
        expected = {**initial, "measurements": initial["measurements"][:-1]}
        check("Removing one same-date reading retains its neighboring duplicate readings and all other data",
              saved(page) == expected)
        check("Deleting the last indexed reading keeps keyboard focus in measurement history",
              page.evaluate("document.activeElement===document.querySelector('#measurement-history>summary')"))
        act(page, "deleteMeasurement", "25")
        expected["measurements"] = expected["measurements"][:25] + expected["measurements"][26:]
        check("Removing one identical same-date reading does not delete both duplicates", saved(page) == expected)
        act(page, "measurementPage", "1")
        check("Older measurements remain accessible through the second page",
              page.locator('[data-measurement-index="0"]').is_visible()
              and page.locator('[data-measurement-index]').count() == 6)
        act(page, "deleteMeasurement", "0")
        expected["measurements"] = expected["measurements"][1:]
        check("Removing an old outlier preserves chronological neighbors", saved(page) == expected)

        enter(page, "measure", "date", "2020-01-25")
        enter(page, "measure", "weight", "75.5")
        enter(page, "measure", "unit", "kg")
        submit(page, "measure")
        expected["measurements"].append({"date": "2020-01-25", "weight": 75.5, "unit": "kg"})
        check("A corrected measurement saves with the chosen unit and returns history to its newest page",
              saved(page) == expected and page.locator('[data-measurement-index]').count() == 20
              and page.locator('[data-action="measurementPage"][data-value="0"]').count() == 0)

        enter(page, "measure", "weight", "88.5")
        page.evaluate("""() => {
          window.progressOriginalSetItem=Storage.prototype.setItem;
          Storage.prototype.setItem=function(key,value){
            if(this===localStorage&&key==='stride-summit-v1') throw new DOMException('Synthetic quota','QuotaExceededError');
            return window.progressOriginalSetItem.call(this,key,value);
          };
        }""")
        try:
            act(page, "deleteMeasurement", str(len(expected["measurements"]) - 1))
            check("Failed measurement deletion retains exact history and the user's entered correction",
                  saved(page) == expected
                  and page.evaluate('JSON.stringify(s)') == json.dumps(expected, separators=(',', ':'), ensure_ascii=False)
                  and page.locator('#measure [name="weight"]').input_value() == "88.5")
        finally:
            page.evaluate("Storage.prototype.setItem=window.progressOriginalSetItem;delete window.progressOriginalSetItem")

        png = page.evaluate("""() => {const c=document.createElement('canvas');c.width=16;c.height=16;
          c.getContext('2d').fillRect(0,0,16,16);return c.toDataURL().split(',')[1];}""")
        enter(page, "photo", "date", "2020-01-01")
        reveal(page.locator('#photo [name="file"]')).set_input_files(
            {"name": "synthetic-backdated-photo.png", "mimeType": "image/png", "buffer": base64.b64decode(png)})
        submit(page, "photo")
        page.wait_for_function('s.photos.length===3')
        wait_local_writes(page)
        expected = saved(page)
        new_photo = expected["photos"][-1]
        top_ids = page.locator('[data-photo-id]').evaluate_all(
            "rows=>rows.filter(row=>!row.closest('#photo-history')).map(row=>row.dataset.photoId)")
        check("A newly uploaded backdated photo appears in earlier photos, leaving the latest two visible",
              top_ids == ["latest-photo", "middle-photo"]
              and page.locator(f'#photo-history [data-photo-id="{new_photo["id"]}"]').count() == 1
              and [photo['id'] for photo in expected['photos'][:2]] == ['middle-photo', 'latest-photo'])
        open_panel(page, "photo-history")
        act(page, "deletePhoto", new_photo["id"])
        expected["photos"].pop()
        check("Deleting a backdated photo removes only its ID and preserves measurement history", saved(page) == expected)
        roundtrip = page.evaluate("""async passphrase => {
          const raw=JSON.stringify(s),envelope=await encryptSnapshot(s,passphrase);
          return {same:JSON.stringify(await decryptSnapshot(envelope,passphrase))===raw,
            encrypted:!JSON.stringify(envelope).includes('Progress audit fixture')};
        }""", PASSPHRASE)
        check("Legacy measurement entries survive an exact encrypted round trip after corrections",
              roundtrip["same"] and roundtrip["encrypted"])
        page.reload(wait_until="domcontentloaded")
        act(page, "tab", "Progress")
        check("Corrected measurements and retained photos survive reopening", saved(page) == expected)
        check("Progress interactions produce no uncaught browser errors", not errors)
    finally:
        context.close()


def timezone_transfer(browser, options, url, check):
    source = browser.new_context(**options, timezone_id="Pacific/Kiritimati", service_workers="block", accept_downloads=True)
    destination = browser.new_context(**options, timezone_id="Etc/GMT+12", service_workers="block")
    errors = []
    for context in (source, destination):
        context.add_init_script(CLOCK_SCRIPT)
    first, second = source.new_page(), destination.new_page()
    for page in (first, second):
        page.set_default_timeout(15000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept())
    try:
        load(first, url)
        first.evaluate("""() => {
          const data=initial(),date=today(); data.profile.name='Time-zone transfer fixture';
          const plan=buildPlan({sport:'Running',goal:'5K',environment:'Road',level:'Beginner',days:1,duration:30,weeks:4});
          data.plans=[plan];data.logs=[{id:'zone-run',date,sport:'Running',environment:'Road',distance:2,unit:'mi',minutes:24,incline:0,elevation:0,rpe:5}];
          data.meals=[{id:'zone-meal',date,name:'Synthetic meal',servings:1,kcal:400,protein:20,carbs:50,fat:12}];
          data.checks=[{date,energy:'Okay',soreness:'None',sleep:7}];
          data.measurements=[{date,weight:75,unit:'kg'}];
          const c=document.createElement('canvas');c.width=8;c.height=8;c.getContext('2d').fillRect(0,0,8,8);
          data.photos=[{id:'zone-photo',date,data:c.toDataURL('image/jpeg')}];
          localStorage.setItem(KEY,JSON.stringify(data));
        }""")
        first.reload(wait_until="domcontentloaded")
        expected = saved(first)
        act(first, "tab", "Profile")
        enter(first, "encrypted-export", "passphrase", PASSPHRASE)
        with first.expect_download() as download_info:
            submit(first, "encrypted-export")
        payload = Path(download_info.value.path()).read_bytes()
        load(second, url)
        check("Independent browsers share one instant while their calendar dates differ by two days",
              first.evaluate('today()') == '2026-12-15' and second.evaluate('today()') == '2026-12-13')
        act(second, "tab", "Profile")
        enter(second, "restore", "passphrase", PASSPHRASE)
        reveal(second.locator('#restore [name="backup"]')).set_input_files(
            {"name": "cross-time-zone.json", "mimeType": "application/json", "buffer": payload})
        submit(second, "restore")
        second.get_by_text('Backup restored', exact=True).wait_for()
        check("Encrypted transfer preserves every dated record exactly across the date line", saved(second) == expected)
        invalid = second.evaluate("""() => ['2026-12-16','2026-02-30'].map(date=>{
          const candidate=JSON.parse(JSON.stringify(s));candidate.measurements[0].date=date;
          try{validateBackup(candidate);return false}catch(_){return true}
        })""")
        check("Import still rejects impossible calendar dates and dates beyond any current time zone", all(invalid))
        act(second, "tab", "Progress")
        enter(second, "measure", "date", "2026-12-14")
        enter(second, "measure", "weight", "77")
        submit(second, "measure")
        check("New measurements still reject a future local date", saved(second) == expected
              and second.locator('#measure [name="date"]').evaluate('element=>!element.validity.valid'))
        second.reload(wait_until="domcontentloaded")
        check("Transferred date-line records survive reopening without adjustment", saved(second) == expected)
        check("Cross-time-zone transfer produces no uncaught browser errors", not errors)
    finally:
        source.close()
        destination.close()


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    server = None
    url = SITE_URL.rstrip('/') + '/' if SITE_URL else ''
    if not url:
        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/'
    report = {"site": url, "mode": "production" if SITE_URL else "predeployment", "status": "failed",
              "expected_commit": EXPECTED_SHA, "physical_devices": False, "synthetic_data_only": True,
              "engines": {}, "checks": []}
    failures = []
    try:
        with sync_playwright() as playwright:
            for engine, device in (("chromium", "Pixel 7"), ("webkit", "iPhone 13")):
                engine_report = {"device": device, "status": "failed", "checks": []}
                report["engines"][engine] = engine_report
                launch = {}
                if engine == 'chromium' and os.environ.get('STRIDE_CHROMIUM_EXECUTABLE'):
                    launch['executable_path'] = os.environ['STRIDE_CHROMIUM_EXECUTABLE']
                    launch['args'] = ['--no-sandbox']
                browser = getattr(playwright, engine).launch(**launch)
                options = {key: value for key, value in playwright.devices[device].items()
                           if key != 'default_browser_type'}

                def check(label, condition):
                    if not condition:
                        raise AssertionError(label)
                    engine_report['checks'].append(label)
                    report['checks'].append(engine + ': ' + label)
                    print(engine + ': ' + label + ' PASS', flush=True)

                try:
                    progress_corrections(browser, options, url, check, engine_report)
                    timezone_transfer(browser, options, url, check)
                    engine_report['status'] = 'passed'
                except Exception as error:
                    engine_report['error'] = str(error)
                    failures.append(engine + ': ' + str(error))
                    print('FAIL ' + failures[-1], flush=True)
                finally:
                    browser.close()
        if not failures:
            report['status'] = 'passed'
    except Exception as error:
        report['error'] = str(error)
        failures.append('Infrastructure: ' + str(error))
    finally:
        report['checked_at'] = datetime.now(timezone.utc).isoformat()
        report['assertions_passed'] = len(report['checks'])
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=2) + '\n')
        if server:
            server.shutdown()
    if failures:
        raise SystemExit('\n'.join(failures))
    print(f"{len(report['checks'])}/{len(report['checks'])} progress and time-zone checks passed.")


if __name__ == '__main__':
    main()
