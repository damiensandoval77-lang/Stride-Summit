"""Verify public hosting using real Chromium and WebKit (iPhone emulation).
Test data is isolated inside temporary browser contexts; no user accounts or data."""
import json, os, re, time
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime, timezone
from html import unescape
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright
from ui_helpers import reveal, open_panel, quote_snapshot, wait_local_writes
URL=os.environ.get('SITE_URL','https://damiensandoval77-lang.github.io/Stride-Summit/').rstrip('/')+'/'
REPORT_DIR=Path(__file__).resolve().parents[1]/'audit-results'
# Availability remains observable when a separate release-identity gate fails.
# A passing smoke test alone never claims the expected commit was published.
report={'site':URL,'status':'failed','physical_devices':False,
        'expected_commit':os.environ.get('EXPECTED_RELEASE_SHA'),
        'verified_commit':os.environ.get('VERIFIED_RELEASE_SHA') or None,'engines':{}}
def save_report():
    report['checked_at']=datetime.now(timezone.utc).isoformat()
    REPORT_DIR.mkdir(exist_ok=True)
    (REPORT_DIR/'live-browser.json').write_text(json.dumps(report,indent=2)+'\n')
def get(path, marker, *, html_response=False):
    with urlopen(Request(URL+path,headers={'User-Agent':'Stride-Summit-health-check','Cache-Control':'no-cache'}),timeout=20) as r:
        assert r.status==200, r.status
        body=r.read().decode('utf-8')
        if html_response:body=unescape(body)
        assert marker in body, f'{URL+path}: expected marker {marker!r} was not found'
