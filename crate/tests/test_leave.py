"""Crate: a song that retires while playing leaves the round however you move on: Next, strip tap, Play now, Previous (v2.32). Run: python3 crate/tests/test_leave.py"""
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
    ctx=b.new_context(viewport={"width":360,"height":740}); ctx.route("**/*",router); pg=ctx.new_page(); pg.on("pageerror",lambda e:errs.append(str(e)))
    boot(pg); S=lambda: pg.evaluate("__c.S()")
    def retire_cur(pos):
        # the playing song reaches its last play with a soft keep: it becomes a keep suggestion while still playing
        return pg.evaluate("""p=>{const S=__c.S();S.pos=p;const id=S.queue[p],it=S.items[id];it.soft=1;it.plays=S.settings.max-1;__c.save();return id}""",pos)
    def mark(id):
        pg.evaluate("""id=>{const S=__c.S(),it=S.items[id];it.plays=S.settings.max;it.status='keep';it.retiredAt=Date.now();__c.save()}""",id)
    def slot_ok(i,old):
        s=S(); return s["queue"][i]!=old and s["items"][s["queue"][i]]["status"]=="active"
    # strip tap
    pg.evaluate("(()=>{const S=__c.S();S.pos=1;__c.save()})()"); pg.reload(); pg.wait_for_timeout(400); pg.click("#start"); pg.wait_for_timeout(300)
    old=S()["queue"][1]; mark(old)
    pg.locator("[data-a=jump][data-i='4']").first.click(); pg.wait_for_timeout(200); s=S()
    check(s["pos"]==4, "strip tap plays the tapped song")
    check(slot_ok(1,old), "strip tap: the retired song's slot gets a new song (no grey slot left)")
    # Previous
    old=s["queue"][4]; mark(old); pg.evaluate("__c.S().pos")
    pg.click("#prev") if pg.locator("#prev").count() else pg.evaluate("prev()")
    pg.wait_for_timeout(200); s=S()
    check(slot_ok(4,old), "Previous: the retired song's slot gets a new song")
    # Play now from the round
    p0=s["pos"]; old=s["queue"][p0]; mark(old); tgt=s["queue"][6]
    pg.evaluate("id=>__c.playNow(id)",tgt); pg.wait_for_timeout(200); s=S()
    check(s["queue"][s["pos"]]==tgt and slot_ok(p0,old), "Play now: the retired song's slot gets a new song")
    # an active song is left alone when jumping away
    p0=s["pos"]; keep=s["queue"][p0]
    pg.locator("[data-a=jump][data-i='0']").first.click(); pg.wait_for_timeout(200); s=S()
    check(s["queue"][p0]==keep, "a song that's still active stays in its slot")
    check(not errs, "no page errors: %s"%errs)
    b.close()
srv.terminate()
print("FAILED: %d"%len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
