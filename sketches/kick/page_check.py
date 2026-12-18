import os,sys,json
from playwright.sync_api import sync_playwright
url = "file://" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "beat.html")
PLAN="""() => { const B=window.BeatSketch, r={};
  for (const n of [16,32,64]) { const o={bars:n,lean:1,walk:true,drop:true}; let kicks=0,hats=0,bass=0,maxLean=0,homeLean=B.stepPlan(0,o).lean, rots=new Set(), lastKickBar=-1;
    for (let k=0;k<n*16;k++){ const p=B.stepPlan(k,o); if(p.kick){kicks++; lastKickBar=p.bar;} hats+=p.hats.length; bass+=p.bass.length; maxLean=Math.max(maxLean,p.lean);
      if (k%16===0) rots.add(Math.floor(p.bar/(n/16))%16); }
    const first=[],last=[]; for(let k=0;k<16;k++){ first.push(B.stepPlan(k,o).bass.length); last.push(B.stepPlan((n-1)*16+k,o).bass.length); }
    r[n]={kicks,expectKicks:(n-2)*4,hats,expectHats:n*16,bass,expectBass:n*6,maxLean,homeLean,endLean:B.stepPlan(n*16-1,o).lean,rotations:rots.size,lastKickBar,first:first.join(''),last:last.join('')}; }
  const o={bars:32,lean:-1,walk:false,drop:false}; r.early=B.stepPlan(256,o).lean; r.kicksNoDrop=[...Array(512).keys()].filter(k=>B.stepPlan(k,o).kick).length; r.noWalkSame=[0,5,17,31].every(b=>[...Array(16).keys()].every(k=>B.stepPlan(b*16+k,o).bass.length===B.stepPlan(k,o).bass.length));
  return r; }"""
with sync_playwright() as p:
    for name in sys.argv[1:]:
        kw={"args":["--autoplay-policy=no-user-gesture-required"]} if name=="chromium" else {}
        try: b=getattr(p,name).launch(**kw)
        except Exception as e: print(name,"not available:",str(e)[:80]); continue
        page=b.new_page(viewport={"width":390,"height":844}); errs=[]
        page.on("pageerror",lambda e:errs.append(str(e))); page.on("console",lambda m: errs.append(m.text) if m.type=="error" else None)
        page.goto(url); page.wait_for_function("window.BeatSketch")
        if name==sys.argv[1]: print(json.dumps(page.evaluate(PLAN),indent=0))
        page.click("#play"); page.wait_for_timeout(600); page.evaluate("window.BeatSketch.peak()"); peaks=[]
        for i in range(12): page.wait_for_timeout(250); peaks.append(page.evaluate("window.BeatSketch.peak()"))
        st=page.evaluate("window.BeatSketch.state()"); txt=page.inner_text("#read")
        page.fill("#lean","-0.5"); page.dispatch_event("#lean","input"); page.click("#bars button[data-n='16']"); page.wait_for_timeout(2500)
        txt2=page.inner_text("#read"); lab=page.inner_text("#leanV"); page.screenshot(path=os.path.join(os.environ.get("TMPDIR", "/tmp"), "beat-" + name + ".png"))
        page.click("#play"); page.wait_for_timeout(400); st2=page.evaluate("window.BeatSketch.state()")
        print(name,b.version,"| errors:",errs,"| max peak %.3f"%max(peaks),"| state",st,"|",txt,"|",txt2,"|",lab,"| stopped:",not st2["playing"])
        b.close()
