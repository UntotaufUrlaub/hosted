"""Crate browser test, see crate/README.md section 7. Run: python3 crate/tests/test_keepmix.py (mix in keeps, v2.19)"""
import json, subprocess, time, sys, re
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
import os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
TMP=os.environ.get("TMPDIR","/tmp")

srv = subprocess.Popen([sys.executable,"-m","http.server","8769","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8769/crate/?test"
FAKE_YT = """
window.YT={Player:function(id,opts){const self=this;let st=-1,t=0,start=0,end=null,dur=200,timer=null;self.calls=[];window.__yt=self;
 const emit=s=>{st=s;opts.events.onStateChange&&opts.events.onStateChange({data:s})};
 self.loadVideoById=o=>{if(typeof o==='string')o={videoId:o};self.calls.push(o);start=o.startSeconds||0;end=o.endSeconds||null;t=start;dur=window.__dur||200;clearInterval(timer);emit(1);
  timer=setInterval(()=>{if(st!==1)return;t+=window.__speed||0;if((end&&t>=end)||t>=dur){clearInterval(timer);emit(0)}},100)};
 self.end=()=>{clearInterval(timer);emit(0)};self.getCurrentTime=()=>t;self.getDuration=()=>dur;self.getPlayerState=()=>st;self.playVideo=()=>emit(1);self.pauseVideo=()=>emit(2);self.stopVideo=()=>{st=5};self.seekTo=x=>{t=x};
 setTimeout(()=>opts.events.onReady&&opts.events.onReady(),10)}};
setTimeout(()=>window.onYouTubeIframeAPIReady&&window.onYouTubeIframeAPIReady(),0);"""

def router(route):
    url=route.request.url
    if url.startswith("http://localhost"): return route.continue_()
    if "youtube.com/iframe_api" in url: return route.fulfill(status=200,content_type="text/javascript",body=FAKE_YT)
    return route.abort()
items={}
for i in range(6):
    vid=f"act{i:08d}"; items[vid]=dict(id=vid,t=f"Artist {i} - Song {i}",c=f"Chan{i}",cid="UC",d=200,added=1764000000000+i,plays=0,soft=0,status="active",src="link")
for i in range(6):
    vid=f"kep{i:08d}"; st="hard" if i<4 else "keep"
    items[vid]=dict(id=vid,t=f"Keeper {i} - Hit {i}",c=f"K{i}",cid="UC",d=200,added=1,plays=10 if st=="keep" else 3,soft=1 if st=="keep" else 0,status=st,src="link",keptAt=5)
state={"settings":{"key":"","round":3,"max":10,"bonus":2,"rotate":0,"countAfter":30,"minDur":60,"chLimit":200,"gArt":0,"gDesc":0,"resumeMin":5,"autoSplit":True,"pick":"newest","block":"cover","announce":False,"annText":"x","keepAlive":True,"lockCtl":False,"quota":{"day":"","used":0}},
 "items":items,"queue":[],"pos":0,"roundNo":1,"log":[],"subs":[]}
fails=[]
def check(c,m):
    print(("PASS " if c else "FAIL ")+m)
    if not c: fails.append(m)
KEEPS=[k for k in items if k.startswith("kep")]
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True)
    ctx=b.new_context(viewport={"width":360,"height":780},is_mobile=True,has_touch=True); ctx.route("**/*",router); pg=ctx.new_page()
    errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto("http://localhost:8769/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(500)
    S=lambda: pg.evaluate("__c.S()"); pv=lambda: pg.evaluate("__c.preview()")
    calls=lambda: pg.evaluate("__yt.calls")
    def setmix(v): pg.evaluate(f"__c.S().settings.keepMix={v}")
    def nxt(): pg.tap("#next"); pg.wait_for_timeout(120)
    pg.evaluate("window.__speed=0"); pg.tap("#start"); pg.wait_for_timeout(600)
    check(S()["settings"]["keepMix"]==0, "mixing in keeps is off by default")
    for _ in range(4): nxt()
    check(pv() is None, "off: only round songs play")
    # every second song
    setmix(5); seq=[]
    for _ in range(8):
        nxt(); x=pv(); seq.append("k" if x else "r")
    check(seq==["k","r"]*4, f"'every second song' alternates keep and round song ({''.join(seq)})")
    # play a keep to its end: not counted
    while not pv(): nxt()
    kid=pv()["id"]; before=S()["items"][kid]; r_before=S()["queue"][S()["pos"]]
    check(kid in KEEPS and calls()[-1]["videoId"]==kid, "a keep from Hard keeps / Keep suggestions plays")
    pg.evaluate("__yt.seekTo(150)"); pg.wait_for_timeout(1300); pg.evaluate("__yt.end()"); pg.wait_for_timeout(300)
    after=S()["items"][kid]
    check(after["plays"]==before["plays"] and after["status"]==before["status"], "a mixed-in keep isn't counted and keeps its status")
    check(pv() is None and S()["queue"][S()["pos"]]==r_before and calls()[-1]["videoId"]==r_before, "after the keep the next round song plays")
    # 10 after each song
    setmix(9); nxt(); n=0
    while pv(): n+=1; nxt()
    check(n==10, f"'10 after each song' plays 10 keeps, then a round song ({n})")
    # 1 per 4 songs
    setmix(2); pg.evaluate("1"); k=0
    for _ in range(12):
        nxt()
        if pv(): k+=1; nxt()
    check(k==3, f"'1 per 4 songs': 3 keeps in 12 round songs ({k})")
    # 1 per round at a random spot
    setmix(0)
    for _ in range(10):
        if S()["pos"]==0 and not pv(): break
        nxt()
    setmix(1); k=0; rounds=set()
    for _ in range(9):
        nxt()
        if pv(): k+=1; rounds.add(S()["roundNo"]); nxt()
    check(k==3, f"'1 per round': one keep per pass of 3 ({k})")
    # buttons and frame
    setmix(9); seen=set()
    for _ in range(60):
        nxt()
        x=pv()
        if not x: continue
        st=S()["items"][x["id"]]["status"]; dis={a:pg.locator(f".acts [data-a={a}]").is_disabled() for a in ["drop","sdrop","soft","hard"]}
        gold="kept" in pg.get_attribute("#card","class")
        if st=="hard" and "hard" not in seen:
            pg.screenshot(path=os.path.join(TMP,"crate_keepmix_card.png"))
            seen.add("hard"); check(dis=={"drop":False,"sdrop":True,"soft":True,"hard":True}, "hard keep: only Drop is active"); check(gold,"golden frame on a mixed-in keep")
            pg.locator(".acts [data-a=soft]").click(force=True); pg.wait_for_timeout(150)
            check(S()["items"][x["id"]]["soft"]==0 and pv()["id"]==x["id"], "soft keep does nothing on a hard keep")
            # swipe up does nothing
            box=pg.locator("#card").bounding_box(); cx=box["x"]+box["width"]/2; cy=box["y"]+box["height"]/2
            pg.mouse.move(cx,cy+60); pg.mouse.down(); pg.mouse.move(cx,cy-80,steps=5); pg.mouse.up(); pg.wait_for_timeout(400)
            check(S()["items"][x["id"]]["soft"]==0 and pv() and pv()["id"]==x["id"], "swiping up on a hard keep does nothing")
        if st=="keep" and "keep" not in seen:
            seen.add("keep"); check(dis=={"drop":False,"sdrop":True,"soft":True,"hard":False}, "keep suggestion: Drop and Hard keep are active")
            pg.tap(".acts [data-a=hard]"); pg.wait_for_timeout(200)
            check(S()["items"][x["id"]]["status"]=="hard" and pv()["id"]==x["id"], "hard keep on a keep suggestion promotes it and it keeps playing")
            check(pg.locator(".acts [data-a=hard]").is_disabled(), "after that only Drop stays active")
            pg.tap("#undo"); pg.wait_for_timeout(200)
        if len(seen)==2: break
    check(len(seen)==2, "saw both kinds of keep")
    while pv(): nxt()
    nxt(); x=pv()
    check(x is not None, "a keep run starts")
    pg.tap(".acts [data-a=drop]"); pg.wait_for_timeout(200)
    check(S()["items"][x["id"]]["status"]=="dropped" and S()["log"][0]["id"]==x["id"], "dropping a mixed-in keep drops and logs it")
    check(pv() is None or pv()["id"]!=x["id"], "and moves on")
    pg.tap("#undo"); pg.wait_for_timeout(200)
    # previous goes back to the round song before the run
    # (a run right after a new round started has no round song before it, so start one mid-round)
    for _ in range(20):
        while pv(): nxt()
        r0=S()["queue"][S()["pos"]]; nxt()
        if S()["pos"]>0: break
    check(pv() is not None, "in a keep run")
    pg.tap("#prev"); pg.wait_for_timeout(200)
    check(pv() is None and S()["queue"][S()["pos"]]==r0 and calls()[-1]["videoId"]==r0, "Previous leaves the run and goes back to the round song before it")
    check("kept" not in (pg.get_attribute("#card","class") or ""), "no golden frame on round songs")
    # weighting (v2.26): hard keep 1, keep suggestion 0.1 per song -> 4 hard + 2 suggestions: suggestions ~ 0.2/4.2 = 4.8 %
    pg.evaluate("for(const i of Object.values(__c.S().items))delete i.h")  # Next above cooled some keeps (hotness, v2.29); test the status weights alone
    r=pg.evaluate("""()=>{const out={keep:0,hard:0,rep:0};let last=null;for(let n=0;n<4200;n++){const it=__c.pickKeep();out[it.status]++;if(it.id===last)out.rep++;last=it.id}return out}""")
    share=r["keep"]/4200
    check(0.035<share<0.062, f"keep suggestions come up a tenth as often as hard keeps per song ({share:.3f}, ideal 0.048)")
    check(r["rep"]==0, f"no keep plays twice in a row ({r['rep']})")
    # settings slider
    pg.tap("#gear")
    pg.wait_for_timeout(300)
    lbl=pg.evaluate("document.querySelector('#v-keepMix').textContent")
    check(lbl=="10 after each song", f"settings slider shows the ratio ({lbl})")
    pg.locator("#v-keepMix").scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(TMP,"crate_keepmix_set.png"))
    w=pg.evaluate("document.documentElement.scrollWidth"); check(w<=360, f"no horizontal overflow at 360 px ({w})")
    check(not errs, "no page errors "+str(errs))
    b.close()
srv.terminate()
print("\n"+("ALL PASSED" if not fails else f"{len(fails)} FAILED: {fails}"))
sys.exit(1 if fails else 0)
