#!/usr/bin/env python3
"""G08.1 : diagnostic comparatif de poids et rendu réel 2015, hors publication."""
import argparse
import gzip
import hashlib
import itertools
import json
import statistics
import sys
import time
from pathlib import Path
from shapely import coverage_is_valid, normalize, orient_polygons, union_all
from shapely.geometry import shape, mapping
from playwright.sync_api import sync_playwright
from preparer_compatibilite_g04 import ROOT, by_code, require, valid
sys.path.insert(0,str(Path(__file__).resolve().parent/"g05"))
from test_prototype_navigateur import serve

YEARSRC=ROOT/"docs/data/lieux-historique"
CIRA=ROOT/"docs/data/territoires/cira-metropole-reference-2015.geojson"
RECIPE=ROOT/"recette/territoires"
VARIANTS=("actuel","full","7","6","5")
LEVELS={"region":("regions",22,"régionaux"),"departement":("departements",96,"départementaux")}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def serial(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def coordinates(g):
    if g["type"]=="Polygon":return sum(len(r) for r in g["coordinates"])
    if g["type"]=="MultiPolygon":return sum(len(r) for p in g["coordinates"] for r in p)
    raise ValueError(g["type"])

def size(data):
    d=json.loads(data)
    return {"bytes":len(data),"gzip_bytes":len(gzip.compress(data,compresslevel=9,mtime=0)),
            "vertices":sum(coordinates(f["geometry"]) for f in d["features"]),"sha256":sha(data)}

def prepare(folder):
    audited=json.loads((RECIPE/"rapport-g04-audit-compatibilite.json").read_text())["compatibility"]["report"]
    expected={str(v["digits"]) if v["digits"] is not None else "full":v for v in audited["variants"]}
    registry=json.loads((ROOT/"docs/data/territoires/registre.json").read_text())
    cira_versions={v["key"]:v for v in registry["versions"] if v["territory_key"].startswith("cira-") and not v["territory_key"].endswith("-outre-mer")}
    require(len(cira_versions)==6,"Six CIRA métropolitaines")
    old_cira=json.loads(CIRA.read_bytes())
    original={l:(YEARSRC/f"{l}-2015.geojson").read_bytes() for l in ("regions","departements")}
    files={};stats={}
    for variant in VARIANTS:
        paths={}
        for l in ("regions","departements"):
            raw=original[l] if variant=="actuel" else (folder/f"{l}-2015-{variant}.geojson").read_bytes()
            if variant!="actuel":
                require(sha(raw)==expected[variant][l]["sha256"],f"Empreinte G04 {variant}/{l}")
            paths[f"/data/lieux-historique/{l}-2015.geojson"]=raw
        if variant=="actuel":
            cr=CIRA.read_bytes()
            diff=None
        else:
            ds={k:shape(f["geometry"]) for k,f in by_code(json.loads(paths["/data/lieux-historique/departements-2015.geojson"])).items()}
            rs={k:shape(f["geometry"]) for k,f in by_code(json.loads(paths["/data/lieux-historique/regions-2015.geojson"])).items()}
            require(len(ds)==96 and len(rs)==22,"Cardinalités")
            c=json.loads(CIRA.read_bytes()); gs={}
            for f in c["features"]:
                v=cira_versions[f["properties"]["version_key"]]
                codes=sorted(m["code"] for m in v["members"])
                g=orient_polygons(normalize(union_all([rs[k] for k in codes])))
                gs[v["key"]]=g
                f["geometry"]=mapping(g)
            for geoms in (ds,rs,gs):
                require(valid(list(geoms.values())) and coverage_is_valid(list(geoms.values())),"Couverture")
                require(all(g.intersection(h).area==0 for g,h in itertools.combinations(geoms.values(),2)),"Recouvrement")
            diff=union_all(list(ds.values())).symmetric_difference(union_all(list(gs.values()))).area
            require(diff<=1e-10,"Concordance départements/CIRA")
            c["provenance"]["status"]="RECETTE_G08_NON_PUBLIABLE"
            c["provenance"]["precision_candidate"]=variant
            cr=serial(c)
        paths["/data/territoires/cira-metropole-reference-2015.geojson"]=cr
        files[variant]=paths
        stats[variant]={"files":{k:size(v) for k,v in paths.items()},"coverage_difference_deg2":diff}
    return files,stats

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--variants",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    a.output.mkdir(parents=True)
    files,stats=prepare(a.variants)
    rows=[]
    with serve(ROOT/"docs") as base,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
        for viewport in ({"width":1400,"height":900},{"width":390,"height":844}):
            for rep in range(2):
                order=VARIANTS if rep==0 else tuple(reversed(VARIANTS))
                for variant in order:
                    ctx=browser.new_context(viewport=viewport)
                    page=ctx.new_page()
                    errors=[]; seen=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
                    def serve_variant(route):
                        key=route.request.url.split(base,1)[-1].split("?",1)[0]
                        if key in files[variant]:
                            seen.append(key)
                            route.fulfill(status=200,content_type="application/geo+json",body=files[variant][key])
                        else:route.continue_()
                    page.route(base+"/data/**",serve_variant)
                    page.goto(base+"/lieux/",wait_until="domcontentloaded",timeout=60000)
                    page.wait_for_function("document.querySelector('#map-status').textContent.includes('18 contours régionaux')",timeout=60000)
                    def frames():
                        page.evaluate("() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
                    def measure(level):
                        name,count,label=LEVELS[level]
                        start=time.perf_counter()
                        if level=="region":
                            page.locator("#year").evaluate("(el)=>{el.value='2015';el.dispatchEvent(new Event('change',{bubbles:true}))}")
                        else:
                            page.locator("#level").evaluate("(el)=>{el.value='departement';el.dispatchEvent(new Event('change',{bubbles:true}))}")
                        page.wait_for_function("s=>document.querySelector('#map-status').textContent.includes(s)",arg=f"{count} contours {label}",timeout=30000)
                        frames()
                        require(f"/data/lieux-historique/{name}-2015.geojson" in seen,"Fond candidat non chargé")
                        require(page.locator("#map .leaflet-overlay-pane canvas").count()>0,"Canvas administratif absent")
                        return round((time.perf_counter()-start)*1000,1)
                    reg_ms=measure("region")
                    dep_ms=measure("departement")
                    start=time.perf_counter()
                    page.locator("#territoires-toggle").check()
                    page.wait_for_function("""()=>{const p=document.querySelector('#territoires-panel');return p.dataset.state==='ready'&&p.dataset.year==='2015'&&p.dataset.active==='7'&&p.dataset.drawn==='7'}""",timeout=30000)
                    frames()
                    cira_ms=round((time.perf_counter()-start)*1000,1)
                    require("/data/territoires/cira-metropole-reference-2015.geojson" in seen,"CIRA non chargées")
                    require(page.locator("#territoires-map-pane canvas").count()==1,"Canvas CIRA absent")
                    page.locator("#territoires-list button").filter(has_text="CIRA Ouest").click()
                    require("ORG-0762" in page.locator("#territoires-detail").inner_text(),"Fiche CIRA")
                    require(not errors,str(errors))
                    if rep==0:
                        page.screenshot(path=str(a.output/f"{variant}-{viewport['width']}.png"),full_page=True)
                    rows.append({"variant":variant,"viewport":viewport["width"],"rep":rep+1,
                                 "region_ms":reg_ms,"departement_ms":dep_ms,"cira_ms":cira_ms})
                    print("G08 mesure",json.dumps(rows[-1]),flush=True)
                    ctx.close()
        browser.close()
    summaries=[]
    for variant in VARIANTS:
        for width in (1400,390):
            samples=[r for r in rows if r["variant"]==variant and r["viewport"]==width]
            summaries.append({"variant":variant,"viewport":width,
                **{k:statistics.median(r[k] for r in samples) for k in ("region_ms","departement_ms","cira_ms")}})
    report={"status":"DIAGNOSTIC_NON_PUBLIABLE","sizes":stats,"samples":rows,"medians_ms":summaries,
            "limits":"Deux répétitions, Chromium headless, requêtes locales interceptées, tuiles OSM bloquées ; mesures indicatives hors réseau réel ; aucun seuil de performance modifié."}
    (a.output/"rapport-g08-2015.json").write_bytes(serial(report))
    print("G08 rapport",json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main()
