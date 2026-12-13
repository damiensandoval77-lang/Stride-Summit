from playwright.sync_api import sync_playwright
from pathlib import Path
import threading, http.server, functools, base64, json
ROOT=Path(__file__).resolve().parents[1]
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}'
passed=[]
with sync_playwright() as p:
    browser=p.chromium.launch(args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':393,'height':852},device_scale_factor=1,accept_downloads=True)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('dialog',lambda d:d.accept())
    def check(name,condition):
        assert condition,name
        passed.append(name)
    def act(a,v=None):
        q=f'[data-action="{a}"]'+(f'[data-value="{v}"]' if v is not None else '')
        page.locator(q).first.click()
    def fill(n,v):page.locator(f'[name="{n}"]').first.fill(str(v))
    def submit(id):page.locator(f'#{id} button[type="submit"], #{id} button:not([type]):not([data-action])').last.click()
    def state():return page.evaluate('JSON.parse(localStorage.getItem("stride-summit-v1"))')
    page.goto(url)
    check('Today loads',page.locator('h1').inner_text()=='Ready to move?')
    check('Five tabs',page.locator('nav button').count()==5)
    check('Mobile width',page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
    submit('recovery');check('Recovery saved',len(state()['checks'])==1)
    submit('recovery');check('Daily check-in deduplicated',len(state()['checks'])==1)
    act('start','Strength');fill('exercise','Bench press');fill('load',95);act('addSet');page.locator('[name="exercise"]').nth(1).fill('Squat');page.locator('[name="load"]').nth(1).fill('135');submit('log');check('Multi-set strength log',len(state()['logs'][0]['sets'])==2)
    act('sport','Running');fill('distance',3);fill('minutes',30);submit('log');check('Running distance and time',state()['logs'][-1]['minutes']==30)
    act('sport','Climbing');fill('grade','   ');fill('attempts',4);fill('completed',1);submit('log');check('Whitespace grade rejected',len(state()['logs'])==2);fill('grade','V3');fill('completed',5);submit('log');check('Invalid completions rejected',len(state()['logs'])==2)
    fill('completed',3);submit('log');check('Climbing log',state()['logs'][-1]['completed']==3)
    act('section','plan');submit('plan');check('Four-week plan',len(state()['plans'][0]['weeks'])==4);check('Recovery week',state()['plans'][0]['weeks'][3]['recovery']);act('advance');check('Week advance',state()['plans'][0]['currentWeek']==1)
    act('section','history');check('History renders',page.get_by_text('3/4 completed',exact=False).count()>0)
    act('tab','Fuel');act('generateMenu');check('Seven-day menu',len(state()['mealPlan'])==7);first=state()['mealPlan'][0]['recipes'][0];page.locator('details').first.evaluate('(e)=>e.open=true');act('swapMenu','1:0');check('Weekly meal swap',state()['mealPlan'][0]['recipes'][0]!=first);act('meal','oats');check('Meal logged',state()['meals'][0]['protein']==23);act('shopping','oats');check('Shopping list generated',len(state()['shopping'])==4);act('toggleShopping');check('Shopping item marked',state()['shopping'][0]['done']);act('mealGoal','Higher protein');check('Protein ordering',page.locator('[data-action="meal"]').first.get_attribute('data-value')=='chicken')
    fill('servings',2);submit('servings');act('meal','tofu');check('Servings scale totals',state()['meals'][-1]['protein']==56)
    act('tab','Progress');check('Strength estimate chart',page.get_by_text('estimated 1RM (lb)',exact=False).count()>0);act('progressSport','Running');check('Run pace chart',page.get_by_text('pace (min/mi',exact=False).count()>0);act('progressSport','Climbing');check('Climbing chart',page.get_by_text('3 sends').count()>0);fill('weight',170);submit('measure');check('Weight saved',state()['measurements'][0]['weight']==170)
    data=page.evaluate("()=>{let c=document.createElement('canvas');c.width=16;c.height=16;c.getContext('2d').fillRect(0,0,16,16);return c.toDataURL().split(',')[1]}")
    page.locator('input[type=file]').set_input_files({'name':'test.png','mimeType':'image/png','buffer':base64.b64decode(data)});submit('photo');page.wait_for_selector('img.photo');check('Photo stored locally',len(state()['photos'])==1)
    act('tab','Profile');fill('name','Test athlete');page.locator('[name="diet"]').select_option('Vegan');submit('profile');check('Profile saved',state()['profile']['name']=='Test athlete');act('tab','Fuel');check('Vegan filtering',page.locator('[data-action="meal"]').count()==2)
    act('tab','Profile');check('Research links',page.locator('a[href*="pubmed"]').count()==4);check('AI paused',page.get_by_text('AI coaching paused').count()==1)
    with page.expect_download() as dl:act('export')
    check('Export downloadable',dl.value.suggested_filename=='stride-summit-data.json')
    backup=state()
    page.locator('#restore input').set_input_files({'name':'bad.json','mimeType':'application/json','buffer':b'{"logs":[]}'})
    submit('restore');page.get_by_text('Invalid or unsupported backup',exact=False).wait_for();check('Invalid backup leaves data intact',state()==backup)
    bad=json.loads(json.dumps(backup));bad['photos'][0]['data']='https://example.com/photo'
    page.locator('#restore input').set_input_files({'name':'bad-photo.json','mimeType':'application/json','buffer':json.dumps(bad).encode()})
    submit('restore');page.get_by_text('Invalid or unsupported backup',exact=False).wait_for();check('Remote photo reference rejected',state()==backup)
    act('reset');check('Data cleared before restore',len(state()['logs'])==0)
    page.locator('#restore input').set_input_files({'name':'backup.json','mimeType':'application/json','buffer':json.dumps(backup).encode()})
    submit('restore');page.get_by_text('Backup restored',exact=True).wait_for();check('Valid backup restores all data',state()==backup)
    page.reload();check('Persistence after reload',len(state()['logs'])==3 and len(state()['photos'])==1);check('Journey daily cap',page.get_by_text('30 XP',exact=True).count()==1)
    check('No JS errors',not errors)
    for width in (320,375,430,768):
        page.set_viewport_size({'width':width,'height':852})
        for name in ('Today','Train','Fuel','Progress','Profile'):
            act('tab',name);check(f'{name} fits {width}px',page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
    page.set_viewport_size({'width':393,'height':852})
    page.evaluate('localStorage.clear()');page.reload();act('tab','Profile');act('demo');act('tab','Today');page.screenshot(path=str(ROOT/'today.png'),full_page=False);act('tab','Train');page.screenshot(path=str(ROOT/'train.png'),full_page=False);act('tab','Progress');page.screenshot(path=str(ROOT/'progress.png'),full_page=False)
    act('tab','Profile');act('reset');check('Reset clears data',len(state()['logs'])==0 and not state()['demo']);browser.close()
print(f'{len(passed)} real browser checks passed: '+', '.join(passed))
