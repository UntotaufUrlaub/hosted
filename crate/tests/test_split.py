"""Crate browser test, see crate/README.md section 7. Run: python3 crate/tests/test_split.py (split by hand and local file tracking, v2.36)"""
import json, subprocess, time, sys, os, tempfile, wave
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
TMP=os.environ.get("TMPDIR","/tmp")
srv = subprocess.Popen([sys.executable,"-m","http.server","8774","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8774/crate/?test"
# fake player: time only moves with seekTo / loadVideoById, so the test sets it
FAKE_YT = """
window.YT={Player:function(id,opts){const self=this;let st=-1,t=0,dur=1200;self.calls=[];window.__yt=self;
 const emit=s=>{st=s;opts.events.onStateChange&&opts.events.onStateChange({data:s})};
 self.loadVideoById=o=>{if(typeof o==='string')o={videoId:o};self.calls.push(o);t=o.startSeconds||0;emit(1)};
 self.end=()=>emit(0);self.getCurrentTime=()=>t;self.getDuration=()=>dur;self.getPlayerState=()=>st;self.playVideo=()=>emit(1);self.pauseVideo=()=>emit(2);self.stopVideo=()=>{st=5};self.seekTo=x=>{t=x};
 setTimeout(()=>opts.events.onReady&&opts.events.onReady(),10)}};
setTimeout(()=>window.onYouTubeIframeAPIReady&&window.onYouTubeIframeAPIReady(),0);"""
MIX="mixMIX00001"
items={MIX:dict(id=MIX,t="Night Drive Mix",c="MixChan",cid="UC",d=1200,added=1764000000100,plays=3,soft=1,status="active",src="link",w={"2026-W50":3},h=1.5)}
for i in range(6):
    vid=f"vid{i:08d}"; items[vid]=dict(id=vid,t=f"Artist {i} - Song {i}",c=f"Chan{i}",cid="UC",d=200,added=1764000000000+i,plays=0,soft=0,status="active",src="link")
state={"settings":{"key":"","round":4,"max":10,"bonus":2,"rotate":1,"countAfter":30,"minDur":60,"chLimit":200,"gArt":0,"gDesc":0,"resumeMin":5,"autoSplit":True,"softBack":False,"keepMix":0,"pick":"newest","block":"cover","announce":False,"annText":"x","keepAlive":True,"lockCtl":False,"quota":{"day":"","used":0}},
 "items":items,"queue":[MIX,"vid00000000","vid00000001","vid00000002"],"pos":0,"roundNo":1,"log":[],"subs":[]}
TD=tempfile.mkdtemp(); MD=os.path.join(TD,"Live Sets"); os.makedirs(MD)
def wav(path,sec):
    w=wave.open(path,"wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b"\x00\x00"*int(8000*sec)); w.close()
wav(os.path.join(MD,"Festival Set.wav"),30)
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
    pg.goto("http://localhost:8774/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(400)
    S=lambda: pg.evaluate("__c.S()")
    I=lambda: S()["items"]
    # --- parsing ---
    st=pg.evaluate("__c.parseStamps('Tracklist\\n10:00 B - Other\\n0:00 Intro\\n[2:00] 2. A - Song\\n1:02:03\\nno time here\\n2:00')")
    check(st==[{"s":0,"n":"Intro"},{"s":120,"n":"A - Song"},{"s":600,"n":"B - Other"},{"s":3723,"n":""}], "parseStamps: any order, [m:ss], numbering, h:mm:ss, duplicates keep the name: "+str(st))
    # --- split here on a whole long video ---
    pg.tap("#start"); pg.wait_for_timeout(500)
    check(S()["queue"][S()["pos"]]==MIX, "the long video plays")
    chip=pg.locator("#badges [data-a=splitopen]")
    check(chip.count()==1, "Split… chip on a long video")
    check(pg.evaluate("document.querySelector('#splitbox').hidden"), "split box closed at first")
    pg.evaluate("__yt.seekTo(300)"); calls=pg.evaluate("__yt.calls.length")
    chip.tap(); pg.wait_for_timeout(150)
    check(not pg.evaluate("document.querySelector('#splitbox').hidden") and pg.inner_text("#splitAt")=="Split here at 5:00", "box opens with the time taken at the tap: "+pg.inner_text("#splitAt"))
    for sel in ["#splitAt","[data-a=splitlist]","[data-a=splitx]"]:
        bb=pg.locator(sel).bounding_box(); check(bb["height"]>=44 and bb["x"]+bb["width"]<=360, sel+" is 44 px high and fits at 360 px")
    check(pg.evaluate("document.documentElement.scrollWidth")<=360, "no horizontal overflow with the box open")
    pg.tap("[data-seek='10']"); pg.wait_for_timeout(100)
    check(pg.evaluate("__yt.getCurrentTime()")==310 and pg.inner_text("#splitAt")=="Split here at 5:10", "+10 s jumps ahead and moves the split point")
    pg.tap("[data-seek='-2']"); pg.tap("[data-seek='-10']"); pg.tap("[data-seek='2']"); pg.wait_for_timeout(100)
    check(pg.evaluate("__yt.getCurrentTime()")==300 and pg.inner_text("#splitAt")=="Split here at 5:00", "−2, −10, +2 land back on 5:00")
    bb=[pg.locator("[data-seek]").nth(i).bounding_box() for i in range(4)]
    check(all(x["height"]>=44 for x in bb) and bb[3]["x"]+bb[3]["width"]<=360, "seek buttons are 44 px high and fit at 360 px")
    pg.evaluate("__yt.seekTo(305)")   # time goes on; the split uses the time of the tap
    pg.screenshot(path=os.path.join(TMP,"split-box-360px.png"))
    pg.tap("#splitAt"); pg.wait_for_timeout(200)
    it=I(); s=S()
    a,bp=it.get(MIX+"@0"),it.get(MIX+"@300")
    check(it[MIX]["status"]=="split", "the whole video becomes a split mix")
    check(a and a["plays"]==3 and a["soft"]==1 and a.get("w")=={"2026-W50":3} and a.get("h")==1.5 and a["e"]==300 and a.get("mv")==1, "first piece takes over plays, soft keeps, history and hotness: "+str(a))
    check("w" not in it[MIX] and "plays" not in it[MIX], "the video itself no longer holds them (no double counting)")
    check(bp and bp["plays"]==0 and bp["s"]==300 and not bp.get("e") and bp["t"]=="Night Drive Mix · from 5:00", "second piece starts at 0 plays: "+str(bp))
    check((a["part"],a["parts"],bp["part"],bp["parts"])==(1,2,2,2), "numbered by position")
    check(s["queue"][s["pos"]]==MIX+"@300" and MIX+"@0" not in s["queue"], "the new piece takes the slot, the first goes to the backlog")
    check(pg.evaluate("__yt.calls.length")==calls, "no reload: the video keeps playing")
    check("Part 2 of 2" in pg.inner_text("#badges") and pg.evaluate("document.querySelector('#splitbox').hidden"), "card shows Part 2 of 2, box closed")
    # undo
    pg.tap("#tundo"); pg.wait_for_timeout(300); it=I(); s=S()
    check(it[MIX]["status"]=="active" and it[MIX]["plays"]==3 and MIX+"@0" not in it and MIX+"@300" not in it and s["queue"][s["pos"]]==MIX, "Undo restores the whole video")
    # split again, then a tracklist
    pg.evaluate("__yt.seekTo(300)"); pg.tap("#badges [data-a=splitopen]"); pg.tap("#splitAt"); pg.wait_for_timeout(200)
    pg.evaluate("()=>{__c.S().items['%s@300'].plays=2}"%MIX)
    pg.evaluate("__yt.seekTo(650)"); pg.tap("#badges [data-a=splitopen]")
    pg.fill("#splitTxt","0:00 Intro\n2:00 A - Song\n5:00 Second\n10:00 B - Other"); pg.tap("[data-a=splitlist]"); pg.wait_for_timeout(300)
    it=I(); s=S(); ps=sorted([x for x in it.values() if x["id"].startswith(MIX+"@")],key=lambda x:x["s"])
    check([x["s"] for x in ps]==[0,120,300,600], "tracklist adds split points 2:00 and 10:00: "+str([x["s"] for x in ps]))
    check([x["part"] for x in ps]==[1,2,3,4] and all(x["parts"]==4 for x in ps), "renumbered 1..4")
    check(ps[0]["plays"]>=3 and ps[2]["plays"]==2 and ps[1]["plays"]==0 and ps[3]["plays"]<=1, "existing pieces keep their plays, new ones start at 0: "+str([x["plays"] for x in ps]))
    check(ps[0]["t"]=="Night Drive Mix · Intro" and ps[1]["t"]=="Night Drive Mix · A - Song" and ps[2]["chap"]=="Second", "names from the list (existing starts only renamed)")
    check(ps[0]["e"]==120 and ps[1]["e"]==300 and ps[2]["e"]==600 and not ps[3].get("e"), "ends follow the next start")
    check(pg.evaluate("__c.artistName(__c.S().items['%s@120'])"%MIX)=="A", "artist comes from the piece name")
    check(s["queue"][s["pos"]]==MIX+"@600", "playing position 10:50 moved on to the piece that holds it")
    check("Added 2 split points, named 2 parts" in pg.inner_text("#tmsg"), "toast: "+pg.inner_text("#tmsg"))
    # split inside piece 2 renumbers later pieces
    pg.evaluate("()=>{const it=__c.S().items['%s@120'];it.plays=4}"%MIX)
    r=pg.evaluate("__c.splitVid('%s',[{s:200,n:''}])"%MIX); it=I()
    ps=sorted([x for x in it.values() if x["id"].startswith(MIX+"@")],key=lambda x:x["s"])
    check([(x["s"],x["part"]) for x in ps]==[(0,1),(120,2),(200,3),(300,4),(600,5)], "splitting piece 2 makes it 2 and 3, later pieces move up one")
    check(it[MIX+"@120"]["plays"]==4 and it[MIX+"@120"]["e"]==200 and it[MIX+"@200"]["plays"]==0 and it[MIX+"@200"]["e"]==300, "left half keeps its data, right half starts fresh")
    # too close: nothing changes
    n0=len(I()); pg.evaluate("__yt.seekTo(601)"); pg.tap("#badges [data-a=splitopen]"); pg.tap("#splitAt"); pg.wait_for_timeout(200)
    check(len(I())==n0 and "Too close" in pg.inner_text("#tmsg"), "a split right at a piece start is refused")
    # a short song has no Split… chip
    pg.evaluate("()=>{const S=__c.S();S.pos=1;__c.save()}"); pg.tap("#next"); pg.wait_for_timeout(300)
    cur=S()["queue"][S()["pos"]]
    check(not cur.startswith(MIX) and pg.locator("#badges [data-a=splitopen]").count()==0, "no Split… chip on a normal song ("+cur+")")
    # undo split gives the counts back to the video
    pg.evaluate("()=>{const S=__c.S();for(const k in S.items)if(k.startsWith('%s@'))S.items[k].status='active';S.queue=S.queue.filter(x=>!x.startsWith('%s@'))}"%(MIX,MIX))
    p0=I()[MIX+"@0"]
    pg.tap("nav [data-v=lib]"); pg.tap("[data-lf=split]"); pg.wait_for_timeout(200)
    pg.locator("[data-a=unsplit]").first.tap(); pg.wait_for_timeout(200); it=I()
    check(it[MIX]["status"]=="active" and it[MIX]["plays"]==p0["plays"] and it[MIX].get("w")==p0["w"] and not any(k.startswith(MIX+"@") for k in it), "undo split: pieces removed, counts back on the video: "+str(it[MIX]))
    # --- local files: tracking and splitting ---
    pg.evaluate("()=>{__c.S().settings.countAfter=2}")
    pg.tap("nav [data-v=keeps]"); pg.tap("#kchips [data-kf=local]"); pg.wait_for_timeout(200)
    pg.set_viewport_size({"width":800,"height":780}); pg.set_input_files("#locIn",MD); pg.set_viewport_size({"width":360,"height":780}); pg.wait_for_timeout(400)
    if pg.locator("[data-a=locback]").count()==0: pg.tap("[data-a=locopen]"); pg.wait_for_timeout(200)
    pg.locator("[data-a=locplay]").first.tap(); pg.wait_for_timeout(800)
    check(pg.evaluate("__c.locOn()"), "local file plays")
    pg.wait_for_timeout(2600)
    lt=S().get("lt",{})
    check(lt.get("Live Sets/Festival Set.wav",{}).get("n")==1 and len(lt["Live Sets/Festival Set.wav"].get("w",{}))==1, "a local listen is recorded with its week: "+str(lt))
    check("1 play" in pg.inner_text("#mtxt"), "card shows the local plays: "+pg.inner_text("#mtxt"))
    check(pg.locator("#badges [data-a=splitopen]").count()==1, "Split… chip on a local file")
    pg.evaluate("__c.lau().currentTime=8.2"); pg.wait_for_timeout(100)
    pg.tap("#badges [data-a=splitopen]"); check(pg.inner_text("#splitAt")=="Split here at 0:08", "local split time: "+pg.inner_text("#splitAt"))
    pg.tap("[data-seek='10']"); pg.wait_for_timeout(100)
    check(abs(pg.evaluate("__c.lau().currentTime")-18.2)<0.3 and pg.inner_text("#splitAt")=="Split here at 0:18", "+10 s in a local file")
    pg.tap("[data-seek='-10']"); pg.wait_for_timeout(100)
    check(pg.inner_text("#splitAt")=="Split here at 0:08", "−10 s back in the local file")
    pg.tap("#splitAt"); pg.wait_for_timeout(200)
    s=S(); pv=pg.evaluate("__c.preview()")
    check(s.get("ls",{}).get("Live Sets/Festival Set.wav")==[{"s":0},{"s":8}], "split point stored by folder name and path: "+str(s.get("ls")))
    check(pv and pv["id"].endswith("@8") and pv["local"]["s"]==8 and pg.evaluate("__c.locOn()"), "playback carries on as the new piece")
    check("Part 2 of 2" in pg.inner_text("#badges"), "badge Part 2 of 2 on the local piece")
    pg.wait_for_timeout(2600)
    lt=S().get("lt",{})
    check(lt.get("Live Sets/Festival Set.wav@8",{}).get("n")==1 and lt["Live Sets/Festival Set.wav"]["n"]==1, "the new piece counts on its own key; the first keeps its play: "+str(lt))
    pg.evaluate("__c.heat(__c.preview(),1)")
    check(S()["lh"].get("Live Sets/Festival Set.wav@8")==1, "hotness of the piece under its own key")
    check(pg.evaluate("__c.hotDist().hs.length")==2, "distribution chart counts both pieces")
    # tracklist for the local file names and adds a piece
    pg.tap("#badges [data-a=splitopen]"); pg.fill("#splitTxt","0:00 DJ One - Opener\n0:20 DJ Two - Closer"); pg.tap("[data-a=splitlist]"); pg.wait_for_timeout(200)
    ls=S()["ls"]["Live Sets/Festival Set.wav"]
    check(ls==[{"s":0,"n":"DJ One - Opener"},{"s":8},{"s":20,"n":"DJ Two - Closer"}], "local tracklist: names and a new point: "+str(ls))
    pool=pg.evaluate("__c.localPool()")
    check([(x["t"],x["c"],x["local"]["s"],x["local"]["e"]) for x in pool]==[("Opener","DJ One",0,8),("Festival Set · from 0:08","Live Sets",8,20),("Closer","DJ Two",20,0)], "pool: one entry per piece: "+str([(x['t'],x['c'],x['local']['s'],x['local']['e']) for x in pool]))
    # a piece stops at its end
    pg.tap("nav [data-v=keeps]"); pg.wait_for_timeout(200)
    txt=pg.inner_text("#klist")
    check("split into 3 parts" in txt and "1. Opener" in txt and "2. Festival Set · from 0:08" in txt and "1 play" in txt, "Local list shows the pieces with plays")
    pg.screenshot(path=os.path.join(TMP,"local-pieces-360px.png"))
    check(pg.evaluate("document.documentElement.scrollWidth")<=360, "no horizontal overflow in the piece list")
    pg.locator("[data-pid$='@8']").tap(); pg.wait_for_timeout(600)
    pg.tap("#badges [data-a=splitopen]"); pg.tap("[data-seek='10']"); pg.tap("[data-seek='10']"); pg.wait_for_timeout(100)
    check(abs(pg.evaluate("__c.lau().currentTime")-19)<0.3 and pg.evaluate("__c.preview().id").endswith("@8"), "seeking stays inside the playing part (0:08–0:20)")
    pg.tap("[data-a=splitx]")
    pg.evaluate("__c.lau().currentTime=19"); pg.wait_for_timeout(2300)
    pv=pg.evaluate("__c.preview()")
    check(not (pv and pv.get("id","").endswith("@8")), "piece 0:08–0:20 ends at 0:20 (ticker)")
    # join
    pg.tap("nav [data-v=keeps]"); pg.wait_for_timeout(200)
    pg.tap("[data-a=locjoin]"); pg.wait_for_timeout(200); s=S()
    check("Live Sets/Festival Set.wav" not in s.get("ls",{}) and "Live Sets/Festival Set.wav@8" not in s.get("lt",{}) and s["lt"]["Live Sets/Festival Set.wav"]["n"]>=1, "Join removes the pieces and their data, the file keeps its own")
    pg.tap("#tundo"); pg.wait_for_timeout(200); s=S()
    check(len(s.get("ls",{}).get("Live Sets/Festival Set.wav",[]))==3 and s["lt"].get("Live Sets/Festival Set.wav@8",{}).get("n",0)>=1, "Undo brings the pieces and their plays back: "+str((s.get("ls"),s.get("lt"),pg.inner_text("#tmsg"))))
    check(not errs, "no page errors: "+str(errs)); b.close()
srv.terminate()
print("\n"+("ALL PASS" if not fails else str(len(fails))+" FAILED")); sys.exit(1 if fails else 0)
