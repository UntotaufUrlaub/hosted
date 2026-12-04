"""Crate browser test, see crate/README.md section 7. Run: python3 crate/tests/test_backup.py"""
import json, subprocess, time, random, sys
from playwright.sync_api import sync_playwright
import os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
TMP=os.environ.get("TMPDIR","/tmp")

srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765", "--directory", ROOT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
URL = "http://localhost:8765/crate/"
random.seed(1)
def make_state(n):
    st = ["active","hard","keep","ignore","dropped","bad"]
    items = {}
    for i in range(n):
        vid = f"vid{i:08d}"[-11:]
        it = {"id": vid, "t": f"Artist {i%50} - Song “{i}” <b>&'\"", "c": f"Channel {i%50}", "cid": "UC"+"x"*22, "d": random.randint(60,4000),
              "added": 1764000000000+i, "plays": random.randint(0,9), "soft": random.randint(0,2), "sdrop": random.randint(0,2),
              "status": random.choice(st), "src": "link"}
        if i%7==0: it["resume"] = 123.4
        if i%11==0: it["sub"] = "sabc"; it["src"]="sub"
        if i%13==0: it["x"] = "Some description text with ümlauts and emoji 🎵 " * 3
        if it["status"]=="hard": it["keptAt"]=1764000000000
        items[vid] = it
    ids = list(items)
    return {"settings":{"key":"AIzaTESTKEY","round":8,"max":10,"bonus":2,"rotate":1,"countAfter":30,"minDur":60,"chLimit":200,"gArt":40,"gDesc":60,
            "resumeMin":5,"autoSplit":True,"softBack":False,"keepMix":0,"pick":"newest","block":"cover, live","announce":True,"annText":"Letztes Mal","keepAlive":True,"lockCtl":False,"quota":{"day":"2026-12-02","used":321}},
            "items":items,"queue":[i for i in ids if items[i]["status"]=="active"][:8],"pos":3,"roundNo":17,
            "log":[{"id":ids[4],"t":"x","c":"y","at":1764000000000,"plays":2,"soft":0,"from":"active"},{"id":ids[5],"t":"a","c":"b","at":1764000000001,"plays":5,"soft":0,"sdrop":3,"from":"active","auto":True}],
            "subs":[{"id":"sabc","kind":"search","q":"Beyoncé","name":"Beyoncé","created":1,"since":2,"lastCheck":int(time.time()*1000),"added":4},{"id":"sdef","kind":"channel","q":"UCx","cid":"UCxxxxxxxxxxxxxxxxxxxxxx","name":"Chan","created":1,"since":2,"lastCheck":int(time.time()*1000),"added":0,"paused":True}]}
fails = []
def check(cond, msg):
    print(("PASS " if cond else "FAIL ")+msg); 
    if not cond: fails.append(msg)
