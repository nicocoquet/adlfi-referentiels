#!/usr/bin/env python3
"""Recette navigateur spécifique G07 : sélection temporelle et chargement à la demande."""
import argparse
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent/"g05"))
from test_prototype_navigateur import serve
from controle_requetes_diffusion import product_requested, no_original_requests

YEARS={2018,2019,2021,2022,2023,2024,2025}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--site",type=Path,required=True)
    parser.add_argument("--captures",type=Path,required=True)
    parser.add_argument("--public",action="store_true")
    a=parser.parse_args()
    a.captures.mkdir(parents=True,exist_ok=True)
    with serve(a.site) as base,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1400,"height":900})
        errors=[]; requests=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:requests.append(r.url))
        page.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
        page.goto(base+"/lieux/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_function("document.querySelector('#map-status').textContent.includes('18 contours régionaux')",timeout=60000)
        assert not any("/data/territoires/" in r for r in requests)
        panel=page.locator("#territoires-panel")
        rows=page.locator("#territoires-list button")
        def ready(y,n,d):
            page.wait_for_function("""([y,n,d])=>{const p=document.querySelector('#territoires-panel');return p.dataset.state==='ready'&&p.dataset.year===String(y)&&p.dataset.active===String(n)&&p.dataset.drawn===String(d)}""",arg=[y,n,d],timeout=30000)
        def year(y):
            page.locator("#year").evaluate("(el,y)=>{el.value=String(y);el.dispatchEvent(new Event('change',{bubbles:true}))}",y)
        page.locator("#territoires-toggle").check();ready(2026,6,6)
        assert not any(product_requested(a.site,requests,f"ctra-metropole-reference-{y}.geojson",f"ctra-metropole-{y}-CANDIDAT.geojson") for y in YEARS)
        page.locator("#reference").uncheck();ready(2026,6,6)
        selected=rows.filter(has_text="CTRA Ouest")
        selected.click()
        for y in [2018,2019,2021,2022,2023,2024,2025]:
            year(y);ready(y,6,5)
            assert rows.locator(".is-reference").count()==1
            assert rows.locator(".is-hidden").count()==1
            assert rows.filter(has_text="CTRA Outre-mer").get_attribute("data-geometry-year")=="2026"
            for row in rows.all():
                if "Outre-mer" not in row.inner_text():
                    assert row.get_attribute("data-geometry-year")==str(y)
                    assert row.get_attribute("data-product")==f"g07-ctra-{y}"
            assert f"Contour de référence : {y}" in page.locator("#territoires-detail").inner_text()
            assert panel.get_attribute("data-selected")=="ctra-ouest-v1"
            filename=f"ctra-metropole-reference-{y}.geojson" if a.public else f"ctra-metropole-{y}-CANDIDAT.geojson"
            assert product_requested(a.site,requests,filename)
            assert no_original_requests(a.site,requests)
        page.screenshot(path=str(a.captures/"g07-2025-sans-reperes.png"),full_page=True)
        page.locator("#reference").check();ready(2025,6,6)
        assert rows.locator(".is-reference").count()==1
        year(2020);ready(2020,6,6)
        assert rows.locator(".is-reference").count()==1
        assert rows.filter(has_text="CTRA Outre-mer").get_attribute("data-geometry-year")=="2026"
        assert all(r.get_attribute("data-geometry-year")=="2020" and r.get_attribute("data-product")=="g11-ctra-2020" for r in rows.all() if "Outre-mer" not in r.inner_text())
        page.locator("#reference").uncheck();ready(2020,6,5)
        assert page.locator("#territoires-map-pane canvas").count()==1
        year(2015);ready(2015,7,6)
        year(2017);ready(2017,7,6)
        year(1994);ready(1994,0,0)
        year(2026);ready(2026,6,6)
        assert rows.locator(".is-reference").count()==0
        page.locator("#territoires-toggle").uncheck()
        assert panel.is_hidden()
        page.goto(base+"/lieux/?annee=2022&ressort=ORG-0768",wait_until="domcontentloaded",timeout=60000)
        ready(2022,6,6)
        assert page.locator("#year").input_value()=="2022"
        assert panel.get_attribute("data-selected")=="ctra-ouest-v1"
        assert page.locator("#territoires-toggle").is_checked()
        assert "ORG-0768" in page.locator("#territoires-detail").inner_text()
        assert page.locator("#territoires-detail .territoires-organisme-link").get_attribute("href")=="../organismes/#ORG-0768"
        assert "Contour de référence : 2022" in page.locator("#territoires-detail").inner_text()
        page.set_viewport_size({"width":390,"height":844})
        assert page.locator("#territoires-list").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        page.screenshot(path=str(a.captures/"g07-mobile-2022.png"),full_page=True)
        assert not errors,errors
        print("G07 Chromium OK : sept millésimes, références, sélection, liens, mobile")
        browser.close()

if __name__=="__main__":main()
