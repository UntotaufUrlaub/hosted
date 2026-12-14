"""Crate browser test, see crate/README.md section 7. Run: python3 crate/tests/test_artists.py (Artists view, weekly plays, artist drop; v2.22)"""
import json, subprocess, time, sys, re
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
import os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
TMP=os.environ.get("TMPDIR","/tmp")

srv = subprocess.Popen([sys.executable,"-m","http.server","8771","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8771/crate/?test"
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
def add(vid,t,st="active",**kw):
    items[vid]=dict(id=vid,t=t,c="Ch",cid="UC",d=200,added=1764000000000+len(items),plays=kw.pop("plays",0),soft=kw.pop("soft",0),status=st,src="link",**kw)
for i in range(10): add(f"alp{i:08d}",f"Alpha - Bad {i}","dropped",plays=2)
for i in range(2): add(f"alq{i:08d}",f"Alpha - Left {i}")
add("bet00000000","Beta - Hit","hard",plays=4,keptAt=5)
add("bet00000001","Beta - Soft","active",soft=1,plays=1)
add("bet00000002","Beta - Plain","active",plays=3)
add("bet00000003","Beta - Meh","ignore",plays=10)
add("bet00000004","Beta - Maybe","keep",soft=1,plays=10)
for i in range(3): add(f"gam{i:08d}",f"Gamma - Song {i}")
for i in range(2): add(f"del{i:08d}",f"Delta - Gone {i}","dropped")
add("eps00000000","Epsilon - New")
state={"settings":{"key":"","round":3,"max":10,"bonus":2,"rotate":0,"countAfter":30,"minDur":60,"chLimit":200,"gArt":0,"gDesc":0,"resumeMin":5,"autoSplit":True,"pick":"newest","block":"cover","announce":False,"annText":"x","keepAlive":True,"lockCtl":False,"keepMix":0,"quota":{"day":"","used":0}},
 "items":items,"queue":[],"pos":0,"roundNo":1,"log":[],"subs":[]}
fails=[]
def check(c,m):
    print(("PASS " if c else "FAIL ")+m)
    if not c: fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True)
    ctx=b.new_context(viewport={"width":360,"height":780},is_mobile=True,has_touch=True); ctx.route("**/*",router); pg=ctx.new_page()
    errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto("http://localhost:8771/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(500)
    S=lambda: pg.evaluate("__c.S()")
    # ISO weeks
    wks=pg.evaluate("[__c.wk(new Date(2026,0,1)),__c.wk(new Date(2024,11,30)),__c.wk(new Date(2027,0,1)),__c.wk(new Date(2026,11,6)),__c.wk(new Date(2026,11,7))]")
    check(wks==["2026-W01","2025-W01","2026-W53","2026-W49","2026-W50"], f"ISO week keys ({wks})")
    st={a["name"]:a for a in pg.evaluate("__c.artistStats().map(a=>({name:a.name,n:a.n,plays:a.plays,K:a.K,D:a.D,sug:a.sug,drop:a.drop.map(i=>i.id)}))")}
    check(set(st)=={"Alpha","Beta","Gamma","Delta","Epsilon"}, f"five artists ({list(st)})")
    check(st["Alpha"]["sug"] and st["Alpha"]["D"]==10 and st["Alpha"]["K"]==0, "Alpha (10 drops, no keep) is suggested for an artist drop")
    check(not st["Beta"]["sug"] and st["Beta"]["K"]==2, f"Beta isn't suggested; hard keep 1 + two soft-kept songs ½ each ({st['Beta']['K']})")
    check(sorted(st["Beta"]["drop"])==["bet00000002","bet00000003"], "Beta's artist drop covers the plain backlog song and the undecided one only")
    check(st["Beta"]["plays"]==28 and st["Beta"]["n"]==5, "Beta: 5 songs, 28 plays")
    # Library -> Artists
    pg.tap("nav [data-v=lib]"); pg.wait_for_timeout(200); pg.tap("[data-lf=artists]"); pg.wait_for_timeout(200)
    rows=pg.locator("#llist .arow"); check(rows.count()==5, f"Artists list shows 5 artists ({rows.count()})")
    check(pg.locator("#llist .arow").first.inner_text().startswith("Beta"), "most played first (Beta)")
    names=[t.split("\n")[0] for t in rows.all_inner_texts()]
    check(names.index("Delta")>names.index("Epsilon") and names.index("Delta")>names.index("Gamma"), f"0-play artists with only drops come last among the 0-play artists ({names})")
    pg.tap("[data-a=ahide]"); pg.wait_for_timeout(150)
    names=[t.split("\n")[0] for t in pg.locator("#llist .arow").all_inner_texts()]
    check("Delta" not in names and len(names)==4 and pg.evaluate("localStorage.getItem('crate.ahide')")=="1", f"Hide dropped hides the all-dropped artist and is remembered ({names})")
    pg.reload(); pg.wait_for_timeout(400); pg.tap("nav [data-v=lib]"); pg.wait_for_timeout(200); pg.tap("[data-lf=artists]"); pg.wait_for_timeout(200)
    check(pg.locator("#llist .arow").count()==4, "still hidden after reload")
    pg.tap("[data-a=ahide]"); pg.wait_for_timeout(150); check(pg.locator("#llist .arow").count()==5, "tap again shows it")
    check(pg.locator(".arow:has-text('Alpha') .atag").count()==1 and pg.locator(".atag").count()==1, "only Alpha has the Drop? tag")
    pg.screenshot(path=os.path.join(TMP,"crate_artists_list.png"))
    pg.tap("[data-asort=sug]"); pg.wait_for_timeout(150); check(pg.locator("#llist .arow").count()==1, "Drop suggested filter shows only Alpha")
    pg.tap("[data-asort=az]"); pg.wait_for_timeout(150)
    pg.fill("#lq","gam"); pg.wait_for_timeout(150); check(pg.locator("#llist .arow").count()==1, "search filters artists by name"); pg.fill("#lq",""); pg.wait_for_timeout(150)
    w=pg.evaluate("document.documentElement.scrollWidth"); check(w<=360, f"list: no horizontal overflow at 360 px ({w})")
    # detail
    pg.tap(".arow:has-text('Beta')"); pg.wait_for_timeout(200)
    check(pg.locator("#llist .row").count()==5, "Beta's detail lists its 5 songs")
    sp=pg.locator("#llist .row .ra-art").first.inner_text(); check(sp=="Beta · Ch", f"song rows show the automatic artist next to the channel ({sp})")
    btn=pg.locator("[data-a=artdrop]"); check("(2)" in btn.inner_text(), "Drop artist button names 2 songs")
    h=btn.bounding_box()["height"]; check(h>=44, f"Drop artist button is a 44 px target ({h})")
    w=pg.evaluate("document.documentElement.scrollWidth"); check(w<=360, f"detail: no horizontal overflow at 360 px ({w})")
    pg.screenshot(path=os.path.join(TMP,"crate_artists_detail.png"))
    check(pg.locator(".ahead").bounding_box()["y"]<200, "an opened artist starts near the top of the screen")
    btn.tap(); pg.wait_for_timeout(150)
    check(S()["items"]["bet00000002"]["status"]=="active", "first tap only arms the drop")
    pg.locator("[data-a=artdrop]").tap(); pg.wait_for_timeout(200); s=S()
    check(s["items"]["bet00000002"]["status"]=="dropped" and s["items"]["bet00000003"]["status"]=="dropped", "second tap drops them")
    check(s["items"]["bet00000000"]["status"]=="hard" and s["items"]["bet00000001"]["status"]=="active" and s["items"]["bet00000004"]["status"]=="keep", "hard keep, soft-kept song and keep suggestion stay")
    check(len(s["log"])==2 and all(e.get("art") for e in s["log"]), "both drops are logged as artist drops")
    check(pg.locator("[data-a=artdrop]").is_disabled(), "nothing left to drop: button disabled")
    pg.tap("#tundo"); pg.wait_for_timeout(200); s=S()
    check(s["items"]["bet00000002"]["status"]=="active" and s["items"]["bet00000003"]["status"]=="ignore" and not s["log"], "Undo restores both")
    pg.tap("[data-a=artback]"); pg.wait_for_timeout(150); check(pg.locator("#llist .arow").count()==5, "back to all artists")
    # artist drop with songs in the playing round
    pg.tap("nav [data-v=play]"); pg.evaluate("window.__speed=0"); pg.tap("#start"); pg.wait_for_timeout(500)
    q=S()["queue"]; cur=q[S()["pos"]]; key=pg.evaluate(f"__c.artistKey(__c.S().items['{cur}'])")
    # in-round songs get their own segment in the artist bars (v2.35)
    rs=pg.evaluate("(()=>{const q=new Set(__c.S().queue);return __c.artistStats().map(a=>({k:a.k,r:a.round,b:a.active,exp:a.items.filter(i=>i.status==='active'&&q.has(i.id)).length,bk:a.items.filter(i=>i.status==='active'&&!q.has(i.id)).length}))})()")
    check(sum(x["r"] for x in rs)==len([x for x in q if S()["items"][x]["status"]=="active"]) and all(x["r"]==x["exp"] and x["b"]==x["bk"] for x in rs), f"active songs in the round count as 'in round', not 'in backlog' ({rs})")
    pg.tap("nav [data-v=lib]"); pg.wait_for_timeout(200); pg.tap("[data-lf=artists]"); pg.wait_for_timeout(200)
    check(pg.locator("#llist .abar .ab-round").count()>=1 and "in round" in pg.locator("#llist").inner_text(), "the artist list shows an in-round segment and count")
    pg.locator("#lord").evaluate("e=>e.scrollIntoView()"); pg.wait_for_timeout(100); pg.screenshot(path=os.path.join(TMP,"crate_artists_round.png"))
    pg.tap("nav [data-v=play]"); pg.wait_for_timeout(200)
    pg.evaluate(f"__c.dropArtist('{key}');__c.dropArtist('{key}')"); pg.wait_for_timeout(300); s=S()
    check(all(s["items"][x]["status"]=="active" for x in s["queue"]), "after dropping the playing song's artist the round only holds active songs")
    check(pg.evaluate("__yt.calls.at(-1).videoId")==s["queue"][s["pos"]], "and the next song plays")
    pg.tap("#tundo"); pg.wait_for_timeout(300)
    # weekly plays
    now=pg.evaluate("__c.wk(Date.now())")
    cur=S()["queue"][S()["pos"]]; pg.evaluate("window.__speed=40"); pg.wait_for_timeout(1600); pg.evaluate("window.__speed=0"); it=S()["items"][cur]
    check(it["plays"]>=1 and it.get("w",{}).get(now)==it["plays"]-items[cur]["plays"], f"a counted play is recorded for this week ({it.get('w')})")
    pg.evaluate("__c.S().settings.keepMix=5"); pg.tap("#next"); pg.wait_for_timeout(200)
    pv=pg.evaluate("__c.preview()"); check(pv is not None, "a keep is mixed in")
    if pv:
        kid=pv["id"]; before=S()["items"][kid]
        pg.evaluate("window.__speed=40"); pg.wait_for_timeout(1600); pg.evaluate("window.__speed=0"); after=S()["items"][kid]
        check(after["plays"]==before["plays"] and after.get("mx")==1 and after.get("w",{}).get(now)==1, f"mixed-in keep: plays unchanged, mx 1, week counted ({after.get('mx')}, {after.get('w')})")
        pg.evaluate("__yt.end()"); pg.wait_for_timeout(200)
        check(S()["items"][kid].get("mx")==1, "ending it doesn't count it twice")
    check(not errs, "no page errors "+str(errs))
    b.close()
srv.terminate()
print("\n"+("ALL PASSED" if not fails else f"{len(fails)} FAILED: {fails}"))
sys.exit(1 if fails else 0)
