"""Crate browser test, see crate/README.md section 7. Run: python3 crate/tests/test_localplay.py (local files in Mix in keeps, v2.28)"""
import json, subprocess, time, sys, os, tempfile, wave
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
srv = subprocess.Popen([sys.executable,"-m","http.server","8773","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8773/crate/?test"
FAKE_YT = """
window.YT={Player:function(id,opts){const self=this;let st=-1,t=0,dur=200,timer=null;self.calls=[];self.stops=0;window.__yt=self;
 const emit=s=>{st=s;opts.events.onStateChange&&opts.events.onStateChange({data:s})};
 self.loadVideoById=o=>{if(typeof o==='string')o={videoId:o};self.calls.push(o);t=o.startSeconds||0;clearInterval(timer);emit(1)};
 self.end=()=>{clearInterval(timer);emit(0)};self.getCurrentTime=()=>t;self.getDuration=()=>dur;self.getPlayerState=()=>st;self.playVideo=()=>emit(1);self.pauseVideo=()=>emit(2);self.stopVideo=()=>{self.stops++;st=5};self.seekTo=x=>{t=x};
 setTimeout(()=>opts.events.onReady&&opts.events.onReady(),10)}};
setTimeout(()=>window.onYouTubeIframeAPIReady&&window.onYouTubeIframeAPIReady(),0);"""
items={}
for i in range(6):
    vid=f"vid{i:08d}"; items[vid]=dict(id=vid,t=f"Artist {i} - Song {i}",c=f"Chan{i}",cid="UC",d=200,added=1764000000000+i,plays=0,soft=0,status="active",src="link")
state={"settings":{"key":"","round":4,"max":10,"bonus":2,"rotate":1,"countAfter":30,"minDur":60,"chLimit":200,"gArt":0,"gDesc":0,"resumeMin":5,"autoSplit":True,"softBack":False,"keepMix":5,"pick":"newest","block":"cover","announce":False,"annText":"x","keepAlive":True,"lockCtl":False,"quota":{"day":"","used":0}},
 "items":items,"queue":[],"pos":0,"roundNo":1,"log":[],"subs":[]}
TD=tempfile.mkdtemp(); MD=os.path.join(TD,"Bought EP"); os.makedirs(MD)
def wav(path,sec):
    w=wave.open(path,"wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b"\x00\x00"*int(8000*sec)); w.close()
wav(os.path.join(MD,"01 Some Artist - First Track.wav"),2.5); wav(os.path.join(MD,"02 Second Track.wav"),2.5)
fails=[]
def check(c,m):
    print(("PASS " if c else "FAIL ")+m)
    if not c: fails.append(m)
def router(route):
    url=route.request.url
    if url.startswith("http://localhost"): return route.continue_()
    if "youtube.com/iframe_api" in url: return route.fulfill(status=200,content_type="text/javascript",body=FAKE_YT)
    return route.abort()
def pick_dir(pg,path):
    pg.set_viewport_size({"width":800,"height":780}); pg.set_input_files("#locIn",path); pg.set_viewport_size({"width":360,"height":780}); pg.wait_for_timeout(400)
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True,args=["--autoplay-policy=no-user-gesture-required"])
    ctx=b.new_context(viewport={"width":360,"height":780},is_mobile=True,has_touch=True); ctx.route("**/*",router); ctx.add_init_script("delete window.showDirectoryPicker")
    pg=ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto("http://localhost:8773/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(400)
    pg.tap("nav [data-v=keeps]"); pg.tap("#kchips [data-kf=local]"); pg.wait_for_timeout(200)
    pick_dir(pg,MD); pg.tap("[data-a=locback]"); pg.wait_for_timeout(200)
    check("ready to play" in pg.inner_text("#klist"), "picked folder is ready to play this session")
    pool=pg.evaluate("__c.localPool()")
    check(len(pool)==2 and all(x["status"]=="hard" for x in pool), "two local files in the keep pool as hard keeps (weight 1)")
    check({(x["t"],x["c"]) for x in pool}=={("First Track","Some Artist"),("Second Track","Bought EP")}, "titles: track number and extension stripped, 'Artist - Title' split, else folder name: "+str([(x['t'],x['c']) for x in pool]))
    pg.tap("nav [data-v=play]"); pg.tap("#start"); pg.wait_for_timeout(500)
    first=pg.evaluate("__c.S().queue[__c.S().pos]"); stops=pg.evaluate("__yt.stops")
    pg.evaluate("__yt.end()"); pg.wait_for_timeout(700)
    pv=pg.evaluate("__c.preview()")
    check(pv and pv.get("local") and pg.evaluate("__c.locOn()"), "after a round song a local file is mixed in (Every second song)")
    check(pg.evaluate("!__c.lau().paused && __c.lau().currentTime>0"), "it plays in the audio element")
    check(pg.evaluate("__yt.stops")>stops, "the YouTube player is stopped meanwhile")
    check("Local file · mixed in" in pg.inner_text("#badges"), "badge says Local file · mixed in")
    check(pg.evaluate("[...document.querySelectorAll('.acts button')].every(b=>b.disabled)"), "decision buttons are greyed out on a local file")
    check(pg.evaluate("getComputedStyle(document.querySelector('#vbtn')).display")=="none" and "svg" in pg.evaluate("document.querySelector('#thumb').src"), "music note cover, no Video button")
    pg.tap("#pp"); pg.wait_for_timeout(300)
    check(pg.evaluate("__c.lau().paused"), "Pause pauses the local file")
    pg.tap("#pp"); pg.wait_for_timeout(300)
    check(pg.evaluate("!__c.lau().paused"), "Play resumes it")
    pg.wait_for_timeout(3000)
    s=pg.evaluate("__c.S()")
    check(not pg.evaluate("__c.locOn()") and pg.evaluate("__c.preview()") is None and s["queue"][s["pos"]]!=first, "when the file ends the next round song plays")
    check(pg.evaluate("__yt.calls.length")>=2, "YouTube loaded the next round song")
    check(all(it.get("plays",0)==0 for k,it in s["items"].items() if k!=first), "local plays change no song counts")
    # Next skips a local file
    pg.evaluate("__yt.end()"); pg.wait_for_timeout(700); check(pg.evaluate("__c.locOn()"), "second run: a local file again")
    pg.tap("#next"); pg.wait_for_timeout(500); check(not pg.evaluate("__c.locOn()") and pg.evaluate("__c.lau().paused"), "Next leaves the local file and stops it")
    # new session: files gone until picked again
    pg.reload(); pg.wait_for_timeout(500)
    check(pg.evaluate("__c.localPool().length")==0, "after a reload the local files are out of the pool")
    pg.tap("#gear"); pg.wait_for_timeout(300)
    check("Pick again to play" in pg.inner_text("#keepNote") and "Bought EP" in pg.inner_text("#keepNote"), "Mix in keeps note names the folder and the button")
    pg.tap("nav [data-v=keeps]"); pg.tap("#kchips [data-kf=local]"); pg.wait_for_timeout(300)
    btn=pg.locator("#klist button.lpick")
    check(btn.count()==1 and btn.inner_text()=="Pick again to play" and "not loaded this session" in pg.inner_text("#klist"), "folder row shows a Pick again to play button")
    bb=btn.bounding_box(); check(bb["height"]>=44 and bb["x"]+bb["width"]<=360, "button is 44 px high and fits at 360 px")
    w=pg.evaluate("document.documentElement.scrollWidth"); check(w<=360, "no horizontal overflow ("+str(w)+")")
    pg.screenshot(path=os.path.join(os.environ.get("TMPDIR","/tmp"),"local-pick-again-360px.png"))
    with pg.expect_file_chooser() as fc: btn.tap()
    pick_dir(pg,MD); pg.tap("[data-a=locback]"); pg.wait_for_timeout(200)
    check(pg.locator("#klist [data-did]").count()==1 and "ready to play" in pg.inner_text("#klist"), "picking again restores the same folder, ready to play")
    check(pg.evaluate("__c.localPool().length")==2, "files are back in the pool")
    check(not errs, "no page errors: "+str(errs)); b.close()
srv.terminate()
print("\n"+("ALL PASS" if not fails else str(len(fails))+" FAILED")); sys.exit(1 if fails else 0)
