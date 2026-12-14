"""Crate: Library status tags in All and an artist's songs (v2.34). Run: python3 crate/tests/test_statustag.py"""
import json, subprocess, time, sys, os
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
srv=subprocess.Popen([sys.executable,"-m","http.server","8772","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8772/crate/?test"
FAKE_YT="""
window.YT={Player:function(id,opts){const self=this;let st=-1,t=0;self.calls=[];window.__yt=self;
 const emit=s=>{st=s;opts.events.onStateChange&&opts.events.onStateChange({data:s})};
 self.loadVideoById=o=>{if(typeof o==='string')o={videoId:o};self.calls.push(o);t=o.startSeconds||0;emit(1)};
 self.getCurrentTime=()=>t;self.getDuration=()=>200;self.getPlayerState=()=>st;self.playVideo=()=>emit(1);self.pauseVideo=()=>emit(2);self.stopVideo=()=>{st=5};self.seekTo=x=>{t=x};
 setTimeout(()=>opts.events.onReady&&opts.events.onReady(),10)}};
setTimeout(()=>window.onYouTubeIframeAPIReady&&window.onYouTubeIframeAPIReady(),0);"""
def router(route):
    url=route.request.url
    if url.startswith("http://localhost"): return route.continue_()
    if "youtube.com/iframe_api" in url: return route.fulfill(status=200,content_type="text/javascript",body=FAKE_YT)
    return route.abort()
items={}
for i in range(20):
    vid=f"vid{i:08d}"; items[vid]=dict(id=vid,t=f"Artist {i} - Song {i}",c=f"C{i}",cid="UC",d=200,added=1764000000000+i,plays=0,soft=0,status="active",src="link")
state={"settings":{"key":"","round":8,"max":10,"bonus":2,"rotate":1,"countAfter":30,"minDur":60,"chLimit":200,"gArt":0,"gDesc":0,"resumeMin":5,"autoSplit":True,"pick":"newest","block":"cover","announce":False,"annText":"x","keepAlive":True,"lockCtl":False,"quota":{"day":"","used":0}},
 "items":items,"queue":[],"pos":0,"roundNo":1,"log":[],"subs":[]}
for k,st in {"hk":"hard","ks":"keep","un":"ignore","dr":"dropped"}.items():
    vid=k+"0"*9; items[vid]=dict(id=vid,t="Tagged - "+k,c="Tagged",cid="UC",d=200,added=1765000000000,plays=10,soft=0,status=st,src="link")
fails=[]
def check(c,m):
    print(("PASS " if c else "FAIL ")+m)
    if not c: fails.append(m)
def boot(pg):
    pg.goto("http://localhost:8772/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(400); pg.click("#start"); pg.wait_for_timeout(400)
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True)
    errs=[]
    ctx=b.new_context(viewport={"width":360,"height":740},device_scale_factor=2); ctx.route("**/*",router); pg=ctx.new_page(); pg.on("pageerror",lambda e:errs.append(str(e)))
    boot(pg)
    pg.click("#nav [data-v=lib]"); pg.wait_for_timeout(200); pg.click("[data-lf=all]"); pg.wait_for_timeout(200)
    tag=lambda sel: (pg.locator(sel+" .st").all_inner_texts() or [""])[0]
    for k,want in {"hk":"Hard keep","ks":"Keep suggestion","un":"Undecided","dr":"Dropped"}.items():
        check(tag("#llist .row[data-id=%s]"%(k+"0"*9))==want, "All: %s tagged %r"%(k,want))
    check(pg.locator("#llist .row[data-id=vid00000000] .st").count()==0, "All: backlog song has no tag")
    pg.fill("#lq","Tagged"); pg.wait_for_timeout(200)
    pg.locator("#llist .row").first.scroll_into_view_if_needed(); pg.evaluate("window.scrollBy(0,200)"); pg.wait_for_timeout(150)
    pg.screenshot(path="/tmp/statustag.png")
    pg.fill("#lq",""); pg.wait_for_timeout(100)
    pg.click("[data-lf=ignore]"); pg.wait_for_timeout(200)
    check(pg.locator("#llist .st").count()==0, "single-status filter shows no tags")
    pg.click("[data-lf=artists]"); pg.wait_for_timeout(200)
    pg.locator("#llist [data-a=artopen]", has_text="Tagged").first.click(); pg.wait_for_timeout(200)
    check(pg.locator("#llist .row .st").count()==4, "artist's songs are tagged: %d"%pg.locator("#llist .row .st").count())
    pg.click("#nav [data-v=keeps]"); pg.wait_for_timeout(200)
    check(pg.locator("#klist .st").count()==0, "Keeps tab shows no tags")
    check(not errs, "no page errors %s"%errs)
    b.close()
srv.terminate()
print("\n%d failed"%len(fails) if fails else "\nall passed"); sys.exit(1 if fails else 0)
