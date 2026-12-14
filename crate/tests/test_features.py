"""Crate browser test, see crate/README.md section 7. Run: python3 crate/tests/test_features.py"""
import json, subprocess, time, sys, re
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
import os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
CHROME=os.environ.get("CHROME","/usr/bin/google-chrome")
TMP=os.environ.get("TMPDIR","/tmp")

srv = subprocess.Popen([sys.executable,"-m","http.server","8766","--directory",ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
URL="http://localhost:8766/crate/?test"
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
def add(i,t,c,status="active",**kw):
    vid=f"vid{i:08d}"; base=dict(id=vid,t=t,c=c,cid="UC"+c,d=200,added=1764000000000+i,plays=0,soft=0,status=status,src="link"); base.update(kw); items[vid]=base; return vid
for i in range(12): add(i,f"Artist {i%4} - Song {i}",f"Chan{i%4}")
for i in range(12,16): add(i,f"Kept {i%2} - Tune {i}",f"K{i%2}",status="keep",plays=8,soft=1)
mix=add(99,"Chill Mix","MixChan",d=1500); items[mix]["d"]=1500
state={"settings":{"key":"AIzaFAKE","round":5,"max":10,"bonus":2,"rotate":1,"countAfter":30,"minDur":60,"chLimit":200,"gArt":0,"gDesc":0,"resumeMin":5,"autoSplit":True,"pick":"newest","block":"cover","announce":False,"annText":"x","keepAlive":True,"lockCtl":False,"quota":{"day":"","used":0}},
 "items":items,"queue":[],"pos":0,"roundNo":1,"log":[],"subs":[]}
fails=[]
V=lambda x:str(x).split("@")[0]
def check(c,m):
    print(("PASS " if c else "FAIL ")+m)
    if not c: fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch(**({"executable_path":CHROME} if os.path.exists(CHROME) else {}),headless=True)
    ctx=b.new_context(); ctx.route("**/*",router); pg=ctx.new_page()
    errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto("http://localhost:8766/"); pg.evaluate("s=>localStorage.setItem('crate.v1',s)",json.dumps(state))
    pg.goto(URL); pg.wait_for_timeout(500)
    S=lambda: pg.evaluate("__c.S()")
    calls=lambda: pg.evaluate("window.__yt?__yt.calls:[]")
    pg.evaluate("window.__speed=0")
    pg.click("#start"); pg.wait_for_timeout(600)
    s=S(); check(len(s["queue"])==5, "round has 5 songs")
    check(calls() and calls()[-1]["videoId"]==V(s["queue"][s["pos"]]), "start plays the current song")
    # ---- Later
    cur=s["queue"][s["pos"]]; s["items"][cur]["plays"]
    pg.evaluate(f"(()=>{{const S=__c.S();S.items['{cur}'].plays=4;S.items['{cur}'].soft=1;__c.save()}})()")
    pg.click("#later"); pg.wait_for_timeout(400); s=S()
    check(cur not in s["queue"] and len(s["queue"])==5, "Later: song left the round, round still has 5")
    check(s["items"][cur]["status"]=="active" and s["items"][cur]["plays"]==4 and s["items"][cur]["soft"]==1, "Later: song is back in backlog with plays and soft keep kept")
    check(calls()[-1]["videoId"]==V(s["queue"][s["pos"]]), "Later: the replacement starts playing")
    pg.click("#undo"); pg.wait_for_timeout(400); s=S()
    check(cur in s["queue"], "Undo puts it back in the round")
    # ---- play-through counting
    pg.evaluate("window.__speed=60"); pg.wait_for_timeout(2500); pg.evaluate("window.__speed=0"); s=S()
    check(sum(i["plays"] for i in s["items"].values() if i["status"]=="active")>4, "songs play through and get counted")
    # ---- split (manual, via mocked API) on the mix
    pg.evaluate(f"window.__dur=1500;__c.playNow('{mix}')"); pg.wait_for_timeout(500)
    check(calls()[-1]["videoId"]==V(mix), "mix is playing")
    check(len(S()["queue"])==5, "Play now keeps the round at its set length")
    # lowest play count goes back; among ties the last one
    q=S()["queue"]; pos=S()["pos"]
    others=[x for j,x in enumerate(q) if j!=pos]
    setp=";".join(f"S.items['{x}'].plays={n}" for x,n in zip(others+[q[pos]],[3,1,1,4,5]))
    pg.evaluate("(()=>{const S=__c.S();"+setp+";__c.save()})()")
    extra=[k for k,v in S()["items"].items() if v["status"]=="active" and k not in q and "@" not in k and not k.startswith("vid00000099")][0]
    pg.evaluate(f"__c.playNow('{extra}')"); pg.wait_for_timeout(300); q2=S()["queue"]
    check(others[2] not in q2 and others[1] in q2 and len(q2)==5 and extra in q2, "Play now sends back the last of the lowest-played songs")
    pg.evaluate(f"__c.playNow('{mix}')"); pg.wait_for_timeout(300)
    pg.click("[data-a=split]"); pg.wait_for_timeout(800); s=S()
    parts=[k for k in s["items"] if k.startswith(mix+"@")]
    check(len(parts)==4 and s["items"][mix]["status"]=="split", f"split created {len(parts)} parts, mix marked split")
    p2=mix+"@370"; check(s["items"].get(p2,{}).get("t")=="Chill Mix · Bonobo - Kerala", "part title = video title · chapter name")
    check(mix not in s["queue"], "the mix left the round")
    pg.evaluate(f"__c.playNow('{p2}')"); pg.wait_for_timeout(400)
    c=calls()[-1]; check(c.get("videoId")==mix and c.get("startSeconds")==370 and c.get("endSeconds")==705, f"part plays its section: {c}")
    pg.evaluate("window.__speed=200"); pg.wait_for_timeout(2500); pg.evaluate("window.__speed=0"); s=S()
    check(s["items"][p2]["plays"]>=1, "part got its own play count")
    th=pg.evaluate(f"__c.th('{p2}')"); yu=pg.evaluate(f"__c.yurl('{p2}')")
    check(th.endswith(f"/vi/{mix}/mqdefault.jpg") and yu.endswith(f"v={mix}&t=370s"), "thumbnail and link of a part point to the right video and time")
    # ---- auto-split on import
    pg.click("#nav [data-v=lib]"); pg.fill("#links","https://youtu.be/MIX00000002"); pg.click("#add"); pg.wait_for_timeout(1200)
    msg=pg.inner_text("#addst"); s=S()
    check("Split 1 long video" in msg and len([k for k in s["items"] if k.startswith("MIX00000002@")])==4, "import auto-splits a mix: "+msg)
    # ---- unsplit
    pg.click("[data-lf=split]"); pg.wait_for_timeout(200)
    pg.click(f"[data-id='MIX00000002'] [data-a=unsplit]"); pg.wait_for_timeout(300); s=S()
    check(s["items"]["MIX00000002"]["status"]=="active" and not [k for k in s["items"] if k.startswith("MIX00000002@")], "undo split restores the mix and removes its parts")
    # ---- duel
    pg.click("#nav [data-v=keeps]"); pg.click("[data-kf=keep]"); pg.click("[data-a=duel]"); pg.wait_for_timeout(500)
    d=pg.evaluate("__c.duel()"); check(d and d["a"] and d["b"] and d["a"]!=d["b"], "duel shows a pair")
    ka=lambda v: pg.evaluate(f"__c.artistKey(__c.S().items['{v}'])")
    check(ka(d["a"])==ka(d["b"]), "pair is from the same artist when possible")
    check(calls()[-1]["videoId"]==V(d["a"]), "left song plays first")
    before={k:v["plays"] for k,v in S()["items"].items()}
    pg.evaluate("window.__speed=100"); pg.wait_for_timeout(2500); pg.evaluate("window.__speed=0")
    vids=[c["videoId"] for c in calls()[-4:]]; check(d["a"] in vids and d["b"] in vids, "the two songs alternate")
    after={k:v["plays"] for k,v in S()["items"].items()}
    check(after[d["a"]]==before[d["a"]] and after[d["b"]]==before[d["b"]], "duel plays are not counted")
    pg.wait_for_timeout(1100)
    d=pg.evaluate("__c.duel()"); left=d["a"]; pg.click(".dc >> nth=0 >> [data-da=keep]"); pg.wait_for_timeout(300); s=S()
    check(s["items"][left]["status"]=="hard", "Keep left → hard keep")
    d2=pg.evaluate("__c.duel()"); check(d2["a"]!=left and d2["b"]!=left, "a new pair without the kept song")
    pg.click("[data-da=undo]"); pg.wait_for_timeout(300); s=S()
    check(s["items"][left]["status"]=="keep" and pg.evaluate("__c.duel().a")==left, "Undo in duel restores the song and the pair")
    d=pg.evaluate("__c.duel()"); pg.click("[data-da=skip]"); pg.wait_for_timeout(300); d3=pg.evaluate("__c.duel()")
    check(sorted([d3["a"],d3["b"]])!=sorted([d["a"],d["b"]]) and all(S()["items"][x]["status"]=="keep" for x in (d["a"],d["b"])), "Undecided → new pair, both stay")
    right=d3["b"]; pg.click(".dc >> nth=1 >> [data-da=drop]"); pg.wait_for_timeout(300); s=S()
    check(s["items"][right]["status"]=="dropped" and s["log"][0]["id"]==right, "Drop right → dropped and logged")
    pg.click("#dclose"); pg.wait_for_timeout(400)
    check(pg.evaluate("__c.duel()")==None and calls()[-1]["videoId"]==V(S()["queue"][S()["pos"]]), "closing the duel resumes the round")
    # ---- softBack setting
    pg.click("#nav [data-v=play]"); pg.wait_for_timeout(300)
    pg.evaluate("(()=>{const S=__c.S();S.settings.softBack=true;for(const i of Object.values(S.items))if(i.status==='active'){i.plays=0;i.soft=0;i.sdrop=0}__c.save()})()")
    pg.evaluate("__c.playNow(__c.S().queue[0])"); pg.wait_for_timeout(300)
    cur=S()["queue"][S()["pos"]]; sk=S()["items"][cur]["soft"]
    pg.click(".acts [data-a=soft]"); pg.wait_for_timeout(300); s=S()
    check(cur in s["queue"] and calls()[-1]["videoId"]==V(cur) and s["items"][cur]["soft"]==sk+1, "softBack: soft-kept song keeps playing")
    pg.evaluate("__yt.end()"); pg.wait_for_timeout(400); s=S()
    check(cur not in s["queue"] and s["items"][cur]["status"]=="active" and len(s["queue"])==5, "softBack: after it ends it's back in the backlog, round stays full")
    cur=s["queue"][s["pos"]]
    pg.click(".acts [data-a=sdrop]"); pg.wait_for_timeout(300); s=S()
    check(cur not in s["queue"] and s["items"][cur]["status"]=="active" and s["items"][cur]["sdrop"]>=1 and calls()[-1]["videoId"]==V(s["queue"][s["pos"]]), "softBack: soft drop sends it back right away and plays the replacement")
    pg.click("#undo"); pg.wait_for_timeout(300); s=S()
    check(cur in s["queue"], "softBack: undo brings it back into the round")
    pg.evaluate("(()=>{const S=__c.S();S.settings.softBack=false;for(const i of Object.values(S.items))if(i.status==='active'){i.plays=0;i.soft=0;i.sdrop=0}__c.save()})()")
    pg.evaluate("__c.playNow(__c.S().queue[0])"); pg.wait_for_timeout(300)
    cur=S()["queue"][S()["pos"]]
    pg.click(".acts [data-a=sdrop]"); pg.wait_for_timeout(300); s=S()
    check(cur in s["queue"], "setting off: soft drop keeps the song in the round (old behaviour)")
    # ---- swipe directions
    pg.click("#nav [data-v=play]"); pg.wait_for_timeout(200)
    pg.evaluate("(()=>{const S=__c.S();for(const i of Object.values(S.items))if(i.status==='active'){i.plays=0;i.soft=0;i.sdrop=0}__c.save()})()")
    def swipe(dx,dy):
        bx=pg.locator("#card .meta").bounding_box(); x=bx["x"]+bx["width"]/2; y=bx["y"]+bx["height"]/2
        pg.mouse.move(x,y); pg.mouse.down(); 
        for k in range(1,9): pg.mouse.move(x+dx*k/8,y+dy*k/8)
        pg.mouse.up(); pg.wait_for_timeout(500)
    for (dx,dy,what) in ((150,0,"hard"),(0,-150,"soft"),(0,150,"sdrop"),(-150,0,"drop")):
        cur=S()["queue"][S()["pos"]]; before=S()["items"][cur]
        swipe(dx,dy); it=S()["items"][cur]
        ok_={"hard":it["status"]=="hard","soft":it["soft"]==before["soft"]+1,"sdrop":it.get("sdrop",0)==before.get("sdrop",0)+1,"drop":it["status"]=="dropped"}[what]
        check(ok_, f"swipe {'right' if dx>0 else 'left' if dx<0 else 'up' if dy<0 else 'down'} = {what}")
    # ---- New round
    old=S()["queue"]; rn=S()["roundNo"]
    pg.click("#nav [data-v=play]"); pg.wait_for_timeout(300); pg.click("#reroll"); pg.wait_for_timeout(600); s=S()
    check(len(s["queue"])==5 and not set(old)&set(s["queue"]) and s["roundNo"]==rn+1, "New round: 5 fresh songs, none from before")
    check(all(s["items"][x]["status"]=="active" for x in old if x in s["items"] and S()["items"][x]["status"]!="split"), "old round songs are back in the backlog")
    check(calls()[-1]["videoId"]==V(s["queue"][0]), "new round starts playing")
    pg.click("#undo"); pg.wait_for_timeout(400); s=S()
    check(s["queue"]==old and s["roundNo"]==rn, "Undo restores the previous round")
    # ---- list order: by artist / similar
    pg.click("#nav [data-v=lib]"); pg.wait_for_timeout(200); pg.click("[data-lf=active]"); pg.wait_for_timeout(200)
    pg.click("#lord [data-ord=artist]"); pg.wait_for_timeout(200)
    hs=pg.eval_on_selector_all("#llist .gh span:first-child","e=>e.map(x=>x.textContent)")
    check(len(hs)>=2 and len(hs)==len(set(hs)), "By artist: one header per artist "+str(hs[:5]))
    ids=pg.eval_on_selector_all("#llist .row","e=>e.map(x=>x.dataset.id)")
    keys=pg.evaluate("ids=>ids.map(id=>__c.artistKey(__c.S().items[id]))",ids)
    check(all(keys.index(k)==i or keys[i-1]==k for i,k in enumerate(keys)), "By artist: each artist's songs are contiguous")
    # ---- artist matching (v2.13)
    same=[("Daft Punk - One More Time","Label X","Song - Remastered 2011","Daft Punk - Topic"),
          ("Daft Punk - One More Time","Label X","One More Time - Live at Wembley","Daft Punk"),
          ("Beyoncé - Halo","Label X","Beyonce feat. Jay-Z - Crazy in Love","Other"),
          ("The Weeknd - Blinding Lights","Label X","Weeknd x Daft Punk - Starboy","Other"),
          ("Daft Punk - One More Time","Label X","Around the World - Daft Punk","Daft Punk"),
          ("Daft Punk -One More Time","Label X","Daft Punk- Around the World","Label Y"),
          ("Song (Official Video)","Daft Punk","Daft Punk (feat. Pharrell) - Get Lucky","Label Y"),
          ("Song","DaftPunkVEVO","Daft Punk - Get Lucky","Label Y"),
          ('SAILOR MOON RAP | "MOONLIGHT DIVA" 🌙 | OPFuture x 4tune (Anime Club Song)',"OPFuture","„Tagebücher der Apothekerin“ | ANIME SONG | by OPFuture ft. Niname","OPFuture"),
          ("OPFuture - Song","Label X","Song | by OPFuture ft. Niname","Label Y"),
          ("NARUTO SONG | ITACHI UCHIHA by OPFuture ft. GARP","OPFuture","OPFuture - Song","Label X")]
    for t1,c1,t2,c2 in same:
        k=pg.evaluate("a=>a.map(([t,c])=>__c.artistKey({t,c}))",[[t1,c1],[t2,c2]])
        check(k[0]==k[1] and k[0], f"same artist: '{t1}' [{c1}] = '{t2}' [{c2}] → {k}")
    diff=[("Daft Punk - One More Time","Label X","Air - Alone in Kyoto","Label X"),
          ("Jay-Z - 99 Problems","Label X","Jay - Song","Label X"),
          ("Song A","Chan A","Song B","Chan B"),
          ("Daft Punk - One More Time","Daft Punk","Air - Song (feat. Daft Punk)","Daft Punk")]
    for t1,c1,t2,c2 in diff:
        k=pg.evaluate("a=>a.map(([t,c])=>__c.artistKey({t,c}))",[[t1,c1],[t2,c2]])
        check(k[0]!=k[1], f"different artists: '{t1}' [{c1}] ≠ '{t2}' [{c2}] → {k}")
    g=pg.evaluate("""(()=>{const S=__c.S(),E=__c.EMB.map,v=(a)=>{const x=new Float32Array(4);x[a]=1;return x};
      const L=[{id:'a1',t:'Alpha - 1',c:'x'},{id:'b1',t:'Beta - 1',c:'x'},{id:'a2',t:'Alpha - 2',c:'x'},{id:'g1',t:'Gamma - 1',c:'x'},{id:'d1',t:'Delta - 1',c:'x'}];
      E.set('a1',v(0));E.set('b1',v(0));E.set('g1',v(1));E.set('d1',v(2));
      const r=__c.groupList(L,'sim');for(const k of ['a1','b1','g1','d1'])E.delete(k);return r.map(x=>[x.label,x.items.map(i=>i.id)])})()""")
    check(g[0][1]==["a1","a2","b1"] and g[-1][0]=="No close match" and set(g[-1][1])=={"g1","d1"}, "Similar: similar embeddings + same artist cluster, loners last "+str(g))
    pg.click("#lord [data-ord=sim]"); pg.wait_for_timeout(200)
    check(pg.locator("#llist [data-a=embnow]").count()==1, "Similar without embeddings offers to compute them")
    pg.click("#nav [data-v=keeps]"); pg.wait_for_timeout(200); pg.click("[data-kf=keep]"); pg.wait_for_timeout(200)
    check(pg.locator("#kord .on").inner_text()=="Similar", "order choice is shared with Keeps")
    pg.click("#kord [data-ord=date]"); pg.wait_for_timeout(200)
    check(pg.locator("#klist .gh").count()==0, "Newest: no group headers")
    pg.click("#nav [data-v=log]"); pg.wait_for_timeout(200); pg.click("#dord [data-ord=artist]"); pg.wait_for_timeout(200)
    check(pg.locator("#dlog .gh").count()>=1 and pg.locator("#dlog [data-a=restore]").count()>=0, "Drops can be grouped by artist")
    pg.click("#dord [data-ord=date]"); pg.wait_for_timeout(100)
    # ---- split parts keep mix order in the round
    r=pg.evaluate("""(()=>{const S=__c.S(),Q=S.queue.slice(),P=S.pos,mk=(s)=>{const id='ORD00000001@'+s;S.items[id]={id,s,e:s+100,chap:'p'+s,part:1,parts:3,t:'m · p'+s,c:'x',d:100,added:1,plays:0,soft:0,status:'active',src:'split'};return id};
      const a=mk(0),b=mk(100),c=mk(200);S.queue=[c,'x1',a,'x2',b];S.pos=0;__c.orderParts(0);const r1=S.queue.slice();
      S.queue=[c,'x1',b,'x2',a];S.pos=0;__c.orderParts(1);const r2=S.queue.slice();
      for(const id of [a,b,c])delete S.items[id];S.queue=Q;S.pos=P;__c.save();return [r1,r2,[a,b,c]]})()""")
    a_,b_,c_=r[2]
    check(r[0]==[a_,"x1",b_,"x2",c_], "split parts in a round are put in mix order "+str(r[0]))
    check(r[1]==[c_,"x1",a_,"x2",b_], "already played slots are left alone, upcoming parts sorted "+str(r[1]))
    # ---- Play now twice: the first added song isn't pushed out by the second
    pg.click("#nav [data-v=play]"); pg.wait_for_timeout(200)
    pg.evaluate("(()=>{const S=__c.S();for(const id of S.queue)S.items[id].plays=5;__c.save()})()")
    out=[k for k,v in S()["items"].items() if v["status"]=="active" and k not in S()["queue"] and "@" not in k and not k.startswith("vid00000099")][:2]
    pg.evaluate(f"__c.playNow('{out[0]}')"); pg.wait_for_timeout(300)
    pg.evaluate(f"__c.playNow('{out[1]}')"); pg.wait_for_timeout(300); q=S()["queue"]
    check(out[0] in q and out[1] in q and len(q)==5, "second Play now keeps the song added just before")
    # ---- last-play announcement names the soft status
    st=lambda it,de: pg.evaluate("([it,de])=>__c.annStatus(it,de)",[it,de])
    check(st({"soft":0,"sdrop":0},False)=="", "no soft keeps/drops: no extra announcement")
    check("2 soft keeps" in st({"soft":2,"sdrop":1},False) and "keep suggestions" in st({"soft":2,"sdrop":1},False), "soft-kept song: announcement says keep suggestions")
    check("1 soft drop" in st({"soft":0,"sdrop":1},False) and "dropped" in st({"soft":0,"sdrop":1},False), "soft-dropped song: announcement says dropped")
    check("verworfen" in st({"soft":0,"sdrop":2},True), "German announcement text gets German status")
    pg.evaluate("(()=>{const S=__c.S();S.settings.announce=true;for(const it of Object.values(S.items))if(it.status==='active'){it.plays=7;it.soft=0;it.sdrop=1}__c.save()})()")
    pg.click("#next"); pg.wait_for_timeout(600)
    la=pg.evaluate("__c.lastAnn()")
    check(la.startswith("x ") and "1 soft drop" in la, "before the last play the announcement includes the status: "+la)
    # v2.33: skipped before it counted, the final play is announced again when the song comes back
    pg.wait_for_timeout(1500); fin=pg.evaluate("__c.S().queue[__c.S().pos]")
    pg.evaluate("(()=>{const S=__c.S();S.settings.annText='y';const q=S.queue;S.items[q[(S.pos+1)%q.length]].plays=0;__c.save()})()")
    pg.click("#next"); pg.wait_for_timeout(1500); pg.evaluate("(()=>{const S=__c.S();S.settings.annText='z';__c.save()})()")
    pg.click("#prev"); pg.wait_for_timeout(1500)
    la=pg.evaluate("__c.lastAnn()")
    check(pg.evaluate("__c.lastAnn()")!="" and pg.evaluate("__c.S().queue[__c.S().pos]")==fin and pg.evaluate(f"__c.S().items['{fin}'].plays")==7 and la.startswith("z "), "skipped final play is announced again when the song comes back: "+la)
    pg.evaluate("(()=>{const S=__c.S();S.settings.annText='x';__c.save()})()")
    pg.evaluate("(()=>{const S=__c.S();S.settings.announce=false;__c.save()})()"); pg.wait_for_timeout(1500)
    # ---- soft keep / soft drop during the last play, after it was counted (v2.25)
    def last_play(soft=0,sdrop=0):
        q=S()["queue"]; cid=q[(S()["pos"]+1)%len(q)]
        pg.evaluate(f"(()=>{{const S=__c.S();S.settings.announce=true;Object.assign(S.items['{cid}'],{{plays:9,soft:{soft},sdrop:{sdrop},status:'active'}});__c.save()}})()")
        pg.evaluate(f"__c.playNow('{cid}')"); pg.wait_for_timeout(1500)
        la=pg.evaluate("__c.lastAnn()"); pg.evaluate("window.__speed=30"); pg.wait_for_timeout(1300); pg.evaluate("window.__speed=0")
        return cid,la
    cid,la=last_play()
    check(la=="x", "plays 9 of 10, no soft keeps: last-play announcement plays ("+la+")")
    it=S()["items"][cid]; check(it["plays"]==10 and it["status"]=="ignore", "10th play counted: song goes to Undecided ("+it["status"]+")")
    pg.click(".acts [data-a=soft]"); pg.wait_for_timeout(300)
    it=S()["items"][cid]; check(it["soft"]==1 and it["status"]=="keep", "soft keep during that play moves it to Keep suggestions ("+it["status"]+")")
    check(pg.evaluate("__c.S().queue[__c.S().pos]")==cid and calls()[-1]["videoId"]==V(cid), "and the song keeps playing")
    pg.click("#undo"); pg.wait_for_timeout(300); check(S()["items"][cid]["status"]=="ignore" and S()["items"][cid]["soft"]==0, "Undo puts it back to Undecided")
    pg.evaluate("__yt.end()"); pg.wait_for_timeout(400); check(cid not in S()["queue"], "the retired song leaves the round when it ends")
    cid,la=last_play()
    pg.click(".acts [data-a=sdrop]"); pg.wait_for_timeout(400); it=S()["items"][cid]
    check(it["status"]=="dropped" and S()["log"][0]["id"]==cid and S()["log"][0].get("auto"), "soft drop during that play drops it ("+it["status"]+")")
    cid,la=last_play(sdrop=1)
    check(S()["items"][cid]["status"]=="dropped" and S()["log"][0]["id"]==cid, "soft drops only: the 10th play auto-drops it")
    n=len(S()["log"]); pg.click(".acts [data-a=soft]"); pg.wait_for_timeout(300); it=S()["items"][cid]
    check(it["status"]=="keep" and len(S()["log"])==n-1, "soft keep during that play moves it to Keep suggestions and takes it out of Drops")
    pg.click("#undo"); pg.wait_for_timeout(300)
    check(S()["items"][cid]["status"]=="dropped" and len(S()["log"])==n and S()["log"][0]["id"]==cid, "Undo puts the auto-drop back")
    pg.evaluate("(()=>{const S=__c.S();S.settings.announce=false;__c.save()})()")
    # ---- themed artist picks: artist first, weight log2(1 + songs in round)
    themed=pg.evaluate("""(()=>{const S=__c.S(),keep={items:S.items,set:S.settings};
     const mk=(i,a)=>({id:'th'+i,t:a+' - Song '+i,c:'C'+a,plays:0,soft:0,status:'active'});const it={};
     ['A','A','B','C','A','A','B','C','C'].forEach((a,i)=>it['th'+i]=mk(i,a));
     S.items=it;S.settings=Object.assign({},keep.set,{gArt:100,gDesc:0});const art=id=>it[id].t[0],cnt={A:0,B:0,C:0};
     for(let r=0;r<3000;r++)cnt[art(__c.fill(['th0','th1','th2'],1)[3])]++;
     it.th4.status=it.th5.status=it.th6.status='dropped';const fb={A:0,B:0,C:0};
     for(let r=0;r<300;r++)fb[art(__c.fill(['th0','th1','th2'],1)[3])]++;
     S.items=keep.items;S.settings=keep.set;return{cnt,fb}})()""")
    c=themed["cnt"]; share=c["A"]/(c["A"]+c["B"])
    check(c["C"]==0, "themed artist pick only picks artists already in the round")
    check(abs(share-0.613)<0.04, f"artist with 2 round songs is picked log2(3):log2(2) as often as one with 1 ({share:.3f}, expected 0.613)")
    check(themed["fb"]["C"]==300, "no round artist has songs left: falls back to a plain draw")
    # ---- set the artist by hand (v2.15): tap the channel line, type, Enter; empty = automatic
    pg.evaluate("""(()=>{const S=__c.S();S.items.vid00000001.t='der-Todesritter-Jan-Hegenberg';S.items.vid00000001.c='Alexander Aizawa';
     S.items.vid00000002.t='SAUERCROWD GILDENSONG - Jan Hegenberg';S.items.vid00000002.c='Jan Hegenberg';__c.save()})()""")
    auto1=pg.evaluate("__c.artistName(__c.S().items.vid00000001)"); check(auto1!="Jan Hegenberg", "messy title: automatic artist is wrong ("+auto1+")")
    pg.click("#nav [data-v=lib]"); pg.wait_for_timeout(200); pg.click("[data-lf=all]"); pg.wait_for_timeout(200)
    hs=pg.evaluate("[...document.querySelectorAll('#llist [data-art]')].map(e=>e.getBoundingClientRect().height)")
    check(hs and max(hs)<40, "channel line stays a normal text line (v2.16 regression: it picked up the cover's black 16:9 box) "+str(hs[:3]))
    pg.click("#llist [data-id=vid00000001] [data-art]"); pg.wait_for_timeout(100)
    inp=pg.locator("#llist .artin"); check(inp.count()==1 and inp.input_value()==auto1, "tapping the channel line opens a field with the current artist")
    check("Jan Hegenberg" in pg.inner_html("#artList"), "the field suggests existing artists")
    inp.fill("jan hegenberg"); inp.press("Enter"); pg.wait_for_timeout(200)
    it1=S()["items"]["vid00000001"]
    check(it1.get("a")=="jan hegenberg", "override is stored on the song")
    check(pg.evaluate("__c.artistKey(__c.S().items.vid00000001)===__c.artistKey(__c.S().items.vid00000002)"), "override joins the other artist's group key")
    g=pg.evaluate("__c.groupList([__c.S().items.vid00000001,__c.S().items.vid00000002],'artist').map(g=>g.items.length)")
    check(g==[2], "By artist groups both songs together "+str(g))
    check("jan hegenberg" in pg.inner_text("#llist [data-id=vid00000001] [data-art]"), "row shows the hand-set artist")
    pg.evaluate("(()=>{const S=__c.S();S.log.unshift({id:'vid00000001',t:'x',c:'y',at:1,plays:1,soft:0});})()")
    check(pg.evaluate("__c.artistKey(__c.S().log[0])===__c.artistKey(__c.S().items.vid00000002)"), "drop log entries follow the song's override")
    pg.evaluate("(()=>{__c.S().log.shift();__c.save()})()")
    pg.evaluate("__c.setArtist('vid00000002','Jan Hegenberg')")
    check("a" not in S()["items"]["vid00000002"], "typing the automatic artist stores no override")
    pg.click("#llist [data-id=vid00000001] [data-art]"); pg.wait_for_timeout(100)
    pg.locator("#llist .artin").fill(""); pg.locator("#llist .artin").press("Enter"); pg.wait_for_timeout(200)
    check("a" not in S()["items"]["vid00000001"], "clearing the field goes back to automatic")
    pg.click("#llist [data-id=vid00000001] [data-art]"); pg.wait_for_timeout(100)
    pg.locator("#llist .artin").fill("Someone"); pg.locator("#llist .artin").press("Escape"); pg.wait_for_timeout(200)
    check("a" not in S()["items"]["vid00000001"] and pg.locator("#llist .artin").count()==0, "Escape cancels")
    # themed artist pick and duel pairing use artistKey, so they follow the override
    tp=pg.evaluate("""(()=>{const S=__c.S(),keep={items:S.items,set:S.settings};
     const it={r0:{id:'r0',t:'A - x',c:'CA',plays:0,soft:0,status:'active'},p0:{id:'p0',t:'messy-title',c:'Other',plays:0,soft:0,status:'active',a:'A'},p1:{id:'p1',t:'B - y',c:'CB',plays:0,soft:0,status:'active'}};
     S.items=it;S.settings=Object.assign({},keep.set,{gArt:100,gDesc:0});let n=0;for(let r=0;r<200;r++)if(__c.fill(['r0'],1)[1]==='p0')n++;
     S.items=keep.items;S.settings=keep.set;return n})()""")
    check(tp==200, f"themed artist pick follows the override ({tp}/200)")
    check(not errs, "no page errors: "+"; ".join(errs[:3]))
    b.close()
srv.terminate(); print("\nRESULT:","ALL PASSED" if not fails else f"{len(fails)} FAILED")
