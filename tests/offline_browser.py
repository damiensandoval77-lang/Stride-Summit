from playwright.sync_api import sync_playwright
from ui_helpers import reveal, wait_local_writes
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import threading,functools
root=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
    browser=p.chromium.launch(args=['--no-sandbox'])
    ctx=browser.new_context(viewport={'width':393,'height':852})
    page=ctx.new_page();page.goto(f'http://127.0.0.1:{server.server_port}/')
    page.evaluate("async()=>{await navigator.serviceWorker.register('/sw.js');await navigator.serviceWorker.ready}")
    page.wait_for_function('!!navigator.serviceWorker.controller')
    page.locator('nav [data-action=tab][data-value=Train]').click();wait_local_writes(page)
    reveal(page.locator('[data-action=start][data-value=Strength]')).click();wait_local_writes(page)
    page.locator('#plan button').last.click();wait_local_writes(page)
    ctx.set_offline(True)
    page.reload(wait_until='domcontentloaded')
    assert page.locator('#daily-quote').is_visible() and page.locator('#quote-source').get_attribute('href').startswith('https://')
    assert page.locator('#today-action [data-action=calendarStart]').is_visible()
    page.locator('nav [data-action=tab][data-value=Train]').click();wait_local_writes(page)
    assert page.locator('#my-plan-overview .plan-summary').count()==1
    assert page.evaluate('JSON.parse(localStorage.getItem("stride-summit-v1")).plans.length')==1
    page.locator('[data-action=guided]').first.click();wait_local_writes(page)
    reveal(page.locator('.demo-photo-grid img').first).scroll_into_view_if_needed()
    page.wait_for_function("Array.from(document.querySelectorAll('.demo-photo-grid img')).every(x=>x.complete&&x.naturalWidth>0)")
    page.locator('#guided-set [name=load]').fill('10')
    page.locator('#guided-set [name=rpe]').select_option('7')
    page.locator('#guided-set button').last.click();wait_local_writes(page)
    page.reload(wait_until='domcontentloaded')
    page.locator('[data-action=resumeDraft]').click();wait_local_writes(page)
    assert page.get_by_text('1 sets completed',exact=True).count()==1
    print('Offline shell, local photos, workout completion and draft recovery PASS')
    browser.close()
