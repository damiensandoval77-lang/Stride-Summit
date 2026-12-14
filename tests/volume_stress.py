"""Bounded large-history, schema, and encrypted-round-trip stress on synthetic data."""
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import threading
import time

from playwright.sync_api import sync_playwright
from ui_helpers import reveal

ROOT = Path(__file__).resolve().parents[1]
SITE = os.environ.get("SITE_URL", "").strip()
EXPECTED = os.environ.get("EXPECTED_RELEASE_SHA")
OUT = ROOT / "audit-results" / "volume-stress.json"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    server = None
    url = SITE.rstrip("/") + "/" if SITE else ""
    if not url:
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
    report = {"status": "failed", "site": url, "mode": "production" if SITE else "predeployment",
              "expected_commit": EXPECTED, "synthetic_data_only": True, "physical_devices": False,
              "workouts_per_profile": 1000, "photos_per_profile": 12, "checks": [], "engines": {}}
    failures = []
    try:
        with sync_playwright() as p:
            for engine, device in (("chromium", "Pixel 7"), ("webkit", "iPhone 13")):
                result = {"status": "failed", "checks": [], "page_errors": [], "navigation_ms": []}
                report["engines"][engine] = result
                browser = getattr(p, engine).launch()
                options = {k: v for k, v in p.devices[device].items() if k != "default_browser_type"}
                context = browser.new_context(**options)
                page = context.new_page()
                page.set_default_timeout(15000)
                page.on("pageerror", lambda error, target=result: target["page_errors"].append(str(error)))
                dialogs = []
                page.on("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.dismiss()))

                def check(label, ok):
                    if not ok:
                        raise AssertionError(label)
                    result["checks"].append(label)
                    report["checks"].append(engine + ": " + label)
                    print(engine + ": " + label + " PASS", flush=True)

                try:
                    response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    assert response and response.ok
                    page.locator('nav [data-value="Train"]').wait_for()
                    result["running_commit"] = page.evaluate("window.STRIDE_APP_VERSION")
                    if SITE and EXPECTED:
                        assert result["running_commit"] == EXPECTED
                    fixture = page.evaluate("""() => {
                      const data=initial(),date=n=>{const d=new Date();d.setDate(d.getDate()-n);return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`};
                      data.profile.name='<img src=x onerror=alert(1)>';
                      for(let i=0;i<1000;i++){
                        const base={id:'volume-'+i,date:date(i%366),notes:'Synthetic record '+i};
                        if(i%3===0)data.logs.push({...base,sport:'Strength',environment:'Gym',sets:Array.from({length:4},(_,j)=>({exercise:j%2?'Dumbbell bench press':'Goblet squat',reps:6+i%10,load:10+i%90,unit:i%2?'lb':'kg',rpe:5+i%5}))});
                        else if(i%3===1)data.logs.push({...base,sport:'Running',environment:'Road',distance:1+i%12,unit:i%2?'mi':'km',minutes:20+i%50,incline:0,elevation:i%400,rpe:3+i%6});
                        else data.logs.push({...base,sport:'Climbing',environment:'Indoor bouldering',grade:'V'+i%8,system:'V-scale',attempts:10,completed:i%11,minutes:30+i%40,project:'Synthetic project'});
                      }
                      for(let i=0;i<366;i++){data.checks.push({date:date(i),energy:'Okay',soreness:'None',sleep:7});data.measurements.push({date:date(i),weight:70+i%5,unit:'kg'});}
                      for(const [sport,goal,environment,days] of [['Strength','Build strength','Gym',3],['Running','5K','Road',2],['Climbing','Technique','Indoor bouldering',1]])data.plans.push(buildPlan({sport,goal,environment,days,duration:30,weeks:4,level:'Beginner'}));
                      const canvas=document.createElement('canvas');canvas.width=32;canvas.height=32;canvas.getContext('2d').fillRect(0,0,32,32);
                      for(let i=0;i<12;i++)data.photos.push({id:'photo-'+i,date:date(i),data:canvas.toDataURL('image/jpeg',.5)});
                      data.mealPlan=weeklyMeals();validateBackup(data);
                      const raw=JSON.stringify(data);localStorage.setItem(KEY,raw);localStorage.removeItem(DRAFT_KEY);localStorage.removeItem(ENDURANCE_KEY);
                      return {raw,bytes:new TextEncoder().encode(raw).length};
                    }""")
                    result["fixture_bytes"] = fixture["bytes"]
                    page.reload(wait_until="domcontentloaded")
                    page.locator('nav [data-value="Train"]').wait_for()
                    check("1,000 workouts, 366 check-ins and 12 synthetic photos load exactly",
                          page.evaluate("JSON.stringify(s)") == fixture["raw"])
                    for cycle in range(4):
                        started = time.monotonic()
                        for tab in ("Train", "Fuel", "Progress", "Profile", "Today"):
                            reveal(page.locator(f'nav [data-action="tab"][data-value="{tab}"]')).click()
                            page.wait_for_function("wanted=>tab===wanted", arg=tab)
                            assert page.locator("#app h1").is_visible()
                            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                        result["navigation_ms"].append(round((time.monotonic()-started)*1000))
                        check(f"Large-history navigation cycle {cycle+1} remains usable without mobile overflow", True)
                    check("Navigation leaves every persisted record unchanged",
                          page.evaluate('localStorage.getItem("stride-summit-v1")') == fixture["raw"])
                    check("User text renders without injecting an image or script",
                          page.locator('img[src="x"]').count() == 0 and not dialogs)
                    for attempt in range(3):
                        roundtrip = page.evaluate("""async () => {
                          const raw=JSON.stringify(s),encrypted=await encryptSnapshot(s,'synthetic-volume-passphrase');
                          const restored=await decryptSnapshot(encrypted,'synthetic-volume-passphrase');
                          return {same:JSON.stringify(restored)===raw,logs:restored.logs.length,photos:restored.photos.length,plaintext:JSON.stringify(encrypted).includes('Synthetic record')};
                        }""")
                        check(f"Large encrypted round trip {attempt+1} preserves exact history and photos",
                              roundtrip["same"] and roundtrip["logs"] == 1000 and roundtrip["photos"] == 12 and not roundtrip["plaintext"])
                    boundary = page.evaluate("""async () => {
                      const baseline=JSON.stringify(s), outcomes=[];
                      const mutate=[b=>b.logs.push({...b.logs[0]}),b=>b.logs[0].sets[0].reps=NaN,b=>b.logs[0].sets[0].load=Infinity,
                        b=>b.logs[1].distance=0,b=>b.logs[1].minutes=1441,b=>b.logs[2].completed=301,b=>b.profile.exclude='x'.repeat(201),
                        b=>b.photos[0].data='https://example.invalid/photo.jpg',b=>b.photos[0].data='data:text/html;base64,PHNjcmlwdD4=',
                        b=>b.checks.push({...b.checks[0]}),b=>b.logs[0].date='2026-02-30',b=>b.profile.portionOverride=9,
                        b=>b.logs=Array.from({length:20001},()=>b.logs[0])];
                      for(let round=0;round<3;round++)for(const mutation of mutate){const copy=JSON.parse(baseline);mutation(copy);try{validateBackup(copy);outcomes.push(false)}catch(_){outcomes.push(true)}}
                      let oversized=false;try{await encryptSnapshot({padding:'x'.repeat(5000001)},'synthetic-volume-passphrase')}catch(error){oversized=error.message==='Backup is too large'}
                      return {rejected:outcomes.filter(Boolean).length,total:outcomes.length,oversized,unchanged:JSON.stringify(s)===baseline&&localStorage.getItem(KEY)===baseline};
                    }""")
                    result["invalid_payloads_rejected"] = boundary["rejected"]
                    check("All 39 malformed or excessive records are rejected without changing saved data",
                          boundary["rejected"] == boundary["total"] == 39 and boundary["unchanged"])
                    check("An oversized encrypted export is rejected before encryption", boundary["oversized"])
                    page.reload(wait_until="domcontentloaded")
                    page.locator('nav [data-value="Train"]').wait_for()
                    check("Full history and photos still match after final reload",
                          page.evaluate("JSON.stringify(s)") == fixture["raw"])
                    check("No application JavaScript errors during volume stress", not result["page_errors"])
                    result["status"] = "passed"
                except Exception as error:
                    result["error"] = str(error)
                    failures.append(engine + ": " + str(error))
                finally:
                    context.close()
                    browser.close()
        if not failures:
            report["status"] = "passed"
    except Exception as error:
        failures.append(str(error))
        report["error"] = str(error)
    finally:
        report["checked_at"] = datetime.now(timezone.utc).isoformat()
        report["assertions_passed"] = len(report["checks"])
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps(report, indent=2) + "\n")
        if server:
            server.shutdown()
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"Volume stress PASS: {len(report['checks'])} assertions", flush=True)


if __name__ == "__main__":
    main()
