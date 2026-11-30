#!/usr/bin/env python3
"""G12.2 : recette navigateur générale sur les douze millésimes publics."""
import argparse
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent/"g05"))
from test_prototype_navigateur import serve
from controle_requetes_diffusion import product_requested, no_original_requests

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--site",type=Path,required=True);p.add_argument("--captures",type=Path,required=True);a=p.parse_args()
    require= lambda ok,msg: None if ok else (_ for _ in ()).throw(AssertionError(msg))
    a.captures.mkdir(parents=True,exist_ok=True)
    registry=json.loads((a.site/"data/territoires/registre.json").read_bytes())
    ts={t["key"]:t for t in registry["territories"]}
    bs={(b["version_key"],b["reference_date"]):b for b in registry["bindings"]}
    products={p["key"]:p for p in registry["products"]}
    report=[]
    with serve(a.site) as base,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
        for width,height in ((1400,900),(390,844)):
            ctx=browser.new_context(viewport={"width":width,"height":height})
            page=ctx.new_page();errors=[];requests=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:requests.append(r.url))
            page.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
            def ready(y,n,d):
                page.wait_for_function("""([y,n,d])=>{const p=document.querySelector('#territoires-panel');return p.dataset.state==='ready'&&p.dataset.year===String(y)&&p.dataset.active===String(n)&&p.dataset.drawn===String(d)}""",arg=[y,n,d],timeout=30000)
            def admin(y,level,n):
                label="régionaux" if level=="region" else "départementaux"
                page.wait_for_function("""([y,n,label])=>document.querySelector('#map-title').textContent.endsWith(String(y))&&document.querySelector('#map-status').textContent.includes(n+' contours '+label)""",arg=[y,n,label],timeout=60000)
                page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
            def painted():
                page.wait_for_function("""()=>{const c=document.querySelector('#territoires-map-pane canvas');if(!c||!c.width||!c.height)return false;const a=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<a.length;i+=4)if(a[i]&&++n>100)return true;return false}""",timeout=30000)
            panel=page.locator("#territoires-panel");rows=page.locator("#territoires-list button")
            for y in range(2015,2027):
                requests.clear()
                page.goto(base+f"/lieux/?annee={y}",wait_until="domcontentloaded",timeout=60000)
                nr=22 if y==2015 else 13 if y==2016 else 18;nd=96 if y<=2016 else 101
                admin(y,"region",nr)
                require(not any("/data/territoires/" in u for u in requests),"Chargement non différé")
                require(not page.locator("#territoires-toggle").is_checked() and panel.is_hidden(),"État initial")
                date=f"{y}-01-01"
                active=[v for v in registry["versions"] if v["interval"]["from"]<=date and (not v["interval"]["to_exclusive"] or date<v["interval"]["to_exclusive"])]
                exact=sum((v["key"],date) in bs for v in active)
                page.locator("#reference").check()
                page.locator("#territoires-toggle").check();ready(y,len(active),len(active))
                require(rows.count()==len(active),"Effectif des ressorts")
                for v in active:
                    t=ts[v["territory_key"]];b=bs.get((v["key"],date),v["geometry"])
                    row=rows.filter(has_text=t["label"])
                    require(row.count()==1,"Libellé "+v["key"])
                    require(row.get_attribute("data-geometry-year")==b["reference_date"][:4] and row.get_attribute("data-product")==b["product_key"],"Association "+v["key"])
                    require(product_requested(a.site,requests,products[b["product_key"]]["file"]),"Produit "+v["key"])
                    require(no_original_requests(a.site,requests),"Repli GeoJSON interdit")
                    row.click()
                    detail=page.locator("#territoires-detail")
                    require(t["authority_id"] in detail.inner_text(),"Identifiant "+v["key"])
                    require(detail.locator(".territoires-organisme-link").get_attribute("href")=="../organismes/#"+t["authority_id"],"Lien "+v["key"])
                    require("édition "+b["geometry_edition"] in detail.inner_text(),"Édition "+v["key"])
                page.locator("#reference").uncheck();ready(y,len(active),exact)
                require(rows.locator(".is-reference").count()==len(active)-exact and rows.locator(".is-hidden").count()==len(active)-exact,"Repères")
                page.locator("#level-tool").evaluate("el=>el.open=true");page.locator("#level").select_option("departement")
                admin(y,"departement",nd);ready(y,len(active),exact);painted()
                require(page.locator("#territoires-list").evaluate("el=>el.scrollWidth<=el.clientWidth+1"),"Débordement liste")
                if width==1400 or y in (2015,2017,2018,2020,2026):
                    page.screenshot(path=str(a.captures/f"g12-{width}-{y}.png"),full_page=True)
                page.locator("#territoires-toggle").uncheck()
                require(panel.is_hidden() and page.locator("#territoires-map-pane canvas").count()==0,"Désactivation couche")
                report.append({"year":y,"viewport":width,"regions":nr,"departements":nd,"active":len(active),"exact":exact})
                print("G12 Chromium",json.dumps(report[-1]),flush=True)
            require(not errors,repr(errors));ctx.close()
        browser.close()
    (a.captures/"rapport-g12-navigation.json").write_text(json.dumps({"status":"RECETTE_NAVIGATEUR_OK","sessions":report,"limits":"Chromium headless, tuiles OSM bloquées, viewport mobile simulé ; captures à relire visuellement."},ensure_ascii=False,indent=2)+"\n")
    print("G12 Chromium OK : 24 sessions, douze millésimes, deux viewports ; liens, fonds et repères.")
if __name__=="__main__":main()
