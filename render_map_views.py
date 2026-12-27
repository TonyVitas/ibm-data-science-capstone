"""Render the generated vector Folium maps with Playwright + Chromium."""
from pathlib import Path
import http.server,functools,threading,subprocess,re,concurrent.futures,os
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).parent.resolve()
S=ROOT/'results/screens';S.mkdir(exist_ok=True)
server=http.server.ThreadingHTTPServer(('127.0.0.1',8768),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(ROOT/'results')))
threading.Thread(target=server.serve_forever,daemon=True).start()
files=[ROOT/'results'/f'folium_{f}.html' for f in ['sites','outcomes','proximity']]
urls=set()
for f in files:
 for u in re.findall(r'(?:src|href)="(https://[^"]+)"',f.read_text()):urls.add(u)
def get(url):
    try:
        r=subprocess.run(['curl','-LsS','--max-time','20','-w','\n%{http_code}\n%{content_type}',url],capture_output=True,timeout=22)
        body,stat,mime=r.stdout.rsplit(b'\n',2);return url,(body,int(stat),mime.decode().split(';')[0])
    except:return url,(b'',502,'text/plain')
with concurrent.futures.ThreadPoolExecutor(12) as ex: cache=dict(ex.map(get,urls))
print('Prefetched assets',len(cache),flush=True)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/tmp/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--no-proxy-server'])
    ctx=browser.new_context(viewport={'width':1180,'height':660},device_scale_factor=1,ignore_https_errors=True)
    def external(route):
        url=route.request.url
        if url.startswith(('http://127.0.0.1','data:','blob:')):route.continue_();return
        if url not in cache:
            _,data=get(url);cache[url]=data
        body,stat,mime=cache[url];route.fulfill(status=stat if stat else 502,body=body,content_type=mime or 'application/octet-stream')
    ctx.route('**/*',external)
    page=ctx.new_page()
    page.on('pageerror',lambda e: print('PAGE ERROR',str(e),flush=True))
    for f in os.environ.get('MAPS','sites,outcomes,proximity').split(','):
        page.goto('http://127.0.0.1:8768/folium_'+f+'.html',wait_until='domcontentloaded',timeout=90000);page.wait_for_selector('.leaflet-container',timeout=30000)
        if f=='outcomes':
            page.evaluate("""() => {let map=Object.values(window).find(v=>v instanceof L.Map);map.setView([28.5623,-80.5774],19,{animate:false}); }""")
            page.wait_for_timeout(1100)
            page.evaluate("""() => {let c=Object.values(window).find(v=>v instanceof L.MarkerClusterGroup); let clusters=[];c.eachLayer(l=>{let v=c.getVisibleParent(l); if(v&&v.spiderfy&&!clusters.includes(v))clusters.push(v)});clusters.sort((a,b)=>b.getChildCount()-a.getChildCount());if(clusters[0]){clusters[0].spiderfy();} }""")
        page.wait_for_timeout(1500);page.screenshot(path=str(S/f'folium_{f}.png'));print(f,'saved',flush=True)
    browser.close()
server.shutdown()
