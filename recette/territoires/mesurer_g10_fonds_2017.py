#!/usr/bin/env python3
"""G10.3 : comparer le coût local du rendu 2017 avant et après reconstruction."""
import argparse
import gzip
import json
import statistics
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent/"g05"))
from test_prototype_navigateur import serve

PATHS={"departements":"data/lieux-historique/departements-2017.geojson",
       "regions":"data/lieux-historique/regions-2017.geojson"}
BUDGET={"departements":3_200_000,"regions":1_500_000,"cira":1_050_000}
CIRA={"actuel":"data/territoires/cira-metropole-reference-2015.geojson",
      "g10":"data/territoires/cira-metropole-reference-2017-CANDIDAT.geojson"}
def measure_size(site,variant):
    result={}
    for level,path in {**PATHS,"cira":CIRA[variant]}.items():
        raw=(site/path).read_bytes()
        result[level]={"bytes":len(raw),"gzip_bytes":len(gzip.compress(raw,compresslevel=9,mtime=0))}
        if variant=="g10":
            assert len(raw)<BUDGET[level],(level,len(raw))
    result["total"]={k:sum(v[k] for v in result.values()) for k in ("bytes","gzip_bytes")}
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current",required=True,type=Path)
    parser.add_argument("--candidate",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    a=parser.parse_args()
    assert not a.output.exists()
    sizes={k:measure_size(v,k) for k,v in (("actuel",a.current),("g10",a.candidate))}
    samples=[]
    with serve(a.current) as baseline,serve(a.candidate) as candidate,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
        for width,height in ((1400,900),(390,844)):
            for rep in range(3):
                order=[("actuel",baseline),("g10",candidate)]
                if rep%2:order.reverse()
                for variant,base in order:
                    ctx=browser.new_context(viewport={"width":width,"height":height})
                    page=ctx.new_page()
                    requests=[];errors=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.on("request",lambda r:requests.append(urlsplit(r.url).path))
                    page.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
                    page.goto(base+"/lieux/",wait_until="domcontentloaded",timeout=60000)
                    def status(s):
                        page.wait_for_function("s=>document.querySelector('#map-status').textContent.includes(s)",arg=s,timeout=30000)
                    def frames():
                        page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
                    def elapsed(t):return round((time.perf_counter()-t)*1000,1)
                    status("18 contours régionaux")
                    page.locator("#reference").check()
                    start=time.perf_counter()
                    page.locator("#year").evaluate("(el)=>{el.value='2017';el.dispatchEvent(new Event('change',{bubbles:true}))}")
                    status("édition 2017-06-19");status("18 contours régionaux");frames();reg_ms=elapsed(start)
                    assert "/"+PATHS["regions"] in requests
                    assert page.locator("#map .leaflet-overlay-pane canvas").count()>0
                    start=time.perf_counter()
                    page.locator("#level").evaluate("(el)=>{el.value='departement';el.dispatchEvent(new Event('change',{bubbles:true}))}")
                    status("édition 2017-06-19");status("101 contours départementaux");frames();dep_ms=elapsed(start)
                    assert "/"+PATHS["departements"] in requests
                    start=time.perf_counter()
                    page.locator("#territoires-toggle").check()
                    page.wait_for_function("""()=>{const p=document.querySelector('#territoires-panel');return p.dataset.state==='ready'&&p.dataset.year==='2017'&&p.dataset.active==='7'&&p.dataset.drawn==='7'}""",timeout=30000)
                    frames();cira_ms=elapsed(start)
                    assert "/"+CIRA[variant] in requests
                    assert page.locator("#territoires-list .is-reference").count()==(7 if variant=="actuel" else 1)
                    assert not errors,errors
                    row={"variant":variant,"viewport":width,"rep":rep+1,"region_ms":reg_ms,"departement_ms":dep_ms,"cira_ms":cira_ms}
                    samples.append(row);print("G10 mesure",json.dumps(row),flush=True)
                    ctx.close()
        browser.close()
    medians=[]
    for variant in ("actuel","g10"):
        for width in (1400,390):
            rows=[r for r in samples if r["variant"]==variant and r["viewport"]==width]
            assert len(rows)==3
            medians.append({"variant":variant,"viewport":width,**{k:statistics.median(r[k] for r in rows) for k in ("region_ms","departement_ms","cira_ms")}})
    report={"status":"DIAGNOSTIC_NON_PUBLIABLE","sizes":sizes,"budgets_proposes_octets":BUDGET,
            "samples":samples,"medians_ms":medians,
            "limits":"Chromium headless, deux serveurs locaux identiques, trois répétitions par variante et viewport ; ordre alterné, caches neufs, tuiles OSM bloquées. CIRA actuelles = repère 2015 reconstruit ; CIRA G10 = contours 2017. Gzip simulé, pas débit réseau réel ni appareil mobile physique."}
    a.output.mkdir(parents=True)
    (a.output/"rapport-g10-performances-2017.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("G10 performances",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
