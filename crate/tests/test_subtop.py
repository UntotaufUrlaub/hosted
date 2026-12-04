"""Crate browser test: playlist subscription limited to the first N songs (charts). Run: python3 crate/tests/test_subtop.py"""
import json, subprocess, time, sys, os
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
srv=subprocess.Popen([sys.executable,"-m","http.server","8771","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8771/crate/?test"
CHART=[f"chart{i:06d}" for i in range(100)]   # the playlist, position 1..100
def api(route):
    u=urlparse(route.request.url); q=parse_qs(u.query)
    if u.path.endswith("/playlistItems"):
        start=int((q.get("pageToken") or ["0"])[0]); page=CHART[start:start+50]
        body={"items":[{"snippet":{"publishedAt":"2020-01-01T00:00:00Z"},"contentDetails":{"videoId":v,"videoPublishedAt":"2020-01-01T00:00:00Z"}} for v in page]}
        if start+50<len(CHART): body["nextPageToken"]=str(start+50)
        return route.fulfill(status=200,content_type="application/json",body=json.dumps(body))
    if u.path.endswith("/videos"):
        items=[{"id":v,"snippet":{"title":"Singer "+v+" - Hit","channelTitle":"Ch","channelId":"UCch","categoryId":"10","publishedAt":"2026-01-01T00:00:00Z","liveBroadcastContent":"none","description":"","tags":[]},
                "contentDetails":{"duration":"PT3M"},"status":{"embeddable":True},"statistics":{"viewCount":"1"}} for v in q["id"][0].split(",")]
        return route.fulfill(status=200,content_type="application/json",body=json.dumps({"items":items}))
    return route.fulfill(status=404,content_type="application/json",body='{"error":{"message":"not mocked"}}')
def router(route):
    url=route.request.url
    if url.startswith("http://localhost"): return route.continue_()
    if "googleapis.com/youtube" in url: return api(route)
    return route.abort()
items={}
def it(vid,status): items[vid]=dict(id=vid,t="Old - "+vid,c="C",cid="UC",d=200,added=1,plays=3,soft=0,status=status,src="link")
it(CHART[0],"hard"); it(CHART[3],"drop"); it(CHART[7],"ignore")      # already in Crate in various buckets
now=int(time.time()*1000)
subs=[{"id":"sp","kind":"playlist","q":"PLchart","name":"Top 100","created":1,"since":now,"lastCheck":now,"added":0},
      {"id":"sc","kind":"channel","q":"UCx","cid":"UCxxxxxxxxxxxxxxxxxxxxxx","name":"Chan","created":1,"since":now,"lastCheck":now,"added":0}]
state={"settings":{"key":"AIzaFAKE","round":5,"max":10,"bonus":2,"rotate":1,"countAfter":30,"minDur":60,"chLimit":200,"gArt":0,"gDesc":0,"resumeMin":5,"autoSplit":True,"pick":"newest","block":"cover","announce":False,"annText":"x","keepAlive":True,"lockCtl":False,"quota":{"day":"","used":0}},
 "items":items,"queue":[],"pos":0,"roundNo":1,"log":[],"subs":subs}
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
    sub=lambda: [s for s in S()["subs"] if s["id"]=="sp"][0]
    pg.click("#nav [data-v=lib]"); pg.evaluate("document.querySelector('#subsBox').open=true"); pg.wait_for_timeout(200)
    check(pg.locator("[data-sid=sp] [data-top]").count()==1 and pg.locator("[data-sid=sc] [data-top]").count()==0, "the 'only the first N' field shows on playlist subscriptions only")
    check(pg.input_value("[data-sid=sp] [data-top]")=="" and "top" not in sub(), "off by default (empty = all)")
    # without a limit nothing old is added (all positions are older than the last check)
    r=pg.evaluate("__c.checkSub(__c.S().subs[0],false)")
    check(r["added"]==0, "without a limit, a check adds only songs newly put in the playlist")
    pg.fill("[data-sid=sp] [data-top]","20"); pg.locator("[data-sid=sp] [data-top]").dispatch_event("change"); pg.wait_for_timeout(200)
    check(sub().get("top")==20, "typing 20 saves the limit")
    r=pg.evaluate("__c.checkSub(__c.S().subs[0],false)"); its=S()["items"]
    new=[v for v in CHART if its.get(v,{}).get("src")=="sub"]
    check(r["added"]==17 and set(new)==set(CHART[:20])-{CHART[0],CHART[3],CHART[7]}, f"a check adds the top 20 minus what's already in Crate, keeps/drops/undecided included ({r['added']})")
    check(all(v not in its for v in CHART[20:]), "nothing below position 20 is added")
    check(its[CHART[3]]["status"]=="drop" and its[CHART[0]]["status"]=="hard", "existing songs keep their bucket")
    # next week: a song climbs from 60 to 5, another falls out
    CHART.insert(4,CHART.pop(60))
    r=pg.evaluate("__c.checkSub(__c.S().subs[0],false)")
    check(r["added"]==1 and S()["items"].get(CHART[4],{}).get("src")=="sub", "a song climbing into the top 20 is added on the next check")
    r=pg.evaluate("__c.checkSub(__c.S().subs[0],false)")
    check(r["added"]==0, "checking again adds nothing (dedupe)")
    pg.fill("[data-sid=sp] [data-top]",""); pg.locator("[data-sid=sp] [data-top]").dispatch_event("change"); pg.wait_for_timeout(200)
    check("top" not in sub(), "clearing the field removes the limit")
    pg.fill("[data-sid=sp] [data-top]","0"); pg.locator("[data-sid=sp] [data-top]").dispatch_event("change"); pg.wait_for_timeout(200)
    check("top" not in sub() and pg.input_value("[data-sid=sp] [data-top]")=="", "0 or nonsense means no limit")
    pg.fill("[data-sid=sp] [data-top]","20"); pg.locator("[data-sid=sp] [data-top]").dispatch_event("change"); pg.wait_for_timeout(200)
    pg.reload(); pg.wait_for_timeout(500); pg.click("#nav [data-v=lib]"); pg.evaluate("document.querySelector('#subsBox').open=true"); pg.wait_for_timeout(200)
    check(pg.input_value("[data-sid=sp] [data-top]")=="20", "the limit survives a reload")
    # 360 px layout
    pg.locator("[data-sid=sp]").scroll_into_view_if_needed(); pg.evaluate("scrollBy(0,200)"); pg.wait_for_timeout(200)
    box=pg.locator("[data-sid=sp]").bounding_box(); ib=pg.locator("[data-sid=sp] [data-top]").bounding_box()
    sw=pg.evaluate("document.documentElement.scrollWidth")
    check(sw<=360 and box["x"]+box["width"]<=360 and ib["height"]>=44, f"fits 360 px with a 44 px field (scrollWidth {sw}, field {ib['height']:.0f} px)")
    pg.screenshot(path=os.path.join(os.environ.get("TMPDIR","/tmp"),"subtop-360.png"),clip={"x":0,"y":max(0,box["y"]-120),"width":360,"height":300})
    check(not errs, "no page errors "+str(errs))
    b.close()
srv.terminate()
print("\n"+("ALL PASS" if not fails else f"{len(fails)} FAIL"))
sys.exit(1 if fails else 0)
