#!/usr/bin/env python3
"""G15.4 : navigation réelle, parité fonctionnelle et mesures locales Chromium.
Pas de réseau mobile simulé ; les volumes gzip sont traités par G15.3.
"""
import argparse
import contextlib
import json
import statistics
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent/"g05"))
from test_prototype_navigateur import serve

YEARS=[2013,*range(2015,2027)]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",type=Path,required=True);p.add_argument("--sites",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    assert not a.output.exists();a.output.mkdir(parents=True)
    roots={"geojson":a.source/"docs","collection":a.sites/"collection","millesime":a.sites/"millesime","partage":a.sites/"partage"}
    registry=json.loads((roots["geojson"]/"data/territoires/registre.json").read_bytes())
    ts={t["key"]:t for t in registry["territories"]};bs={(b["version_key"],b["reference_date"]):b for b in registry["bindings"]}
    variants=list(roots);samples=[];functional={};captures=a.output/"captures";captures.mkdir()
    with contextlib.ExitStack() as stack,sync_playwright() as pw:
        bases={k:stack.enter_context(serve(v)) for k,v in roots.items()}
        browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
        for width,height in ((1400,900),(390,844)):
            for rep in range(3):
                order=variants[rep:]+variants[:rep]
                for variant in order:
                    ctx=browser.new_context(viewport={"width":width,"height":height})
                    page=ctx.new_page();errors=[];bad=[];requests=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.on("response",lambda r:bad.append(r.url) if r.status>=400 and urlsplit(r.url).netloc==urlsplit(bases[variant]).netloc else None)
                    page.on("request",lambda r:requests.append(urlsplit(r.url).path))
                    page.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
                    def frames():page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
                    def admin(y,l):
                        n=22 if l=="region" and y in (2013,2015) else 13 if l=="region" and y==2016 else 18 if l=="region" else 96 if y<=2016 else 101
                        label="régionaux" if l=="region" else "départementaux"
                        page.wait_for_function("""([y,n,label])=>document.querySelector('#map-title').textContent.endsWith(String(y))&&document.querySelector('#map-status').textContent.includes(n+' contours '+label)""",arg=[y,n,label],timeout=60000)
                        frames()
                    def ready(y,ref=True):
                        date=f"{y}-01-01"
                        active=[v for v in registry["versions"] if v["interval"]["from"]<=date and (not v["interval"]["to_exclusive"] or date<v["interval"]["to_exclusive"])]
                        exact=sum((v["key"],date) in bs for v in active)
                        page.wait_for_function("""([y,n,d])=>{const p=document.querySelector('#territoires-panel');return p.dataset.state==='ready'&&p.dataset.year===String(y)&&p.dataset.active===String(n)&&p.dataset.drawn===String(d)}""",arg=[y,len(active),len(active) if ref else exact],timeout=30000)
                        rows=page.locator("#territoires-list button")
                        assert rows.count()==len(active)
                        for v in active:
                            t=ts[v["territory_key"]];b=bs.get((v["key"],date),v["geometry"]);row=rows.filter(has_text=t["label"])
                            assert row.count()==1 and row.get_attribute("data-geometry-year")==b["reference_date"][:4] and row.get_attribute("data-product")==b["product_key"]
                        assert rows.locator(".is-reference").count()==len(active)-exact
                        frames()
                    def painted():
                        page.wait_for_function("""()=>{const c=document.querySelector('#territoires-map-pane canvas');if(!c||!c.width||!c.height)return false;const a=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<a.length;i+=4)if(a[i]&&++n>100)return true;return false}""",timeout=30000)
                    def year(y):page.locator("#year").evaluate("(el,y)=>{el.value=String(y);el.dispatchEvent(new Event('change',{bubbles:true}))}",y)
                    def level(l):page.locator("#level").evaluate("(el,l)=>{el.value=l;el.dispatchEvent(new Event('change',{bubbles:true}))}",l)
                    def elapsed(t):return round((time.perf_counter()-t)*1000,1)
                    t=time.perf_counter();page.goto(bases[variant]+"/lieux/?annee=2026",wait_until="domcontentloaded",timeout=60000);admin(2026,"region");initial=elapsed(t)
                    assert not page.locator("#territoires-toggle").is_checked()
                    assert not any("/data/territoires/" in x for x in requests)
                    t=time.perf_counter();level("departement");admin(2026,"departement");dep=elapsed(t)
                    t=time.perf_counter();page.locator("#territoires-toggle").check();ready(2026);painted();comm=elapsed(t)
                    t=time.perf_counter();year(2021);admin(2021,"departement");ready(2021);painted();y21=elapsed(t)
                    before22=len(requests)
                    t=time.perf_counter();year(2022);admin(2022,"departement");ready(2022);painted();y22=elapsed(t)
                    if variant=="partage":
                        new22=requests[before22:]
                        assert not any("/g15-topologies/topologies/" in x for x in new22),new22
                        assert sum("/g15-topologies/metadata/" in x for x in new22)==1,new22
                    t=time.perf_counter();year(2021);admin(2021,"departement");ready(2021);painted();back=elapsed(t)
                    sample={"variant":variant,"viewport":width,"rep":rep+1,"initial_ms":initial,"department_ms":dep,"commission_ms":comm,"to_2021_ms":y21,"to_2022_ms":y22,"return_2021_ms":back}
                    samples.append(sample);print("G15 navigateur mesure",json.dumps(sample),flush=True)
                    if rep==0:
                        checks=[]
                        for y in YEARS:
                            year(y);admin(y,"departement");ready(y);painted()
                            level("region");admin(y,"region");ready(y)
                            panel=page.locator("#territoires-panel");rows=page.locator("#territoires-list button")
                            row=rows.first
                            key=row.get_attribute("data-version")
                            # La sélection est conservée entre millésimes lorsque
                            # la version réglementaire reste active. Un second clic
                            # sur la même ligne ferme la fiche : ne pas la fermer ici.
                            if row.get_attribute("aria-pressed")!="true":row.click()
                            assert panel.get_attribute("data-selected")==key,(variant,width,y,key)
                            detail=page.locator("#territoires-detail")
                            v=next(v for v in registry["versions"] if v["key"]==key)
                            expected="../organismes/#"+ts[v["territory_key"]]["authority_id"]
                            link=detail.locator(".territoires-organisme-link")
                            assert link.count()==1 and link.get_attribute("href")==expected,(variant,width,y,key,detail.inner_text())
                            page.locator("#reference").uncheck();ready(y,False)
                            assert rows.locator(".is-hidden").count()==rows.locator(".is-reference").count()
                            page.locator("#reference").check();ready(y)
                            assert page.locator("#territoires-list").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
                            checks.append({"year":y,"status":page.locator("#map-status").inner_text(),"commission_status":page.locator("#territoires-status").inner_text(),"rows":[r.inner_text() for r in rows.all()]})
                            if y in (2013,2017,2026):page.screenshot(path=str(captures/f"{variant}-{width}-{y}.png"),full_page=True)
                            level("departement");admin(y,"departement")
                        functional[(variant,width)]=checks
                    if variant!="geojson":
                        assert not any(x.endswith(".geojson") and ("/lieux-historique/regions-" in x or "/lieux-historique/departements-" in x or "/data/territoires/" in x) for x in requests)
                        if variant=="partage":
                            assert any("/g15-topologies/topologies/" in x for x in requests)
                            assert any("/g15-topologies/metadata/" in x for x in requests)
                        else:assert any(x.endswith(".topojson") for x in requests)
                    assert not errors,errors;assert not bad,bad
                    ctx.close()
        browser.close()
    for width in (1400,390):
        for variant in ("collection","millesime","partage"):assert functional[(variant,width)]==functional[("geojson",width)],(variant,width)
    medians=[]
    for variant in variants:
        for width in (1400,390):
            rows=[r for r in samples if r["variant"]==variant and r["viewport"]==width];assert len(rows)==3
            medians.append({"variant":variant,"viewport":width,**{k:statistics.median(r[k] for r in rows) for k in rows[0] if k.endswith("_ms")}})
    report={"status":"RECETTE_NON_PUBLIABLE_OK","samples":samples,"medians_ms":medians,"functional_year_checks":sum(map(len,functional.values())),"limits":"Chromium headless, serveurs HTTP locaux sans gzip, tuiles OSM bloquées, trois répétitions par variante et viewport ; ordre alterné et contextes neufs. Premier affichage inclut les ressources communes du site ; transitions mesurent rendu et contrôles UI. Pas de débit réseau réel ni appareil physique."}
    (a.output/"rapport-g15-navigateur.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("G15 navigateur",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
