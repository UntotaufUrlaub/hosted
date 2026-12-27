"""Crate browser test, see crate/README.md section 7. Run: python3 crate/tests/test_endtime.py (song end time, v2.18)"""
import json, subprocess, time, sys, re
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
import os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
TMP=os.environ.get("TMPDIR","/tmp")

srv = subprocess.Popen([sys.executable,"-m","http.server","8768","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8768/crate/?test"
FAKE_YT = """
window.YT={Player:function(id,opts){const self=this;let st=-1,t=0,start=0,end=null,dur=200,timer=null;self.calls=[];window.__yt=self;
 const emit=s=>{st=s;opts.events.onStateChange&&opts.events.onStateChange({data:s})};
 self.loadVideoById=o=>{if(typeof o==='string')o={videoId:o};self.calls.push(o);start=o.startSeconds||0;end=o.endSeconds||null;t=start;dur=window.__dur||200;clearInterval(timer);emit(1);
  timer=setInterval(()=>{if(st!==1)return;t+=window.__speed||0;if((end&&t>=end)||t>=dur){clearInterval(timer);emit(0)}},100)};
 self.end=()=>{clearInterval(timer);emit(0)};self.getCurrentTime=()=>t;self.getDuration=()=>dur;self.getPlayerState=()=>st;self.playVideo=()=>emit(1);self.pauseVideo=()=>emit(2);self.stopVideo=()=>{st=5};self.seekTo=x=>{t=x};
 setTimeout(()=>opts.events.onReady&&opts.events.onReady(),10)}};
setTimeout(()=>window.onYouTubeIframeAPIReady&&window.onYouTubeIframeAPIReady(),0);"""
MIX_DESC="Best of chill\n0:00 Kiasmos - Blurred\n6:10 Bonobo - Kerala\n11:45 Nils Frahm - Says\n17:30 Air - Alone in Kyoto"
def api(route):
    u=urlparse(route.request.url); q=parse_qs(u.query)
    if u.path.endswith("/videos"):
        items=[]
        for vid in q["id"][0].split(","):
            mix=vid.startswith("MIX") or vid=="vid00000099"
            items.append({"id":vid,"snippet":{"title":("Chill Mix "+vid) if mix else "Artist Z - Song "+vid,"channelTitle":"Chan","channelId":"UCchan0000000000000000ab","categoryId":"10","publishedAt":"2026-01-01T00:00:00Z","liveBroadcastContent":"none","description":MIX_DESC if mix else "","tags":[]},
              "contentDetails":{"duration":"PT25M" if mix else "PT3M30S"},"status":{"embeddable":True},"statistics":{"viewCount":"10"}})
        return route.fulfill(status=200,content_type="application/json",body=json.dumps({"items":items}))
    return route.fulfill(status=404,content_type="application/json",body='{"error":{"message":"not mocked"}}')
def router(route):
    url=route.request.url
    if url.startswith("http://localhost"): return route.continue_()
    if "youtube.com/iframe_api" in url: return route.fulfill(status=200,content_type="text/javascript",body=FAKE_YT)
    if "googleapis.com/youtube" in url: return api(route)
    return route.abort()
items={}
for i in range(8):
    vid=f"vid{i:08d}"; items[vid]=dict(id=vid,t=f"Artist {i} - Song {i}",c=f"Chan{i}",cid="UC",d=200,added=1764000000000+i,plays=0,soft=0,status="active",src="link")
items["vidPART0001@100"]=dict(id="vidPART0001@100",s=100,e=300,chap="Two",part=2,parts=3,t="Mix · Two",c="MixChan",cid="UC",d=200,added=1,plays=0,soft=0,status="active",src="split")
# fixed round of whole songs: a random one could start with (or continue to) the split part, whose times are relative to the part
state={"settings":{"key":"","round":5,"max":10,"bonus":2,"rotate":1,"countAfter":30,"minDur":60,"chLimit":200,"gArt":0,"gDesc":0,"resumeMin":5,"autoSplit":True,"pick":"newest","block":"cover","announce":False,"annText":"x","keepAlive":True,"lockCtl":False,"quota":{"day":"","used":0}},
 "items":items,"queue":[f"vid{i:08d}" for i in range(5)],"pos":0,"roundNo":1,"log":[],"subs":[]}
fails=[]
def check(c,m):
    print(("PASS " if c else "FAIL ")+m)
    if not c: fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True)
    ctx=b.new_context(viewport={"width":360,"height":780},is_mobile=True,has_touch=True); ctx.route("**/*",router); pg=ctx.new_page()
    errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto("http://localhost:8768/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(500)
    S=lambda: pg.evaluate("__c.S()"); cur=lambda: (lambda s: s["queue"][s["pos"]])(S())
    calls=lambda: pg.evaluate("__yt.calls")
    pg.evaluate("window.__speed=0"); pg.tap("#start"); pg.wait_for_timeout(600)
    song=cur()
    check(not pg.locator("#endb").is_visible(), "'End song here' is hidden in the first half of a song")
    pg.evaluate("__yt.seekTo(80)"); pg.wait_for_timeout(1300)
    check(not pg.locator("#endb").is_visible(), "still hidden before the halfway point")
    pg.evaluate("__yt.seekTo(130.6)"); pg.wait_for_timeout(1300)
    check(pg.locator("#endb").is_visible(), "'End song here' shows in the second half")
    w=pg.evaluate("document.documentElement.scrollWidth"); check(w<=360, f"no horizontal overflow at 360 px ({w})")
    pg.screenshot(path=os.path.join(TMP,"crate_endtime.png"))
    pg.tap("#endb"); pg.wait_for_timeout(400); s=S()
    check(s["items"][song].get("end")==130, "tapping it stores the end time (whole seconds)")
    check(cur()!=song and calls()[-1]["videoId"]==cur(), "the song ends right away and the next one plays")
    check(s["items"][song]["plays"]==1, "the play is counted like a normal end")
    pg.tap("#tundo") if pg.locator("#tundo").is_visible() else pg.tap("#undo"); pg.wait_for_timeout(400); s=S()
    check("end" not in s["items"][song] and cur()==song, "Undo removes the end time and goes back to the song")
    pg.evaluate(f"(()=>{{const S=__c.S();S.items['{song}'].end=130;__c.save()}})()")
    pg.evaluate("__c.S().pos=(__c.S().pos+1)%5"); pg.tap("#prev"); pg.wait_for_timeout(400)
    check(cur()==song, "back on the song")
    check(pg.locator("[data-a=endclr]").inner_text().startswith("Ends at 2:10") and pg.locator("#endb").count()==0, "card shows 'Ends at 2:10' instead of the button")
    pg.evaluate("__yt.seekTo(125);window.__speed=1"); pg.wait_for_timeout(5600); pg.evaluate("window.__speed=0")
    check(cur()!=song, "playback stops at the end time and moves on")
    check(pg.evaluate(f"__c.S().items['{song}'].plays")==2, "reaching the end time counts the play")
    pg.evaluate("__c.S().pos=(__c.S().pos+4)%5"); pg.tap("#next"); pg.wait_for_timeout(300)
    while cur()!=song: pg.tap("#prev"); pg.wait_for_timeout(300)
    pg.tap("[data-a=endclr]"); pg.wait_for_timeout(300)
    check("end" not in S()["items"][song] and cur()==song, "tapping 'Ends at' removes the end time; the song keeps playing")
    pg.evaluate("__yt.seekTo(140)"); pg.wait_for_timeout(1300)
    check(cur()==song and pg.locator("#endb").is_visible(), "without an end time it plays past the old end")
    # split parts: an end time inside the part wins, one past the part's end doesn't
    check(pg.evaluate("[__c.endOf({s:100,e:300,end:250}),__c.endOf({s:100,e:300,end:350}),__c.endOf({s:100,e:null,end:250}),__c.endOf({s:100,end:50}),__c.endOf({d:200})]")==[250,300,250,0,0], "endOf: earliest of end time and part end")
    pg.evaluate("window.__dur=1500;__c.playNow('vidPART0001@100')"); pg.wait_for_timeout(400)
    check(cur()=="vidPART0001@100" and calls()[-1].get("endSeconds")==300, "split part still loads with its own end")
    pg.evaluate("__yt.seekTo(205)"); pg.wait_for_timeout(1300)
    check(pg.locator("#endb").is_visible(), "button shows in the second half of the part")
    pg.tap("#endb"); pg.wait_for_timeout(400)
    check(S()["items"]["vidPART0001@100"].get("end")==205 and cur()!="vidPART0001@100", "end time on a part is stored in video time and ends the part")
    pg.evaluate("(()=>{const S=__c.S();const i=S.queue.indexOf('vidPART0001@100');S.pos=i;__c.save()})()"); pg.tap("#prev"); pg.tap("#next"); pg.wait_for_timeout(400)
    if cur()=="vidPART0001@100":
        check(pg.locator("[data-a=endclr]").inner_text().startswith("Ends at 1:45"), "part shows its end relative to the part start")
    check(not errs, "no page errors: "+"; ".join(errs[:3]))
    b.close()
srv.terminate(); print("\nRESULT:","ALL PASSED" if not fails else f"{len(fails)} FAILED"); sys.exit(1 if fails else 0)
