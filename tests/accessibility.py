"""Automated axe WCAG A/AA scan and keyboard/mobile target checks.
Automated checks do not establish complete accessibility conformance."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
from ui_helpers import reveal, open_panel, wait_local_writes
import functools,threading
ROOT=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
    browser=p.chromium.launch(args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':393,'height':852},reduced_motion='reduce')
    page.goto(f'http://127.0.0.1:{server.server_port}/')
    page.keyboard.press('Tab')
    assert page.locator('.skip-link').evaluate('(e)=>document.activeElement===e'),'skip link should be first tab stop'
    page.keyboard.press('Enter')
    assert page.locator('main').evaluate('(e)=>document.activeElement===e'),'skip link should move focus to main'
    page.add_script_tag(path=str(ROOT/'.audit/node_modules/axe-core/axe.min.js'))
    scanned=[]
    def audit(name):
        result=page.evaluate("""async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})""")
        violations=[{'id':v['id'],'impact':v['impact'],'nodes':[n['target'] for n in v['nodes']]} for v in result['violations']]
        print(name,'axe violations',violations,flush=True)
        assert not violations,(name,violations)
        scanned.append(name)
    def act(a,v=None):
        reveal(page.locator(f'[data-action="{a}"]'+(f'[data-value="{v}"]' if v is not None else '')).first).click()
        wait_local_writes(page)
    open_panel(page,'recovery-panel');audit('Today and expanded recovery check-in')
    act('tab','Train');assert page.locator('h1').evaluate('(e)=>document.activeElement===e');audit('My Plan overview')
    act('start','Strength');audit('Plan builder')
    page.locator('#plan button').last.click();wait_local_writes(page);audit('Training plan')
    act('guided');audit('Guided workout')
    act('tab','Fuel');act('generateMenu');act('weeklyShopping')
    for panel_id in ['nutrition-guidance','recipe-library','food-preferences','extra-fuel','shopping-panel']:open_panel(page,panel_id)
    grocery_delete=page.locator('#shopping-panel [data-action="deleteShopping"]')
    assert grocery_delete.count()>0
    assert grocery_delete.evaluate_all('(buttons)=>buttons.every(button=>{const box=button.getBoundingClientRect();return box.width>=44&&box.height>=44})'),'grocery delete controls must remain usable touch targets'
    audit('Nutrition with expanded recipe library and shopping controls')
    act('tab','Progress');audit('Progress')
    act('tab','Profile')
    for panel_id in ['backup-panel','account-panel','app-settings','research-panel','privacy-panel']:open_panel(page,panel_id)
    audit('Profile and expanded account, backup and app settings')
    for tab in ['Today','Train','Fuel','Progress','Profile']:
        act('tab',tab)
        assert page.evaluate("Array.from(document.querySelectorAll('nav button')).every(e=>e.getBoundingClientRect().height>=44)")
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    print(f'Accessibility: {len(scanned)} WCAG A/AA automated scans, skip link, navigation focus, touch targets and mobile width PASS',flush=True)
    browser.close()