def run_checks():
    for attempt in range(8):
        try:
            get('', 'Stride & Summit', html_response=True)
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
            page.set_default_timeout(12000)
            errors=[]
            passed=[]
            report['engines'][engine]={'device':device,'checks':passed}
            page.on('pageerror',lambda e:(errors.append(str(e)),print('Browser error:',str(e),flush=True)))
            page.on('dialog',lambda d:d.accept())
            def check(label, ok):
                assert ok, f'{engine}: {label}'
                passed.append(label)
                print(f'{engine}: {label} PASS',flush=True)
            def act(action,value=None):
                selector=f'[data-action="{action}"]'
                if value is not None:selector+=f'[data-value="{value}"]'
                reveal(page.locator(selector).first).click()
                wait_local_writes(page)
            def state():
                return page.evaluate('JSON.parse(localStorage.getItem("stride-summit-v1"))')
            def submit(form):
                reveal(page.locator(f'#{form} button:not([type]):not([data-action]), #{form} button[type=submit]').last).click()
                wait_local_writes(page)
            def fill(name,value):
                reveal(page.locator(f'[name="{name}"]').first).fill(str(value))
            response=page.goto(URL,wait_until='networkidle',timeout=45000)
            check('Public HTTPS loads',response and response.ok)
            page.locator('nav button').first.wait_for()
            check('Five tabs',page.locator('nav button').count()==5)
            check('New user homepage',page.locator('h1').inner_text()=='Ready to move?')
            check('My Plan and Meals are visible bottom tabs','My Plan' in page.locator('nav [data-value=Train]').inner_text() and 'Meals' in page.locator('nav [data-value=Fuel]').inner_text())
            check('Today keeps recovery collapsed and the calendar on My Plan',page.locator('#recovery-panel').get_attribute('open') is None and not page.locator('#recovery [name=energy]').is_visible() and page.get_by_text('Your weekly calendar',exact=True).count()==0 and page.locator('#app .today-meals-card, #app #weekly-calendar, #app .week-grid, #app .plan-summary, #app .plan-meal, #app #plan, #app #onboard').count()==0 and page.locator('#today-action [data-action]').count()==1)
            catalog=page.evaluate('motivationQuotes.map(({id,text,author,source})=>({id,text,author,source}))')
            quote_ids={item['id'] for item in catalog}
            check('Motivation library includes David Goggins and credited HTTPS sources',len(catalog)>=2 and len(quote_ids)==len(catalog) and any(item['author']=='David Goggins' for item in catalog) and all(item['id'] and item['text'] and item['author'] and urlsplit(item['source']).scheme=='https' and urlsplit(item['source']).netloc for item in catalog))
            initial_quote=quote_snapshot(page)
            check('Daily quote and its author source are visible',page.locator('#daily-motivation').is_visible() and page.locator('#daily-quote').is_visible() and page.locator('#quote-source').is_visible() and initial_quote in catalog)
            act('tab','Profile');act('tab','Today');assert quote_snapshot(page)==initial_quote;page.reload(wait_until='domcontentloaded')
            check('Daily quote stays stable across navigation and reload',quote_snapshot(page)==initial_quote)
            saved_before_quotes=state();seen_quotes={initial_quote['id']}
            for offset in range(1,len(catalog)+1):
                act('nextQuote');displayed=quote_snapshot(page)
                assert displayed in catalog and page.locator('#quote-source').is_visible()
                if offset==1:assert displayed['id']!=initial_quote['id']
                seen_quotes.add(displayed['id'])
            check('Another quote cycles all credited entries without changing saved data',seen_quotes==quote_ids and displayed==initial_quote and state()==saved_before_quotes)
            act('nextQuote');selected_quote=quote_snapshot(page);act('tab','Profile');act('tab','Today')
            check('Manually selected quote survives Today rerenders',quote_snapshot(page)==selected_quote)
            act('onboard');check('Today primary action opens program setup',page.locator('#onboard').is_visible());act('planOverview')
            check('My Plan has its own overview',page.locator('h1').inner_text()=='My Plan' and page.locator('#my-plan-overview').is_visible() and not page.locator('#plan').is_visible() and not page.locator('#log').is_visible());act('tab','Today')
            check('Black background',page.evaluate('getComputedStyle(document.body).backgroundColor')=='rgb(0, 0, 0)')
            check('Bright blue accent',page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()")=='#38a8ff')
            act('tab','Train');act('start','Strength')
            check('Plan builder is primary',page.locator('#plan').is_visible() and page.locator('#log').count()==0)
            submit('plan')
            check('Strength plan generated',len(state()['plans'])==1 and len(state()['plans'][0]['weeks'])==4)
            act('guided')
            check('One exercise shown',page.locator('#current-exercise').inner_text()=='Goblet squat' and page.locator('#guided-set').count()==1)
            check('Technique diagrams available',page.locator('.pose-grid svg').count()==2)
            reveal(page.locator('.demo-photo-grid img').first).scroll_into_view_if_needed();page.wait_for_function("Array.from(document.querySelectorAll('.demo-photo-grid img')).every(x=>x.complete&&x.naturalWidth>0)");check('Published photos decode',page.locator('.demo-photo-grid img').count()==2)
            act('guideMotion');check('Animation plays',page.locator('.motion-demo animate').count()>0);act('guideMotion')
            act('exerciseSwap');act('chooseExercise','Bodyweight squat');check('Exercise substitution works',page.locator('#current-exercise').inner_text()=='Bodyweight squat')
            check('First-session load not invented',page.locator('#guided-set [name=load]').input_value()=='')
            for n in range(8):
                fill('load',10 if n>=2 else 0);page.locator('#guided-set [name=rpe]').select_option('7');submit('guided-set')
                if n==0:
                    check('Rest timer starts',page.locator('#rest-clock').count()==1);page.reload();check('Today prioritizes the unfinished workout',page.locator('#today-action [data-action=resumeDraft]').is_visible() and page.locator('#today-action [data-action=planOverview], #today-action [data-action=onboard]').count()==0 and page.locator('#daily-quote').is_visible());act('resumeDraft');check('Draft survives reload',page.get_by_text('1 sets completed',exact=True).count()==1);act('skipRest');check('Rest timer can be skipped',page.locator('#rest-clock').count()==0)
            check('Session summary before saving',page.get_by_text('Session summary',exact=True).count()==1)
            act('finishGuided');check('Guided session recorded',state()['logs'][-1]['planSlot']==0 and len(state()['logs'][-1]['sets'])==8)
            check('Guided strength completion',state()['logs'][-1]['planSlot']==0 and state()['logs'][-1]['sport']=='Strength')
            act('planOverview');check('Next workout automatically advances',page.locator('.plan-summary').filter(has_text='Strength').locator('.plan-summary-meta').is_visible() and '1 completed' in page.locator('.plan-summary').filter(has_text='Strength').locator('.plan-summary-meta').inner_text())
            act('tab','Train');act('sport','Running');fill('days',2);submit('plan');act('guided')
            check('Running targets prescribed',page.locator('#log [name=minutes]').input_value()=='20' and 'Target 20 min' in page.locator('#app').inner_text())
            act('enduranceToggle');check('Running timer starts',page.locator('[data-action=enduranceToggle]').inner_text()=='Pause timer');check('Guided running block present',page.locator('#endurance-stage').inner_text()=='Warm up');act('enduranceToggle');check('Running timer pauses',page.locator('[data-action=enduranceToggle]').inner_text()=='Resume timer')
            fill('distance',2);submit('log')
            check('Running workout completed',state()['logs'][-1]['sport']=='Running' and state()['logs'][-1]['planSlot']==0)
            act('tab','Train');act('sport','Climbing');fill('days',1);submit('plan');act('guided')
            check('Climbing session prescribed',page.locator('#log [name=minutes]').input_value()=='20' and 'Target 20 min' in page.locator('#app').inner_text())
            fill('grade','V2');fill('attempts',4);fill('completed',2);submit('log')
            check('Climbing workout completed',state()['logs'][-1]['sport']=='Climbing' and state()['logs'][-1]['planSlot']==0)
            act('tab','Train');open_panel(page,'weekly-calendar')
            check('My Plan shows current programs and the weekly calendar',page.locator('#my-plan-overview').is_visible() and page.get_by_text('Your weekly calendar',exact=True).is_visible() and all(sport in page.locator('#my-plan-overview').inner_text() for sport in ['Strength','Running','Climbing']))
            act('tab','Fuel');act('generateMenu')
            check('Seven-day meal program',len(state()['mealPlan'])==7 and len(state()['meals'])==0)
            act('tab','Today')
            check('Populated Today has one action and no repeated plan or meals',page.locator('#daily-motivation').is_visible() and page.locator('#today-action [data-action=planOverview]').is_visible() and page.locator('#today-action [data-action]').count()==1 and page.locator('#app .today-meals-card, #app #weekly-calendar, #app .week-grid, #app .plan-summary, #app .plan-meal, #app #plan, #app #onboard, #app [data-action=start], #app [data-action=guided], #app [data-action=tab][data-value=Fuel]').count()==0)
            act('tab','Fuel')
            check('Published USDA nutrient sources available',page.evaluate('recipes.every(r=>Array.isArray(r.nutritionSource)&&r.nutritionSource.length>0)'))
            check('No standalone food diary',page.locator('[data-action=meal]').count()==0)
            key=page.locator('details[open] [data-action=swapMenu]').first.get_attribute('data-value')
            act('swapMenu',key)
            check('Plan-compatible swaps available',page.locator('[data-action=chooseSwap]').count()>0)
            act('chooseSwap')
            check('No meal completion required',page.locator('[data-action=plannedMeal]').count()==0 and len(state()['meals'])==0)
            act('weeklyShopping')
            check('Shopping list generated',len(state()['shopping'])>0)
            act('tab','Progress')
            check('Strength history chart',page.get_by_text('estimated 1RM (lb)',exact=False).count()>0)
            act('exercise','bodyweight squat')
            check('Bodyweight chart after exercise swap',page.get_by_text('bodyweight reps per set',exact=False).count()>0)
            act('exercise','dumbbell bench press')
            check('Weighted chart remains available',page.get_by_text('estimated 1RM (lb)',exact=False).count()>0)
            act('progressSport','Running')
            check('Running history chart',page.get_by_text('pace (min/mi',exact=False).count()>0)
            act('progressSport','Climbing')
            check('Climbing history chart',page.locator('.metric').filter(has_text='2 sends').count()==1)
            for tab in ['Train','Fuel','Progress','Profile','Today']:
                act('tab',tab)
                check(f'{tab} mobile layout',page.locator('h1').count()==1 and page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            submit('recovery')
            page.reload()
            check('Data persists after reload',len(state()['logs'])==3 and len(state()['plans'])==3 and len(state()['meals'])==0 and len(state()['checks'])==1 and 'Recorded' in page.locator('#recovery-panel > summary').inner_text())
            act('tab','Profile');act('reset');act('tab','Train');act('onboard');page.locator('[name=adult]').select_option('yes');fill('bodyWeight',176);submit('onboard')
            check('Unified onboarding creates training and nutrition',len(state()['plans'])==1 and len(state()['mealPlan'])==7)
            act('tab','Fuel');open_panel(page,'nutrition-guidance');check('Protein guidance available',page.get_by_text('General daily protein guide',exact=False).count()==1)
            # Independent known-ingredient expectations, not the app's own filter as its oracle.
            for excluded in ['wheat','gluten']:
                act('tab','Profile');page.locator('#profile [name=diet]').select_option('Any')
                page.locator('#profile [name=exclude]').fill(excluded);submit('profile');act('tab','Fuel');act('generateMenu')
                forbidden={'eggs','bean-wrap','turkey','chickpea','cottage-toast','bean-pasta','chicken-wrap','white-bean-toast','hummus-breakfast-wrap','egg-spinach-sandwich','peanut-tofu-pasta','chickpea-sandwich','white-bean-vegetable-soup','tempeh-couscous','egg-couscous-salad','yogurt-spinach-pasta','chicken-orange-couscous','tuna-white-bean-toast','salmon-spinach-pasta'}
                if excluded=='gluten':forbidden.update({'oats','peanut-oats','yogurt','apple-chia-oats','blueberry-soy-smoothie','lentil-savory-oats','lentil-potato-cakes'})
                menu_ids={recipe for day in state()['mealPlan'] for recipe in day['recipes']}
                eligible_ids=set(page.evaluate('eligible().map(recipe=>recipe.id)'))
                act('swapMenu')
                swap_ids=set(page.locator('[data-action=chooseSwap]').evaluate_all('(buttons)=>buttons.map(button=>button.dataset.value.split(":")[2])'))
                check(f'{excluded.capitalize()} exclusion removes known bread and toast from recipes, menus and swaps',len(state()['mealPlan'])==7 and bool(swap_ids) and not (forbidden & (menu_ids|eligible_ids|swap_ids)))
            act('tab','Profile');open_panel(page,'account-panel');check('Hosted account pilot visible',page.locator('#cloud-login').is_visible() and page.locator('#cloud-login select[name=mode] option').count()==1)
            page.get_by_text('Forgot account password?',exact=True).click()
            check('Account recovery form available',page.locator('#cloud-recovery [name=email]').is_visible() and page.get_by_role('button',name='Send recovery email',exact=True).is_visible())
            panel=page.locator('#pwa-panel')
            reveal(panel)
            version=page.evaluate('window.STRIDE_APP_VERSION')
            version_node=panel.locator('[data-pwa-version]')
            verified=os.environ.get('VERIFIED_RELEASE_SHA')
            check('Install controls and running release version visible',
                  isinstance(version,str) and re.fullmatch(r'[0-9a-f]{40}',version)
                  and version_node.get_attribute('data-pwa-version-full')==version
                  and version_node.inner_text()==version[:8]
                  and (not verified or version==verified)
                  and panel.get_by_role('button',name='Check for updates',exact=True).is_visible())
            panel.locator('[data-pwa-offline][data-pwa-ready="true"]').wait_for(timeout=60000)
            check('Offline shell verified in this browser','saved and verified' in panel.locator('[data-pwa-offline]').inner_text())
            panel.get_by_role('button',name='Check for updates',exact=True).click()
            panel.locator('[data-pwa-status][data-pwa-update-state="checked"]').wait_for(timeout=60000)
            check('Visible update check completes',
                  'No update is waiting' in panel.locator('[data-pwa-status]').inner_text()
                  and panel.locator('[data-pwa-version]').get_attribute('data-pwa-version-full')==version)
            help=panel.locator('details[data-pwa-install-help]')
            help.locator('summary').click()
            apple_help=help.locator('p').filter(has_text=re.compile(r'^On iPhone or iPad,'))
            check('Device installation guidance visible',apple_help.is_visible()
                  and 'Add to Home Screen' in apple_help.inner_text()
                  and 'Open as Web App' in apple_help.inner_text())
            icon=page.evaluate("""async()=>{
                const link=document.querySelector('link[rel="apple-touch-icon"]');
                if(!link)return null;
                const url=new URL(link.href),picture=new Image();picture.src=url.href;
                await picture.decode();
                return {sameOrigin:url.origin===location.origin,width:picture.naturalWidth,height:picture.naturalHeight};
            }""")
            check('Apple Home Screen icon decodes',icon and icon['sameOrigin'] and icon['width']>=180 and icon['height']>=180)
            check('Browser connection status explicit','Browser connection: online.' in panel.locator('[data-pwa-network]').inner_text()
                  and 'does not guarantee server availability' in panel.locator('[data-pwa-network]').inner_text())
            alias=ctx.new_page()
            alias.on('pageerror',lambda error:errors.append(str(error)))
            alias.goto(URL+'stride-and-summit.html?alias-audit=1#alias-check',wait_until='domcontentloaded')
            alias.wait_for_url(URL+'?alias-audit=1#alias-check')
            alias.locator('nav [data-action="tab"][data-value="Fuel"]').wait_for()
            check('Historical HTML link reaches the same current app and preserves its URL context',
                  alias.evaluate('window.STRIDE_APP_VERSION')==version
                  and alias.url==URL+'?alias-audit=1#alias-check')
            alias.close()
            check('No JavaScript errors',not errors)
            print(f'{engine} / {device}: {len(passed)} live end-to-end checks PASS',flush=True)
            ctx.close()
            browser.close()
    report['status']='passed'

def main():
    try:
        run_checks()
    except BaseException as exc:
        report["error"]=str(exc)
        raise
    finally:
        # Write before interpreter shutdown; failures must fail the CI step.
        save_report()

if __name__=="__main__":
    main()
