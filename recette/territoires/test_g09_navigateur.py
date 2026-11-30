#!/usr/bin/env python3
"""G09.2 : sélection exacte des CIRA 2016, distinction COG 2015/2016 et non-régression."""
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
        page.goto(base+"/lieux/?annee=2016",wait_until="domcontentloaded",timeout=60000)
        status("13 contours régionaux")
        assert not any("/data/territoires/" in r for r in requests)
        page.locator("#territoires-toggle").check();ready(2016,7,7)
        page.locator("#reference").uncheck();ready(2016,7,6)
        assert rows.locator(".is-reference").count()==1
        assert rows.locator(".is-hidden").count()==1
        assert rows.filter(has_text="CIRA Outre-mer").get_attribute("data-geometry-year")=="2026"
        for row in rows.all():
            if "Outre-mer" not in row.inner_text():
                assert row.get_attribute("data-geometry-year")=="2016"
                assert row.get_attribute("data-product")=="g09-cira-2016"
        assert product_requested(a.site,requests,"cira-metropole-reference-2016-CANDIDAT.geojson","cira-metropole-reference-2016.geojson")
        assert no_original_requests(a.site,requests)
        assert "Occitanie" in page.locator("#territoires-status").inner_text()
        rows.filter(has_text="CIRA Sud-Est").click()
        detail=page.locator("#territoires-detail")
        assert "Languedoc-Roussillon" in detail.inner_text()
        assert "Midi-Pyrénées" not in detail.inner_text()
        assert "Contour de référence : 2016 (édition 2016-06-28)" in detail.inner_text()
        assert "ORG-0760" in detail.inner_text()
        rows.filter(has_text="CIRA Sud-Ouest").click()
        assert "Midi-Pyrénées" in detail.inner_text()
        assert "Languedoc-Roussillon" not in detail.inner_text()
        assert "ORG-0761" in detail.inner_text()
        page.locator("#level-tool").evaluate("el=>el.open=true")
        page.locator("#level").select_option("departement")
        status("96 contours départementaux");ready(2016,7,6)
        assert panel.get_attribute("data-selected")=="cira-sud-ouest-v1"
        page.wait_for_function("""()=>{const c=document.querySelector('#territoires-map-pane canvas');if(!c||!c.width||!c.height)return false;const a=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<a.length;i+=4)if(a[i]&&++n>100)return true;return false}""")
        page.screenshot(path=str(a.captures/"g09-2016-departements.png"),full_page=True)
        year(2015);ready(2015,7,6)
        assert rows.filter(has_text="CIRA Sud-Ouest").get_attribute("data-geometry-year")=="2015"
        year(2017);ready(2017,7,6)
        page.locator("#reference").check();ready(2017,7,7)
        assert rows.filter(has_text="CIRA Sud-Ouest").get_attribute("data-geometry-year")=="2017"
        assert "Transition" in page.locator("#territoires-status").inner_text()
        year(2026);ready(2026,6,6)
        page.set_viewport_size({"width":390,"height":844})
        page.goto(base+"/lieux/?annee=2016&ressort=ORG-0760",wait_until="domcontentloaded",timeout=60000)
        ready(2016,7,7)
        assert panel.get_attribute("data-selected")=="cira-sud-est-v1"
        assert page.locator("#territoires-list").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        assert detail.locator(".territoires-organisme-link").get_attribute("href")=="../organismes/#ORG-0760"
        page.screenshot(path=str(a.captures/"g09-mobile-2016.png"),full_page=True)
        assert not errors,errors
        print("G09 Chromium OK : six CIRA exactes, deux compositions anciennes, références 2015/2017, navigation et mobile.")
        browser.close()
if __name__=="__main__":main()
