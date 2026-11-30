#!/usr/bin/env python3
"""G11.3 : cinq CTRA 2020, voisinage annuel, navigation et non-régression."""
import argparse
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent/"g05"))
from test_prototype_navigateur import serve
from controle_requetes_diffusion import product_requested, no_original_requests

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--site",type=Path,required=True)
    p.add_argument("--captures",type=Path,required=True)
    a=p.parse_args()
    a.captures.mkdir(parents=True,exist_ok=True)
    with serve(a.site) as base,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1400,"height":900})
        errors=[];requests=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:requests.append(r.url))
        page.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
        panel=page.locator("#territoires-panel")
        rows=page.locator("#territoires-list button")
        def ready(y,n,d):
            page.wait_for_function("""([y,n,d])=>{const p=document.querySelector('#territoires-panel');return p.dataset.state==='ready'&&p.dataset.year===String(y)&&p.dataset.active===String(n)&&p.dataset.drawn===String(d)}""",arg=[y,n,d],timeout=30000)
        def year(y):
            page.locator("#year").evaluate("(el,y)=>{el.value=String(y);el.dispatchEvent(new Event('change',{bubbles:true}))}",y)
        def status(s):
            page.wait_for_function("s=>document.querySelector('#map-status').textContent.includes(s)",arg=s,timeout=30000)
        page.goto(base+"/lieux/?annee=2020",wait_until="domcontentloaded",timeout=60000)
        status("18 contours régionaux");status("édition 2020-11-20")
        assert not any("/data/territoires/" in r for r in requests)
        page.locator("#territoires-toggle").check();ready(2020,6,6)
        page.locator("#reference").uncheck();ready(2020,6,5)
        assert rows.locator(".is-reference").count()==1
        assert rows.locator(".is-hidden").count()==1
        assert rows.filter(has_text="CTRA Outre-mer").get_attribute("data-geometry-year")=="2026"
        for row in rows.all():
            if "Outre-mer" not in row.inner_text():
                assert row.get_attribute("data-geometry-year")=="2020"
                assert row.get_attribute("data-product")=="g11-ctra-2020"
        assert product_requested(a.site,requests,"ctra-metropole-reference-2020-CANDIDAT.geojson","ctra-metropole-reference-2020.geojson")
        assert no_original_requests(a.site,requests)
        assert all("CTRA" in row.inner_text() for row in rows.all())
        rows.filter(has_text="CTRA Sud-Est").click()
        detail=page.locator("#territoires-detail")
        assert "Corse" in detail.inner_text()
        assert "Occitanie" not in detail.inner_text()
        assert "Contour de référence : 2020 (édition 2020-11-20)" in detail.inner_text()
        assert "ORG-0766" in detail.inner_text()
        rows.filter(has_text="CTRA Sud-Ouest").click()
        assert "Occitanie" in detail.inner_text()
        assert "Corse" not in detail.inner_text()
        assert "ORG-0767" in detail.inner_text()
        page.locator("#level-tool").evaluate("el=>el.open=true")
        page.locator("#level").select_option("departement")
        status("101 contours départementaux");ready(2020,6,5)
        assert panel.get_attribute("data-selected")=="ctra-sud-ouest-v1"
        page.wait_for_function("""()=>{const c=document.querySelector('#territoires-map-pane canvas');if(!c||!c.width||!c.height)return false;const a=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<a.length;i+=4)if(a[i]&&++n>100)return true;return false}""")
        page.screenshot(path=str(a.captures/"g11-2020-departements.png"),full_page=True)
        year(2019);ready(2019,6,5)
        assert rows.filter(has_text="CTRA Sud-Ouest").get_attribute("data-geometry-year")=="2019"
        year(2021);ready(2021,6,5)
        assert rows.filter(has_text="CTRA Sud-Ouest").get_attribute("data-geometry-year")=="2021"
        year(2020);ready(2020,6,5)
        assert panel.get_attribute("data-selected")=="ctra-sud-ouest-v1"
        page.locator("#reference").check();ready(2020,6,6)
        year(2026);ready(2026,6,6)
        page.set_viewport_size({"width":390,"height":844})
        page.goto(base+"/lieux/?annee=2020&ressort=ORG-0766",wait_until="domcontentloaded",timeout=60000)
        ready(2020,6,6)
        assert panel.get_attribute("data-selected")=="ctra-sud-est-v1"
        assert page.locator("#territoires-list").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        assert detail.locator(".territoires-organisme-link").get_attribute("href")=="../organismes/#ORG-0766"
        page.screenshot(path=str(a.captures/"g11-mobile-2020.png"),full_page=True)
        assert not errors,errors
        print("G11 Chromium OK : cinq CTRA exactes, compositions Sud-Est et Sud-Ouest, références 2019/2021, navigation et mobile.")
        browser.close()
if __name__=="__main__":main()
