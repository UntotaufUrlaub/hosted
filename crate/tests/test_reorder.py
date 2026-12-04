"""Crate: reorder the current round by holding and dragging a song in the strip (v2.17). Run: python3 crate/tests/test_reorder.py"""
import json, subprocess, time, sys, os
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
srv=subprocess.Popen([sys.executable,"-m","http.server","8767","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8767/crate/?test"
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
    pg.goto("http://localhost:8767/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(400); pg.click("#start"); pg.wait_for_timeout(400)
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True)
    errs=[]
    # ---------- logic: moveSlot
    ctx=b.new_context(); ctx.route("**/*",router); pg=ctx.new_page(); pg.on("pageerror",lambda e:errs.append(str(e)))
    boot(pg); S=lambda: pg.evaluate("__c.S()"); calls=lambda: pg.evaluate("__yt.calls")
    pg.evaluate("(()=>{const S=__c.S();S.pos=2;__c.save()})()"); q0=S()["queue"]; n=len(q0); playing=q0[2]
    pg.evaluate("__c.moveSlot(5,0)"); s=S()
    check(s["queue"]==[q0[5]]+q0[:5]+q0[6:], "moving a song puts it in the new slot, the rest shift")
    check(s["queue"][s["pos"]]==playing and s["pos"]==3, "the playing song stays the current one (pos follows it)")
    nc=len(calls()); pg.evaluate("__c.moveSlot(3,7)"); s=S()
    check(s["queue"][7]==playing and s["pos"]==7, "moving the playing song moves the position with it")
    check(len(calls())==nc, "reordering doesn't restart playback")
    pg.click("#undo"); pg.wait_for_timeout(200); s=S()
    check(s["queue"][3]==playing and s["pos"]==3, "Undo restores the previous order")
    check(len(s["queue"])==n and sorted(s["queue"])==sorted(q0), "no song gained or lost")
    check(pg.evaluate("__c.moveSlot(2,2)")==False and pg.evaluate("__c.moveSlot(0,99)")==False, "no-op and out-of-range moves are ignored")
    # split parts: hand order wins until the next pass
    r=pg.evaluate("""(()=>{const S=__c.S(),mk=s=>{const id='ORD00000001@'+s;S.items[id]={id,s,e:s+100,chap:'p'+s,part:1,parts:3,t:'m · p'+s,c:'x',d:100,added:1,plays:0,soft:0,status:'active',src:'split'};return id};
      const a=mk(0),b=mk(100);S.queue.splice(4,0,a);S.queue.splice(6,0,b);S.pos=0;__c.save();
      __c.moveSlot(6,4);return [S.queue.slice(4,6),[a,b]]})()""")
    check(r[0]==[r[1][1],r[1][0]], "a split part can be moved before an earlier part of its mix")
    keep=pg.evaluate("(()=>{const S=__c.S();return S.mo===S.roundNo})()")
    check(keep, "the reordered pass is marked so replacements keep the hand-made order")
    pg.close(); ctx.close()
    # ---------- touch on a phone: hold then drag reorders, a quick swipe scrolls, a tap jumps
    ctx=b.new_context(viewport={"width":360,"height":740},has_touch=True,is_mobile=True,device_scale_factor=1); ctx.route("**/*",router)
    pg=ctx.new_page(); pg.on("pageerror",lambda e:errs.append(str(e))); boot(pg)
    pg.evaluate("scrollTo(0,1e5)"); pg.wait_for_timeout(200)  # the strip sits above the fixed bottom nav
    cdp=ctx.new_cdp_session(pg)
    def touch(kind,x,y): cdp.send("Input.dispatchTouchEvent",{"type":kind,"touchPoints":[] if kind=="touchEnd" else [{"x":x,"y":y}]})
    def box(i): return pg.evaluate(f"(()=>{{const r=document.querySelectorAll('#strip button')[{i}].getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]}})()")
    q0=S()["queue"]; pos0=S()["pos"]
    # quick swipe: scrolls, no reorder
    x,y=box(2); touch("touchStart",x,y)
    for k in range(1,9): touch("touchMove",x-k*20,y); pg.wait_for_timeout(16)
    touch("touchEnd",0,0); pg.wait_for_timeout(500)
    sl=pg.evaluate("document.getElementById('strip').scrollLeft")
    check(sl>50 and S()["queue"]==q0, f"a quick swipe scrolls the strip ({sl}px) and keeps the order")
    pg.evaluate("document.getElementById('strip').scrollLeft=0"); pg.wait_for_timeout(200)
    # hold, then drag the first song past the second one
    x,y=box(0); x2,_=box(1); touch("touchStart",x,y); pg.wait_for_timeout(500)
    check(pg.locator("#strip button.lift").count()==1, "holding a song lifts it")
    for k in range(1,11): touch("touchMove",x+(x2-x+30)*k/10,y); pg.wait_for_timeout(30)
    sl2=pg.evaluate("document.getElementById('strip').scrollLeft")
    touch("touchEnd",0,0); pg.wait_for_timeout(600); s=S()
    check(s["queue"][:2]==[q0[1],q0[0]] and s["queue"][2:]==q0[2:], "hold and drag moves the song one slot right "+str(s["queue"][:3]))
    check(s["queue"][s["pos"]]==q0[pos0], "the playing song is still current")
    check(pg.locator("#strip button.lift").count()==0 and pg.locator("#strip.sorting").count()==0, "drag styling is cleared")
    check(len(calls())==1, "the drop didn't jump to the dragged song")
    # tap still jumps
    x,y=box(2); pg.touchscreen.tap(x,y); pg.wait_for_timeout(400)
    check(S()["pos"]==2, "a tap on a song still plays it")
    pg.close(); ctx.close()
    # ---------- mouse: hold, then drag to the end
    ctx=b.new_context(viewport={"width":800,"height":900}); ctx.route("**/*",router); pg=ctx.new_page(); pg.on("pageerror",lambda e:errs.append(str(e))); boot(pg)
    pg.locator("#strip").scroll_into_view_if_needed(); q0=S()["queue"]
    x,y=box(1); pg.mouse.move(x,y); pg.mouse.down(); pg.wait_for_timeout(450)
    x3,_=box(3); pg.mouse.move(x3+30,y,steps=10); pg.wait_for_timeout(100); pg.mouse.up(); pg.wait_for_timeout(300); s=S()
    exp=q0[:1]+q0[2:4]+[q0[1]]+q0[4:]
    check(s["queue"]==exp, "mouse: hold and drag moves a song two slots right")
    check(s["pos"]==0, "mouse: the drop didn't jump to the dragged song")
    check(not errs, "no page errors: "+"; ".join(errs[:3]))
    b.close()
srv.terminate(); print("\nRESULT:","ALL PASSED" if not fails else f"{len(fails)} FAILED")
