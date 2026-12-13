"""Verify public hosting using real Chromium and WebKit (iPhone emulation).
Test data is isolated inside temporary browser contexts; no user accounts or data."""
import os, time
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright
URL=os.environ.get('SITE_URL','https://damiensandoval77-lang.github.io/Stride-Summit/').rstrip('/')+'/'
def get(path, marker):
    with urlopen(Request(URL+path,headers={'User-Agent':'Stride-Summit-health-check','Cache-Control':'no-cache'}),timeout=20) as r:
        assert r.status==200, r.status
        assert marker in r.read().decode('utf-8'),path
for attempt in range(8):
    try:
        get('', 'Stride & Summit')
        get('app.js','stride-summit-v1')
        get('style.css','--accent:#38a8ff')
        break
    except Exception as e:
        print(f'Public site check {attempt+1}: {e}',flush=True)
        if attempt==7:raise
        time.sleep(15)
with sync_playwright() as p:
    for engine, device in [('chromium','Pixel 7'),('webkit','iPhone 13')]:
        browser=getattr(p,engine).launch()
        ctx=browser.new_context(**p.devices[device])
        page=ctx.new_page()
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        response=page.goto(URL,wait_until='networkidle',timeout=45000)
        assert response and response.ok
        page.locator('nav button').first.wait_for()
        assert page.locator('nav button').count()==5
        assert page.locator('h1').inner_text()=='Ready to move?'
        assert page.evaluate('getComputedStyle(document.body).backgroundColor')=='rgb(0, 0, 0)'
        assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()")=='#38a8ff'
        page.locator('[data-action=start][data-value=Strength]').click()
        page.locator('#plan button').click()
        page.locator('[data-action=guided]').first.click()
        assert page.locator('#sets [name=exercise]').count()>0
        assert all(page.locator('#sets [name=exercise]').evaluate_all('(els)=>els.map(e=>e.value)'))
        page.locator('[data-action=section][data-value=plan]').click()
        for tab in ['Train','Fuel','Progress','Profile','Today']:
            page.locator(f'nav [data-value="{tab}"]').click()
            assert page.locator('h1').count()==1
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),f'{engine} {tab} overflow'
        page.locator('#recovery button').click()
        page.reload()
        assert page.get_by_text('Recorded',exact=True).count()==1
        assert not errors,errors
        print(f'{engine} / {device}: public site, black/blue theme, guided strength plan, all tabs, layout, reload persistence and JS errors PASS',flush=True)
        ctx.close()
        browser.close()
