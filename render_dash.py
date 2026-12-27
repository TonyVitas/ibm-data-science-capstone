from pathlib import Path
import subprocess,sys,time
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).parent.resolve();S=ROOT/'results/screens'
proc=subprocess.Popen([sys.executable,str(ROOT/'spacex_dash_app.py')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
 with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/tmp/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--no-proxy-server'])
    page=browser.new_page(viewport={'width':1250,'height':1150})
    for i in range(15):
        try:page.goto('http://127.0.0.1:8050/',timeout=4000);break
        except:time.sleep(.4)
    page.wait_for_selector('#pie .main-svg',timeout=20000);page.wait_for_timeout(500)
    page.locator('#pie').screenshot(path=str(S/'dash_pie_all.png')); page.locator('#scatter').screenshot(path=str(S/'dash_scatter_all.png'))
    print('initial charts',flush=True)
    page.locator('#site').click();page.get_by_role('listbox').get_by_text('KSC LC-39A',exact=True).click();page.wait_for_timeout(1000)
    page.locator('#pie').screenshot(path=str(S/'dash_pie_ksc.png'))
    page.locator('#site').click();page.get_by_role('listbox').get_by_text('All sites',exact=True).click();page.wait_for_timeout(700)
    handle=page.get_by_role('slider').last
    handle.focus()
    for _ in range(10):page.keyboard.press('ArrowLeft')
    page.wait_for_timeout(1000)
    print(page.locator('#scatter').inner_text()[:1000],flush=True)
    page.locator('#scatter').screenshot(path=str(S/'dash_scatter_filtered.png'))
    page.screenshot(path=str(S/'dash_full.png'))
    browser.close()
finally:proc.terminate()
