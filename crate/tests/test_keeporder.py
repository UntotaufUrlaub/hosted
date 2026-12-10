"""Crate: Keeps order chips: Newest = when it became a keep, Added to Crate = first added (v2.31). Run: python3 crate/tests/test_keeporder.py"""
import json, subprocess, time, sys, os
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
srv=subprocess.Popen([sys.executable,"-m","http.server","8771","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8771/crate/?test"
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
T=1764000000000
for k,(add,ret) in {"kA":(1,20),"kB":(2,30),"kC":(3,10)}.items():
    vid=k+"0"*(11-len(k)); items[vid]=dict(id=vid,t="Art - "+k,c="Ch "+k,cid="UC",d=200,added=T+add*1000,retiredAt=T+ret*1000,plays=10,soft=1,status="keep",src="link")
# a stale hard-keep time on a song that came back from rotation must not win
items["kB000000000"]["keptAt"]=T+5000
fails=[]
def check(c,m):
    print(("PASS " if c else "FAIL ")+m)
    if not c: fails.append(m)
def boot(pg):
    pg.goto("http://localhost:8771/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(400); pg.click("#start"); pg.wait_for_timeout(400)
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True)
    errs=[]
    ctx=b.new_context(viewport={"width":360,"height":740}); ctx.route("**/*",router); pg=ctx.new_page(); pg.on("pageerror",lambda e:errs.append(str(e)))
    boot(pg)
    pg.click("#nav [data-v=keeps]"); pg.wait_for_timeout(200); pg.click("[data-kf=keep]"); pg.wait_for_timeout(200)
    names=lambda: [x.split("Art - ")[1] for x in pg.locator("#klist .row b").all_inner_texts()]
    chips=pg.locator("#kord button").all_inner_texts()
    check(chips==["Newest","Added to Crate","By artist","Similar"], "Keeps shows the extra chip next to Newest: %s"%chips)
    pg.click("#kord [data-ord=date]"); pg.wait_for_timeout(150)
    check(names()==["kB","kA","kC"], "Newest: latest to become a keep suggestion on top, a stale hard-keep time is ignored: %s"%names())
    pg.click("#kord [data-ord=added]"); pg.wait_for_timeout(150)
    check(names()==["kC","kB","kA"], "Added to Crate: latest first added on top")
    check(pg.locator("#kord .on").inner_text()=="Added to Crate", "the chip shows as chosen")
    pg.screenshot(path="/tmp/keeporder.png")
    pg.click("#nav [data-v=lib]"); pg.wait_for_timeout(200)
    lc=pg.locator("#lord button").all_inner_texts()
    check("Added to Crate" not in lc and pg.locator("#lord .on").inner_text()=="Newest", "Library has no extra chip; Newest shows as chosen")
    pg.click("#nav [data-v=keeps]"); pg.wait_for_timeout(200)
    check(pg.locator("#kord .on").inner_text()=="Added to Crate", "choice is remembered")
    # revive then retire again: keptAt is cleared so Newest goes by the new retire time
    pg.evaluate("""(()=>{const S=__c.S();S.items['kB000000000'].keptAt=5;__c.save()})()""")
    pg.click("#kord [data-ord=date]"); pg.wait_for_timeout(150)
    pg.locator("#klist .row[data-id=kB000000000] [data-a=revive]").click(); pg.wait_for_timeout(200)
    s=pg.evaluate("__c.S()")
    check("keptAt" not in s["items"]["kB000000000"], "Back to rotation clears an old hard-keep time")
    check(not errs, "no page errors: %s"%errs)
    b.close()
srv.terminate()
print("FAILED: %d"%len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