with sync_playwright() as p:
    b = p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}), headless=True)
    ctx = b.new_context(accept_downloads=True)
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith("http://localhost") else r.abort())
    pg = ctx.new_page()
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    for n in (300, 3000):
        state = make_state(n)
        pg.goto("http://localhost:8765/"); pg.evaluate("s=>localStorage.setItem('crate.v1', s)", json.dumps(state))
        pg.goto(URL); pg.wait_for_timeout(800)
        before = json.loads(pg.evaluate("localStorage.getItem('crate.v1')"))
        print(f"--- {n} items, stored size {len(json.dumps(before))/1e6:.2f} MB")
        check(before["items"]==state["items"] and before["log"]==state["log"] and before["subs"]==state["subs"], "boot keeps items, log, subs unchanged")
        pg.wait_for_timeout(3500)
        pg.click("#gear")
        with pg.expect_download() as dl: pg.click("#bexp")
        path = f"{TMP}/crate_backup_{n}.json"; dl.value.save_as(path)
        bk = json.load(open(path))
        if bk!=before:
            for k in set(bk)|set(before):
                if bk.get(k)!=before.get(k):
                    print("  differs:",k)
                    if k=="items":
                        d=[i for i in before["items"] if bk["items"].get(i)!=before["items"][i]][:2]
                        for i in d: print("   ",before["items"][i],"\n  ->",bk["items"].get(i))
                    elif k!="items": print("   ",str(before.get(k))[:300],"\n  ->",str(bk.get(k))[:300])
        check(bk==before, "backup file equals stored state exactly")
        # erase (two taps)
        pg.click("#wipe"); pg.click("#wipe"); pg.wait_for_timeout(600)
        wiped = json.loads(pg.evaluate("localStorage.getItem('crate.v1')"))
        check(wiped["items"]=={} and wiped["settings"]["key"]=="AIzaTESTKEY", "erase clears songs, keeps API key")
        # bad file must not change anything
        open(TMP+"/crate_bad.json","w").write("{not json")
        pg.set_input_files("#bfile", TMP+"/crate_bad.json"); pg.wait_for_timeout(500)
        check(json.loads(pg.evaluate("localStorage.getItem('crate.v1')"))==wiped, "invalid file leaves state untouched")
        open(TMP+"/crate_other.json","w").write('{"foo":1}')
        pg.set_input_files("#bfile", TMP+"/crate_other.json"); pg.wait_for_timeout(500)
        check(json.loads(pg.evaluate("localStorage.getItem('crate.v1')"))==wiped, "non-Crate JSON leaves state untouched")
        # restore
        pg.set_input_files("#bfile", path); pg.wait_for_timeout(800)
        after = json.loads(pg.evaluate("localStorage.getItem('crate.v1')"))
        check(after==before, "restore brings back the exact state")
        pg.goto(URL); pg.wait_for_timeout(800)
        again = json.loads(pg.evaluate("localStorage.getItem('crate.v1')"))
        check(again["items"]==before["items"] and again["log"]==before["log"] and again["subs"]==before["subs"] and again["settings"]==before["settings"], "restored state survives a reload")
        ui = pg.inner_text("#hstat")
        check(str(sum(1 for i in before['items'].values() if i['status']=='active')) in ui, "UI shows restored counts: "+ui.replace("\n"," / "))
    # two tabs: change in tab A must not be overwritten when tab B closes
    pg2 = ctx.new_page(); pg2.goto(URL); pg2.wait_for_timeout(600)
    pg.evaluate("()=>{const it=Object.values(S.items)[0];it.plays=99;save()}") if False else None
    first = pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('crate.v1')).items)[0]")
    pg.goto(URL); pg.wait_for_timeout(600)
    pg.click("text=Library"); pg.wait_for_timeout(300)
    pg.click(".row .d >> nth=0"); pg.wait_for_timeout(800)
    dropped_after = json.loads(pg.evaluate("localStorage.getItem('crate.v1')"))
    n_log = len(dropped_after["log"])
    pg2.wait_for_timeout(300); pg2.close(); pg.wait_for_timeout(400)
    final = json.loads(pg.evaluate("localStorage.getItem('crate.v1')"))
    check(len(final["log"])==n_log and final==dropped_after, "closing a second tab doesn't overwrite a drop made in the first")
    pg.goto(URL); pg.click("#gear")
    # old-version backup (no subs/sdrop fields) must restore and get defaults
    old = make_state(20); del old["subs"]; old["settings"].pop("block"); old["settings"].pop("gArt")
    for it in old["items"].values(): it.pop("sdrop",None)
    json.dump(old, open(TMP+"/crate_old.json","w"))
    pg.click("#gear") if not pg.is_visible("#bexp") else None
    pg.set_input_files("#bfile", TMP+"/crate_old.json"); pg.wait_for_timeout(800)
    r = json.loads(pg.evaluate("localStorage.getItem('crate.v1')"))
    check(r["items"]==old["items"] and r["subs"]==[] and "block" in r["settings"] and r["settings"]["gArt"]==0, "older backup restores and gets new defaults")
    check(not errs, "no page errors: "+"; ".join(errs[:3]))
    b.close()
srv.terminate()
print("\nRESULT:", "ALL PASSED" if not fails else f"{len(fails)} FAILED")
