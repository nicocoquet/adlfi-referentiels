#!/usr/bin/env python3
"""G16.3 : intégration réelle sur préfixe GitHub Pages simulé et intégrité côté navigateur."""
import argparse
import contextlib
import json
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"g05"))
from test_prototype_navigateur import serve

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--site",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    manifest=json.loads((a.site/"data/territoires-diffusion/manifest.json").read_bytes())
    reg=json.loads((a.site/"data/territoires/registre.json").read_bytes())
    ts={t["key"]:t for t in reg["territories"]};products={p["key"]:"territoires/"+p["file"] for p in reg["products"]}
    bs={(b["version_key"],b["reference_date"]):b for b in reg["bindings"]}
    checked=[];faults=[]
    migrated='id="territoires-link"' in (a.site/"lieux/index.html").read_text(encoding="utf-8")
    # Le témoin historique est assemblé au démarrage du serveur : sa liste
    # de liens doit déjà inclure la page de sonde de la copie isolée.
    probe=a.site/"lieux/g16-probe.html"
    with probe.open("x",encoding="utf-8") as f:
        f.write('<!doctype html><meta charset="utf-8"><script src="../assets/topojson-client-3.1.0.min.js"></script><script src="../assets/territoires-diffusion.js"></script>')
    with tempfile.TemporaryDirectory(prefix="g16-pages-") as tmp:
        # Simuler un site de projet et non un site à la racine du domaine.
        root=Path(tmp);(root/"adlfi-referentiels").symlink_to(a.site.resolve(),target_is_directory=True)
        with serve(root) as origin,sync_playwright() as pw:
            base=origin+"/adlfi-referentiels"
            browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
            def setup(width,height):
                ctx=browser.new_context(viewport={"width":width,"height":height});page=ctx.new_page()
                page.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
                return ctx,page
            for width,height in ((1400,900),(390,844)):
                ctx,page=setup(width,height);errors=[];requests=[];bad=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("request",lambda r:requests.append(urlsplit(r.url).path))
                page.on("response",lambda r:bad.append(r.url) if r.status>=400 and r.url.startswith(base) else None)
                def admin(y,l,reference=None):
                    yy=reference or y
                    n=22 if l=="region" and yy in (2013,2015) else 13 if l=="region" and yy==2016 else 18 if l=="region" else 96 if yy<=2016 else 101
                    label="régionaux" if l=="region" else "départementaux"
                    if reference:
                        page.wait_for_function("s=>document.querySelector('#map-status').textContent.includes(s)",arg="Repère cartographique affiché : limites IGN de "+str(reference),timeout=30000)
                    else:
                        page.wait_for_function("""([y,n,label])=>document.querySelector('#map-title').textContent.endsWith(String(y))&&document.querySelector('#map-status').textContent.includes(n+' contours '+label)""",arg=[y,n,label],timeout=60000)
                def frames():page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
                def year(y):page.locator("#year").evaluate("(el,y)=>{el.value=String(y);el.dispatchEvent(new Event('change',{bubbles:true}))}",y)
                def level(l):page.locator("#level").evaluate("(el,l)=>{el.value=l;el.dispatchEvent(new Event('change',{bubbles:true}))}",l)
                def ready(y,ref=True):
                    date=f"{y}-01-01"
                    active=[v for v in reg["versions"] if v["interval"]["from"]<=date and (not v["interval"]["to_exclusive"] or date<v["interval"]["to_exclusive"])]
                    exact=sum((v["key"],date) in bs for v in active)
                    page.wait_for_function("""([y,n,d])=>{const p=document.querySelector('#territoires-panel');return p.dataset.state==='ready'&&p.dataset.year===String(y)&&p.dataset.active===String(n)&&p.dataset.drawn===String(d)}""",arg=[y,len(active),len(active) if ref else exact],timeout=30000)
                    rows=page.locator("#territoires-list button");assert rows.count()==len(active)
                    for v in active:
                        t=ts[v["territory_key"]];b=bs.get((v["key"],date),v["geometry"]);row=rows.filter(has_text=t["label"])
                        assert row.count()==1 and row.get_attribute("data-geometry-year")==b["reference_date"][:4] and row.get_attribute("data-product")==b["product_key"],(y,v["key"])
                        if ref or (v["key"],date) in bs:
                            m=manifest["mapping"][products[b["product_key"]]]
                            for k in ("topology","metadata"):assert "/adlfi-referentiels/data/territoires-diffusion/"+m[k] in requests,(y,k)
                    assert rows.locator(".is-reference").count()==len(active)-exact
                    frames()
                page.goto(base+"/lieux/?annee=2026",wait_until="domcontentloaded",timeout=60000);admin(2026,"region")
                assert not page.locator("#territoires-toggle").is_checked()
                assert not any("/data/territoires/" in x for x in requests)
                assert not any("/territoires-diffusion/"+manifest["mapping"]["territoires/commissions-outre-mer-reference-2026.geojson"][k] in x for x in requests for k in ("topology","metadata"))
                page.locator("#territoires-toggle").check();ready(2026)
                level("departement");admin(2026,"departement")
                year(2021);admin(2021,"departement");ready(2021)
                before=len(requests);year(2022);admin(2022,"departement");ready(2022)
                new=requests[before:]
                assert not any("/territoires-diffusion/topologies/" in x for x in new),new
                assert sum("/territoires-diffusion/metadata/" in x for x in new)==1,new
                for y in manifest["years"]:
                    year(y);admin(y,"departement");ready(y)
                    level("region");admin(y,"region");ready(y)
                    rows=page.locator("#territoires-list button");row=rows.first
                    if row.get_attribute("aria-pressed")!="true":row.click()
                    key=row.get_attribute("data-version")
                    assert page.locator("#territoires-panel").get_attribute("data-selected")==key
                    v=next(v for v in reg["versions"] if v["key"]==key)
                    link=page.locator("#territoires-detail .territoires-organisme-link")
                    assert link.get_attribute("href")=="../organismes/#"+ts[v["territory_key"]]["authority_id"]
                    page.locator("#reference").uncheck();ready(y,False)
                    assert rows.locator(".is-hidden").count()==rows.locator(".is-reference").count()
                    page.locator("#reference").check();ready(y)
                    assert page.locator("#territoires-list").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
                    if y in (2013,2017,2026):
                        page.wait_for_function("""()=>{const c=document.querySelector('#territoires-map-pane canvas');if(!c||!c.width||!c.height)return false;const a=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<a.length;i+=4)if(a[i]&&++n>100)return true;return false}""",timeout=30000)
                        page.screenshot(path=str(a.output/f"g16-{width}-{y}.png"),full_page=True)
                    checked.append({"year":y,"viewport":width})
                    level("departement");admin(y,"departement")
                for y in (2012,2014):
                    year(y);admin(y,"departement",reference=2015);ready(y)
                # Requête hors périmètre : aucun détournement des fonds communaux ni des index.
                assert page.evaluate("""()=>!AdlfiTerritoiresDiffusion.handles('../data/lieux-historique/index.json')&&!AdlfiTerritoiresDiffusion.handles('../data/lieux-chronologie/contours-2026-01.geojson')&&!AdlfiTerritoiresDiffusion.handles('https://example.org/data/lieux-historique/regions-2026.geojson')""")
                assert not any(x.endswith(".geojson") and any(x.endswith("/"+r) for r in manifest["mapping"]) for x in requests)
                assert not errors,errors;assert not bad,bad
                ctx.close()
            # Tester le lecteur réel sur une page minimale du même site : aucune
            # navigation cartographique ne peut précharger la ressource testée.
            rel="lieux-historique/regions-2026.geojson";m=manifest["mapping"][rel]
            for fault,pattern,expected in (("manifest","**/territoires-diffusion/manifest.json*","Empreinte"),("topology","**/territoires-diffusion/"+m["topology"],"Taille"),("metadata","**/territoires-diffusion/"+m["metadata"],"Taille"),("network","**/territoires-diffusion/"+m["topology"],"indisponible")):
                ctx,page=setup(1400,900)
                page.goto(base+"/lieux/g16-probe.html")
                def corrupt(route):
                    if fault=="network":route.fulfill(status=503,body="indisponible");return
                    response=route.fetch();route.fulfill(response=response,body=response.body()+b" ")
                page.route(pattern,corrupt)
                err=page.evaluate("""async rel=>{try{await AdlfiTerritoiresDiffusion.load('../data/'+rel);return 'ACCEPTE'}catch(e){return e.message}}""",rel)
                assert expected in err,(fault,err)
                page.unroute(pattern,corrupt)
                n=page.evaluate("""async rel=>(await AdlfiTerritoiresDiffusion.load('../data/'+rel)).features.length""",rel)
                assert n==18,(fault,n)
                faults.append({"fault":fault,"rejected":True,"retry_features":n});ctx.close()
            probe.unlink();browser.close()
    report={"status":"RECETTE_G16_3_OK_NON_PUBLIE","checks":checked,"faults":faults,"prefix":"/adlfi-referentiels/","source_geojson_requested":False,"interface":"temoin_historique_pre_56B3" if migrated else "site_soumis","limits":"Chromium local, viewport mobile simulé, tuiles OSM bloquées ; captures à relire."}
    (a.output/"rapport-g16-3.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("G16.3 navigateur",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
