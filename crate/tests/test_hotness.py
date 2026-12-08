"""Crate browser test, see crate/README.md section 7. Run: python3 crate/tests/test_hotness.py (hotness for keeps, v2.29)"""
import json, subprocess, time, sys, os, tempfile, wave
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
TMP=os.environ.get("TMPDIR","/tmp")
srv = subprocess.Popen([sys.executable,"-m","http.server","8775","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8775/crate/?test"
FAKE_YT = """
window.YT={Player:function(id,opts){const self=this;let st=-1,t=0,dur=200,timer=null;self.calls=[];window.__yt=self;
 const emit=s=>{st=s;opts.events.onStateChange&&opts.events.onStateChange({data:s})};
 self.loadVideoById=o=>{if(typeof o==='string')o={videoId:o};self.calls.push(o);t=o.startSeconds||0;clearInterval(timer);emit(1)};
 self.end=()=>{clearInterval(timer);emit(0)};self.getCurrentTime=()=>t;self.getDuration=()=>dur;self.getPlayerState=()=>st;self.playVideo=()=>emit(1);self.pauseVideo=()=>emit(2);self.stopVideo=()=>{st=5};self.seekTo=x=>{t=x};
 setTimeout(()=>opts.events.onReady&&opts.events.onReady(),10)}};
setTimeout(()=>window.onYouTubeIframeAPIReady&&window.onYouTubeIframeAPIReady(),0);"""
items={}
for i in range(4):
    vid=f"act{i:08d}"; items[vid]=dict(id=vid,t=f"Artist {i} - Song {i}",c=f"Chan{i}",cid="UC",d=200,added=1764000000000+i,plays=0,soft=0,status="active",src="link")
for i in range(40):
    vid=f"kep{i:08d}"; st="keep" if i==39 else "hard"
    items[vid]=dict(id=vid,t=f"Keeper {i} - Hit {i}",c=f"K{i}",cid="UC",d=200,added=1,plays=3,soft=1 if st=="keep" else 0,status=st,src="link",keptAt=5+i)
state={"settings":{"key":"","round":3,"max":10,"bonus":2,"rotate":0,"countAfter":30,"minDur":60,"chLimit":200,"gArt":0,"gDesc":0,"resumeMin":5,"autoSplit":True,"softBack":False,"keepMix":5,"pick":"newest","block":"cover","announce":False,"annText":"x","keepAlive":True,"lockCtl":False,"quota":{"day":"","used":0}},
 "items":items,"queue":[],"pos":0,"roundNo":1,"log":[],"subs":[]}
TD=tempfile.mkdtemp(); MD=os.path.join(TD,"Bought EP"); os.makedirs(MD)
def wav(path,sec):
    w=wave.open(path,"wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b"\x00\x00"*int(8000*sec)); w.close()
wav(os.path.join(MD,"01 Some Artist - First Track.wav"),20); wav(os.path.join(MD,"02 Second Track.wav"),20)
fails=[]
def check(c,m):
    print(("PASS " if c else "FAIL ")+m)
    if not c: fails.append(m)
def router(route):
    url=route.request.url
    if url.startswith("http://localhost"): return route.continue_()
    if "youtube.com/iframe_api" in url: return route.fulfill(status=200,content_type="text/javascript",body=FAKE_YT)
    return route.abort()
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True,args=["--autoplay-policy=no-user-gesture-required"])
    ctx=b.new_context(viewport={"width":360,"height":780},is_mobile=True,has_touch=True); ctx.route("**/*",router); ctx.add_init_script("delete window.showDirectoryPicker")
    pg=ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto("http://localhost:8775/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(400)
    S=lambda: pg.evaluate("__c.S()"); pv=lambda: pg.evaluate("__c.preview()")
    h=lambda k: S()["items"][k].get("h",0)
    # weights: 10^(h/5), hottest / coldest = 100
    w=pg.evaluate("[-5,0,5].map(h=>__c.heatW({id:'x',h}))")
    check(abs(w[0]-0.1)<1e-9 and w[1]==1 and abs(w[2]-10)<1e-9, f"hotness weight runs 0.1 … 1 … 10 ({w})")
    pg.evaluate("for(let n=0;n<9;n++)__c.heat(__c.S().items['kep00000000'],1)")
    check(h("kep00000000")==5, "hotness stops at +5")
    pg.evaluate("for(let n=0;n<9;n++)__c.heat(__c.S().items['kep00000001'],-1)")
    check(h("kep00000001")==-5, "hotness stops at -5")
    # sampling: hottest vs coldest hard keep ~ 100x, combined with keep-suggestion weight 0.1
    r=pg.evaluate("""()=>{const o={};let last=null,rep=0;for(let n=0;n<20000;n++){const it=__c.pickKeep();o[it.id]=(o[it.id]||0)+1;if(it.id===last)rep++;last=it.id}o.rep=rep;return o}""")
    hot,cold,mid,sug=r.get("kep00000000",0),r.get("kep00000001",0),r.get("kep00000002",0),r.get("kep00000039",0)
    check(60<hot/max(cold,1)<160, f"hottest keep comes up about 100x as often as the coldest ({hot} : {cold})")
    check(7<hot/max(mid,1)<14, f"hottest keep about 10x a neutral one ({hot} : {mid})")
    check(5<mid/max(sug,1)<20, f"a neutral keep suggestion still comes up a tenth as often as a neutral hard keep ({mid} : {sug})")
    check(r["rep"]==0, f"no keep plays twice in a row ({r['rep']})")
    pg.evaluate("for(const i of Object.values(__c.S().items))delete i.h")
    # skipping a mixed-in keep cools it; Next late in the song doesn't
    pg.evaluate("window.__speed=0"); pg.tap("#start"); pg.wait_for_timeout(500)
    def to_keep():
        for _ in range(6):
            if pv(): return pv()["id"]
            pg.tap("#next"); pg.wait_for_timeout(150)
    k=to_keep(); pg.wait_for_timeout(200)
    check(k and h(k)==0, "a mixed-in keep starts neutral")
    pg.tap("#next"); pg.wait_for_timeout(200)
    check(h(k)==-1, "Next early in a mixed-in keep cools it by 1")
    k=to_keep(); h0=h(k); pg.wait_for_timeout(200); pg.evaluate("__yt.seekTo(170)"); pg.tap("#next"); pg.wait_for_timeout(200)
    check(h(k)==h0+0.25, f"Next after 80 % of the keep was heard warms it by 0.25 ({h0} -> {h(k)})")
    k=to_keep(); h0=h(k); pg.wait_for_timeout(200); pg.evaluate("__yt.end()"); pg.wait_for_timeout(300)
    check(h(k)==h0+0.25, f"a keep played to its end warms by 0.25 ({h0} -> {h(k)})")
    k=to_keep(); h0=h(k); pg.wait_for_timeout(200); pg.tap("#prev"); pg.wait_for_timeout(200)
    check(h(k)==h0, "Previous (leaving the run) doesn't change it")
    pg.evaluate("__c.heat(__c.S().items['kep00000010'],-1);for(let n=0;n<4;n++)__c.heat(__c.S().items['kep00000010'],0.25)")
    check(h("kep00000010")==0, "four full plays undo one early skip")
    pg.evaluate("__c.S().settings.keepMix=0")
    # round songs are not affected
    r0=S()["queue"][S()["pos"]]; pg.tap("#next"); pg.wait_for_timeout(200)
    check("h" not in S()["items"][r0], "skipping a round song gives it no hotness")
    # play a keep on purpose from Keeps: tap the cover
    pg.tap("nav [data-v=keeps]"); pg.wait_for_timeout(300)
    cov=pg.locator("#klist [data-a=kplay]").first; bb=cov.bounding_box()
    check(cov.count()>0 and bb["height"]>=40 and bb["width"]>=72, f"keep rows have a cover to tap ({bb})")
    kid=pg.evaluate("document.querySelector('#klist [data-a=kplay]').closest('[data-id]').dataset.id")
    pg.evaluate(f"delete __c.S().items['{kid}'].h"); cov.tap(); pg.wait_for_timeout(300)
    check(h(kid)==1, f"tapping a keep's cover heats it by 1 ({h(kid)})")
    check(pv() and pv()["id"]==kid and pg.evaluate("__yt.calls.at(-1).videoId")==kid, "and plays it")
    check("picked" in pg.inner_text("#badges") and "hot +1" in pg.inner_text("#badges"), "badge says picked · hot +1: "+pg.inner_text("#badges"))
    rnd=S()["queue"][S()["pos"]]; pg.evaluate("__yt.end()"); pg.wait_for_timeout(300)
    check(h(kid)==1.25, "played to the end it gets the full-play warmth on top (1.25)")
    check(pv() is None and pg.evaluate("__yt.calls.at(-1).videoId")==rnd, "after it the round song plays again")
    pg.tap("nav [data-v=keeps]"); pg.wait_for_timeout(300)
    check("hot +1.3" in pg.inner_text(f"#klist [data-id={kid}]"), "the row shows hot +1.3 (one decimal)")
    pg.locator(f"#klist [data-id={kid}] [data-a=kplay]").tap(); pg.wait_for_timeout(300); pg.tap("#next"); pg.wait_for_timeout(200)
    check(h(kid)==1.25, "picking then skipping right away nets 0 (+1 −1)")
    pg.evaluate("__c.S().items['kep00000005'].h=-3"); pg.tap("nav [data-v=keeps]"); pg.wait_for_timeout(300)
    check("cool -3" in pg.inner_text("#klist [data-id=kep00000005]"), "a cold keep shows cool -3")
    wd=pg.evaluate("document.documentElement.scrollWidth"); check(wd<=360, f"no horizontal overflow in Keeps at 360 px ({wd})")
    pg.screenshot(path=os.path.join(TMP,"hotness-keeps-360px.png"))
    # local files
    pg.tap("#kchips [data-kf=local]"); pg.wait_for_timeout(200)
    pg.set_viewport_size({"width":800,"height":780}); pg.set_input_files("#locIn",MD); pg.set_viewport_size({"width":360,"height":780}); pg.wait_for_timeout(400)
    btns=pg.locator("#klist [data-a=locplay]")
    check(btns.count()==2, "each file of a ready folder has a play button")
    bb=btns.first.bounding_box(); check(bb["height"]>=44 and bb["x"]+bb["width"]<=360, f"play button is 44 px and fits at 360 px ({bb})")
    btns.first.tap(); pg.wait_for_timeout(600)
    lh=S().get("lh",{})
    check(lh.get("Bought EP/01 Some Artist - First Track.wav")==1, f"playing a local file on purpose heats it (S.lh {lh})")
    check(pg.evaluate("__c.locOn() && !__c.lau().paused"), "and plays it")
    pg.tap("#next"); pg.wait_for_timeout(300)
    check("Bought EP/01 Some Artist - First Track.wav" not in S().get("lh",{}), "skipping it cools it back to neutral (removed from S.lh)")
    pg.evaluate("__c.heat(__c.localPool().find(i=>i.t==='Second Track'),-5)")
    pool=pg.evaluate("__c.localPool().map(i=>[i.t,__c.heatW(i)])")
    check(dict(pool).get("Second Track")==0.1, f"local hotness feeds the pick weight ({pool})")
    pg.tap("nav [data-v=keeps]"); pg.wait_for_timeout(300)
    check("cool -5" in pg.inner_text("#klist"), "the file list shows its hotness")
    pg.screenshot(path=os.path.join(TMP,"hotness-local-360px.png"))
    # distribution chart in Settings
    pg.evaluate("__c.S().items['kep00000020'].h=4.6"); pg.tap("#gear"); pg.wait_for_timeout(400)
    d=pg.evaluate("__c.hotDist()"); n_keeps=len([k for k in S()["items"] if k.startswith("kep")])
    check(len(d["hs"])==n_keeps+2 and sum(d["bins"])==n_keeps+2, f"distribution covers all keeps and the 2 local files ({len(d['hs'])})")
    check(d["bins"][0]==1 and d["bins"][10]==1 and d["bins"][2]==1, f"bins round to the nearest step ({d['bins']})")
    txt=pg.inner_text("#hotDist"); check("Hotness of" in txt and "cool" in txt and "hot" in txt and "average" in txt, "chart with summary line: "+txt.replace(chr(10),' | ')[-160:])
    pg.locator("#hotDist").scroll_into_view_if_needed(); bb=pg.locator("#hotDist").bounding_box()
    wd=pg.evaluate("document.documentElement.scrollWidth"); check(wd<=360 and bb["x"]+bb["width"]<=360, f"chart fits at 360 px ({bb})")
    pg.screenshot(path=os.path.join(TMP,"hotness-dist-360px.png"))
    pg.reload(); pg.wait_for_timeout(400)
    check(S().get("lh")=={"Bought EP/02 Second Track.wav":-5}, "local hotness is saved")
    check(not errs, "no page errors: "+str(errs)); b.close()
srv.terminate()
print("\n"+("ALL PASS" if not fails else str(len(fails))+" FAILED: "+str(fails))); sys.exit(1 if fails else 0)
