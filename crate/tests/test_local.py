"""Crate browser test, see crate/README.md section 7. Run: python3 crate/tests/test_local.py (Keeps → Local music folders, v2.27)"""
import json, subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
srv = subprocess.Popen([sys.executable,"-m","http.server","8771","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8771/crate/?test"
state={"settings":{"key":"","round":5,"max":10,"bonus":2,"rotate":1,"countAfter":30,"minDur":60,"chLimit":200,"gArt":0,"gDesc":0,"resumeMin":5,"autoSplit":True,"pick":"newest","block":"cover","announce":False,"annText":"x","keepAlive":True,"lockCtl":False,"quota":{"day":"","used":0}},
 "items":{"vid00000001":dict(id="vid00000001",t="A - B",c="C",cid="UC",d=200,added=1,plays=0,soft=0,status="hard",src="link")},"queue":[],"pos":0,"roundNo":1,"log":[],"subs":[]}
# a music folder on disk for the <input webkitdirectory> fallback
TD=tempfile.mkdtemp(); MD=os.path.join(TD,"MyMusic"); os.makedirs(os.path.join(MD,"EP One"))
for f in ["01 Intro.mp3","cover.jpg",os.path.join("EP One","02 Song.flac"),os.path.join("EP One","10 Outro.m4a"),"notes.txt"]:
    open(os.path.join(MD,f),"wb").write(b"x")
# showDirectoryPicker replaced by a real handle from the origin private file system (storable in IndexedDB like a picked folder)
FAKE_PICKER="""window.showDirectoryPicker=async()=>{const root=await navigator.storage.getDirectory();const d=await root.getDirectoryHandle('Bought',{create:true});
 for(const p of window.__files||[]){const parts=p.split('/');let h=d;for(const x of parts.slice(0,-1))h=await h.getDirectoryHandle(x,{create:true});await h.getFileHandle(parts.at(-1),{create:true})}
 window.__picks=(window.__picks||0)+1;return d};"""
fails=[]
def check(c,m):
    print(("PASS " if c else "FAIL ")+m)
    if not c: fails.append(m)
def pick_dir(pg,path):
    # Playwright's directory upload times out at a 360 px viewport (a Playwright quirk, not Crate's), so widen it for the upload only
    pg.set_viewport_size({"width":800,"height":780}); pg.set_input_files("#locIn",path); pg.set_viewport_size({"width":360,"height":780}); pg.wait_for_timeout(400)
def router(route):
    return route.continue_() if route.request.url.startswith("http://localhost") else route.abort()
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True)
    # ---- fallback: no File System Access API (Brave's default) ----
    ctx=b.new_context(viewport={"width":360,"height":780},is_mobile=True,has_touch=True); ctx.route("**/*",router)
    ctx.add_init_script("delete window.showDirectoryPicker")
    pg=ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto("http://localhost:8771/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(400)
    pg.tap("nav [data-v=keeps]"); pg.wait_for_timeout(200)
    check(pg.locator("#kchips [data-kf=local]").inner_text().strip()=="Local 0", "Keeps has a Local chip with 0 folders")
    pg.tap("#kchips [data-kf=local]"); pg.wait_for_timeout(200)
    check("No folders yet" in pg.inner_text("#klist"), "empty state shown")
    check("Pick again to play" in pg.inner_text("#kexp"), "without the API the note says to tap Pick again to play each session")
    check(pg.locator("#kchips [data-kf=hard]").count()==1 and not pg.locator("#kexp [data-a=copy]").count(), "export buttons are hidden on Local")
    pick_dir(pg,MD)
    txt=pg.inner_text("#klist")
    check("01 Intro.mp3" in txt and "02 Song.flac" in txt and "cover.jpg" not in txt and "notes.txt" not in txt, "picked folder lists only its 3 audio files: "+txt.replace("\n"," | ")[:200])
    check("MyMusic" in txt and "EP One" in txt, "folder name and sub folder shown")
    order=[x for x in ["01 Intro","02 Song","10 Outro"] if x in txt]; check(txt.index("02 Song")<txt.index("10 Outro"), "files sorted by path with numbers in order")
    pg.tap("[data-a=locback]"); pg.wait_for_timeout(200)
    t=pg.inner_text("#klist"); check("MyMusic" in t and "3 audio files" in t and "ready to play" in t, "folder row: name, count, ready to play")
    pick_dir(pg,MD); pg.tap("[data-a=locback]"); pg.wait_for_timeout(200)
    check(pg.locator("#klist [data-did]").count()==1, "picking the same folder again updates it instead of adding a second")
    pg.reload(); pg.wait_for_timeout(400); pg.tap("nav [data-v=keeps]"); pg.wait_for_timeout(300)
    check(pg.locator("#kchips [data-kf=local]").inner_text().strip()=="Local 1", "folder survives a reload (IndexedDB)")
    pg.tap("#kchips [data-kf=local]"); pg.wait_for_timeout(300)
    w=pg.evaluate("document.documentElement.scrollWidth"); check(w<=360, "no horizontal overflow at 360 px ("+str(w)+")")
    hs=pg.evaluate("[...document.querySelectorAll('#klist [data-did] button,#kexp button')].map(b=>Math.round(b.getBoundingClientRect().height))")
    check(min(hs)>=40, "touch targets ≥ 40 px: "+str(hs))
    pg.screenshot(path=os.path.join(os.environ.get("TMPDIR","/tmp"),"local-360px.png"))
    pg.tap("[data-a=locdel]"); pg.wait_for_timeout(150)
    check(pg.locator("#klist [data-did]").count()==1, "first ✕ tap only arms removal")
    pg.tap("[data-a=locdel]"); pg.wait_for_timeout(300)
    check(pg.locator("#klist [data-did]").count()==0 and "No folders yet" in pg.inner_text("#klist"), "second tap removes the folder")
    pg.reload(); pg.wait_for_timeout(400)
    check(pg.evaluate("__c.S().items.vid00000001.status")=="hard", "songs untouched")
    n=pg.evaluate("new Promise(r=>{const q=indexedDB.open('crate');q.onsuccess=()=>{const t=q.result.transaction('dirs').objectStore('dirs').count();t.onsuccess=()=>r(t.result)}})")
    check(n==0, "removal persisted in IndexedDB")
    check(not errs, "no page errors (fallback): "+str(errs)); ctx.close()
    # ---- File System Access API (Chrome, or Brave with the flag) ----
    ctx=b.new_context(viewport={"width":360,"height":780},is_mobile=True,has_touch=True); ctx.route("**/*",router); ctx.add_init_script(FAKE_PICKER)
    pg=ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto("http://localhost:8771/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.evaluate("new Promise(r=>{const q=indexedDB.open('crate',1);q.onupgradeneeded=()=>q.result.createObjectStore('emb');q.onsuccess=()=>{const t=q.result.transaction('emb','readwrite');t.objectStore('emb').put([1,2],'vid00000001');t.oncomplete=()=>{q.result.close();r()}}})")
    pg.goto(URL); pg.wait_for_timeout(400)
    pg.evaluate("window.__files=['a.mp3','Disc 2/b.opus','x.png']")
    pg.tap("nav [data-v=keeps]"); pg.tap("#kchips [data-kf=local]"); pg.wait_for_timeout(200)
    check("remembers the folder" in pg.inner_text("#kexp"), "with the API the note says the folder is remembered")
    pg.tap("[data-a=locadd]"); pg.wait_for_timeout(600)
    t=pg.inner_text("#klist"); check("Bought" in t and "a.mp3" in t and "b.opus" in t and "x.png" not in t, "picked handle scanned recursively: "+t.replace("\n"," | ")[:160])
    pg.evaluate("window.__files=['c.flac']")
    pg.tap("[data-a=locback]"); pg.wait_for_timeout(100); pg.tap("[data-a=locadd]"); pg.wait_for_timeout(600); pg.tap("[data-a=locback]"); pg.wait_for_timeout(200)
    check(pg.locator("#klist [data-did]").count()==1 and "3 audio files" in pg.inner_text("#klist"), "same folder again: no duplicate, rescanned (3 files)")
    check(pg.evaluate("new Promise(r=>{const q=indexedDB.open('crate');q.onsuccess=()=>{const t=q.result.transaction('emb').objectStore('emb').get('vid00000001');t.onsuccess=()=>r(JSON.stringify(t.result)+' v'+q.result.version)}})")=="[1,2] v2", "an old v1 database (embeddings) upgrades to v2 and keeps its embeddings")
    pg.reload(); pg.wait_for_timeout(400); pg.tap("nav [data-v=keeps]"); pg.tap("#kchips [data-kf=local]"); pg.wait_for_timeout(300)
    pg.evaluate("(async()=>{const r=await navigator.storage.getDirectory();const d=await r.getDirectoryHandle('Bought');await d.getFileHandle('d.wav',{create:true})})()"); pg.wait_for_timeout(100)
    picks=pg.evaluate("window.__picks||0")
    pg.tap("[data-a=locscan]"); pg.wait_for_timeout(600)
    check("4 audio files" in pg.inner_text("#klist") and pg.evaluate("window.__picks||0")==picks, "after a reload Rescan uses the stored handle without a new pick")
    check(not errs, "no page errors (API): "+str(errs)); ctx.close(); b.close()
srv.terminate()
print("\n"+("ALL PASS" if not fails else str(len(fails))+" FAILED")); sys.exit(1 if fails else 0)
