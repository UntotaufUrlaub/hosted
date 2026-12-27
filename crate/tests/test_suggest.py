"""Crate: move a song from Undecided to Keep suggestions (v2.38). Run: python3 crate/tests/test_suggest.py"""
import json, subprocess, time, sys, os
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
srv=subprocess.Popen([sys.executable,"-m","http.server","8791","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8791/crate/?test"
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
for k,st in {"hk":"hard","ks":"keep","un":"ignore","dr":"dropped","bd":"bad"}.items():
    vid=k+"0"*9; items[vid]=dict(id=vid,t="Tagged - "+k,c="Tagged",cid="UC",d=200,added=1765000000000,plays=10,soft=0,status=st,src="link")
items["un"+"0"*9].update(sdrop=0,retiredAt=1765000000001); items["ks"+"0"*9].update(soft=1,retiredAt=1765000000002)
fails=[]
def check(c,m):
    print(("PASS " if c else "FAIL ")+m)
    if not c: fails.append(m)
def boot(pg):
    pg.goto("http://localhost:8791/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(400); pg.click("#start"); pg.wait_for_timeout(400)
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True)
    errs=[]
    ctx=b.new_context(viewport={"width":360,"height":740},device_scale_factor=2); ctx.route("**/*",router); pg=ctx.new_page(); pg.on("pageerror",lambda e:errs.append(str(e)))
    boot(pg)
    U,K="un"+"0"*9,"ks"+"0"*9
    item=lambda i: pg.evaluate("i=>JSON.parse(JSON.stringify(__c.S().items[i]))",i)
    btn=lambda l,i: pg.locator(f"#{l} .row[data-id={i}] [data-a=suggest]")
    pg.click("#nav [data-v=keeps]"); pg.click("[data-kf=ignore]"); pg.wait_for_timeout(200)
    check(btn("klist",U).count()==1, "Undecided row has the button")
    boxes=[x.bounding_box() for x in pg.locator(f"#klist .row[data-id={U}] .ra button").all()]
    check(len(boxes)==4 and all(x["width"]>=44 and x["height"]>=44 for x in boxes), "four buttons of at least 44 px")
    check(pg.evaluate("document.documentElement.scrollWidth<=360") and pg.locator(f"#klist .row[data-id={U}] .rt").bounding_box()["width"]>=120, "360 px: no overflow, title keeps its width")
    pg.screenshot(path="/tmp/suggest.png")
    before=item(U); btn("klist",U).click(); pg.wait_for_timeout(200); it=item(U)
    check(it["status"]=="keep" and all(it.get(k)==before.get(k) for k in ("plays","soft","sdrop")), "moved to Keep suggestions, counts unchanged")
    check(pg.locator("#klist .row").count()==0, "gone from Undecided")
    pg.click("[data-kf=keep]"); pg.wait_for_timeout(200)
    check(pg.locator("#klist .row").first.get_attribute("data-id")==U, "first in Keep suggestions (Newest)")
    check(pg.locator("#klist [data-a=suggest]").count()==0, "Keep suggestions rows don't have the button")
    pg.click("#tundo"); pg.wait_for_timeout(200)
    check(item(U)==before, "Undo puts it back in Undecided")
    pg.click("#nav [data-v=lib]"); pg.click("[data-lf=all]"); pg.wait_for_timeout(200)
    check(pg.locator("#llist [data-a=suggest]").count()==1 and btn("llist",U).count()==1, "Library, All: only the Undecided song has it")
    pg.click("[data-lf=artists]"); pg.wait_for_timeout(200)
    pg.locator("#llist [data-a=artopen]", has_text="Tagged").first.click(); pg.wait_for_timeout(200)
    btn("llist",U).click(); pg.wait_for_timeout(500)
    check(item(U)["status"]=="keep", "works from an artist's songs")
    check(json.loads(pg.evaluate("localStorage.getItem('crate.v1')"))["items"][U]["status"]=="keep", "saved")
    # the playing song just used up its plays: moved by hand, a soft drop in the same play must not drop it
    cid=pg.evaluate("()=>{const i=__c.S().items[__c.S().queue[__c.S().pos]];i.plays=9;return i.id}")
    pg.click("#nav [data-v=play]"); pg.evaluate("__yt.seekTo(40)"); pg.wait_for_timeout(1800)
    check(item(cid)["status"]=="ignore", "playing song retired to Undecided")
    pg.click("#nav [data-v=keeps]"); pg.click("[data-kf=ignore]"); pg.wait_for_timeout(200); btn("klist",cid).click()
    pg.click("#nav [data-v=play]"); pg.click(".acts [data-a=sdrop]"); pg.wait_for_timeout(300)
    check(item(cid)["status"]=="keep", "a soft drop during the same play leaves it in Keep suggestions")
    check(not errs, "no page errors %s"%errs)
    b.close()
srv.terminate()
print("\n%d failed"%len(fails) if fails else "\nall passed"); sys.exit(1 if fails else 0)
