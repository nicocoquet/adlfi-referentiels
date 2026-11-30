#!/usr/bin/env python3
"""G14.3 : comparer le repère 2015 à la nouvelle couverture 2013.
Mesures locales, sans réseau OSM ni simulation de débit mobile.
"""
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

BUDGET={"departements":1_000_000,"regions":500_000,"cira":350_000}
def paths(variant):
    year=2015 if variant=="repere_2015" else 2013
    return {"departements":f"data/lieux-historique/departements-{year}.geojson",
            "regions":f"data/lieux-historique/regions-{year}.geojson",
            "cira":f"data/territoires/cira-metropole-reference-{year}"+("" if year==2015 else "-CANDIDAT")+".geojson"}
def measure_size(site,variant):
    result={}
    for level,path in paths(variant).items():
        raw=(site/path).read_bytes()
        result[level]={"bytes":len(raw),"gzip_bytes":len(gzip.compress(raw,compresslevel=9,mtime=0))}
        if variant=="candidat_2013":assert len(raw)<=BUDGET[level],(level,len(raw))
    result["total"]={k:sum(v[k] for v in result.values()) for k in ("bytes","gzip_bytes")}
    if variant=="candidat_2013":
        raw=(site/"data/lieux-historique/index-geofla-anciens.json").read_bytes()
        result["index_supplementaire"]={"bytes":len(raw),"gzip_bytes":len(gzip.compress(raw,compresslevel=9,mtime=0))}
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--current",required=True,type=Path);p.add_argument("--candidate",required=True,type=Path);p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    assert not a.output.exists()
    sizes={k:measure_size(v,k) for k,v in (("repere_2015",a.current),("candidat_2013",a.candidate))}
    samples=[]
    with serve(a.current) as baseline,serve(a.candidate) as candidate,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
        for width,height in ((1400,900),(390,844)):
            for rep in range(3):
                order=[("repere_2015",baseline),("candidat_2013",candidate)]
                if rep%2:order.reverse()
                for variant,base in order:
                    ctx=browser.new_context(viewport={"width":width,"height":height})
                    page=ctx.new_page();requests=[];errors=[]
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
                    page.locator("#year").evaluate("(el)=>{el.value='2013';el.dispatchEvent(new Event('change',{bubbles:true}))}")
                    status("2013-11-13" if variant=="candidat_2013" else "Repère cartographique affiché : limites IGN de 2015")
                    frames();reg_ms=elapsed(start)
                    assert "/"+paths(variant)["regions"] in requests
                    start=time.perf_counter()
                    page.locator("#level").evaluate("(el)=>{el.value='departement';el.dispatchEvent(new Event('change',{bubbles:true}))}")
                    page.wait_for_function("""()=>document.querySelector('#map-title').textContent.startsWith('Département')""")
                    status("96 contours départementaux" if variant=="candidat_2013" else "Repère cartographique affiché : limites IGN de 2015")
                    page.wait_for_function("p=>performance.getEntriesByName(location.origin+p).some(e=>e.responseEnd>0)||performance.getEntriesByType('resource').some(e=>e.name.startsWith(location.origin+p)&&e.responseEnd>0)",arg="/"+paths(variant)["departements"],timeout=30000)
                    frames();dep_ms=elapsed(start)
                    assert "/"+paths(variant)["departements"] in requests
                    start=time.perf_counter()
                    page.locator("#territoires-toggle").check()
                    page.wait_for_function("""()=>{const p=document.querySelector('#territoires-panel');return p.dataset.state==='ready'&&p.dataset.year==='2013'&&p.dataset.active==='7'&&p.dataset.drawn==='7'}""",timeout=30000)
                    frames();cira_ms=elapsed(start)
                    assert "/"+paths(variant)["cira"] in requests
                    assert page.locator("#territoires-list .is-reference").count()==(7 if variant=="repere_2015" else 1)
                    assert not errors,errors
                    row={"variant":variant,"viewport":width,"rep":rep+1,"region_ms":reg_ms,"departement_ms":dep_ms,"cira_ms":cira_ms}
                    samples.append(row);print("G14 mesure",json.dumps(row),flush=True);ctx.close()
        browser.close()
    medians=[]
    for variant in ("repere_2015","candidat_2013"):
        for width in (1400,390):
            rows=[r for r in samples if r["variant"]==variant and r["viewport"]==width]
            assert len(rows)==3
            medians.append({"variant":variant,"viewport":width,**{k:statistics.median(r[k] for r in rows) for k in ("region_ms","departement_ms","cira_ms")}})
    report={"status":"DIAGNOSTIC_NON_PUBLIABLE","sizes":sizes,"budgets_proposes_octets":BUDGET,"samples":samples,"medians_ms":medians,"limits":"Chromium headless, deux serveurs locaux identiques, trois répétitions par variante et viewport ; ordre alterné, contextes neufs, tuiles OSM bloquées. 2015 est un repère hors millésime et non une ancienne géométrie 2013. Produit OM commun aux variantes exclu des volumes comparés ; index supplémentaire mesuré séparément. Gzip simulé, pas débit réseau réel ni appareil mobile physique."}
    a.output.mkdir(parents=True)
    (a.output/"rapport-g14-performances-2013.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("G14 performances",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
