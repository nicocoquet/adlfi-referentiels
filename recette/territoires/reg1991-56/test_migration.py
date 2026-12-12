#!/usr/bin/env python3
"""REG1991.56B3 : recette du site effectivement destiné à la publication.
Aucun témoin historique ni réécriture du site : test du préfixe GitHub Pages,
des liens anciens et de la navigation administrative restant dans Lieux.
"""
import argparse
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"g05"))
sys.path.insert(0,str(HERE.parent/"g06"))
from test_prototype_navigateur import serve_current
from assembler_navigation import build_links, read, RECIPE

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--site",type=Path,required=True)
    parser.add_argument("--captures",type=Path,required=True)
    args=parser.parse_args()
    args.captures.mkdir(parents=True,exist_ok=True)
    links=build_links(read(RECIPE/"lot01-ressorts-candidates-v01.json"),
                      read(RECIPE/"qualification-geometrique-g04-v01.json"))
    with tempfile.TemporaryDirectory(prefix="reg1991-56-pages-") as tmp:
        root=Path(tmp)
        (root/"adlfi-referentiels").symlink_to(args.site.resolve(),target_is_directory=True)
        with serve_current(root) as origin,sync_playwright() as pw:
            base=origin+"/adlfi-referentiels"
            browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1400,"height":900})
            errors=[];requests=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:requests.append(r.url))
            page.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
            def ready_commissions(year,zoom,version=None):
                page.wait_for_url("**/territoires/?*",timeout=60000,wait_until="commit")
                page.wait_for_function("document.body?.dataset.state === 'ready'",timeout=60000)
                assert urlsplit(page.url).path=="/adlfi-referentiels/territoires/"
                assert page.locator("#famille").input_value()=="commissions"
                assert page.locator("#year").input_value()==str(year)
                assert page.locator("#commission-view").input_value()==zoom
                assert page.locator("#map").get_attribute("data-view")==zoom
                if version:
                    assert page.locator("#list button[aria-pressed=true]").get_attribute("data-key")==version
                else:
                    assert page.locator("#list button[aria-pressed=true]").count()==0
            count=0
            for ident,entries in sorted(links.items()):
                for entry in entries:
                    params={"annee":str(entry["year"]),"niveau":"region",
                            "zoom":entry["zoom"],"ressort":ident}
                    page.goto(base+"/lieux/?"+urlencode(params),wait_until="commit",timeout=60000)
                    ready_commissions(entry["year"],entry["zoom"],entry["version"])
                    assert parse_qs(urlsplit(page.url).query)=={
                        "famille":["commissions"],"annee":[str(entry["year"])],
                        "zoom":[entry["zoom"]],"ressort":[ident]}
                    assert ident in page.locator("#detail").inner_text()
                    if ident=="ORG-0763":
                        assert ("Saint-Martin" in page.locator("#detail").inner_text())==(entry["year"]==2015)
                    count+=1
            assert count==14
            # Le chemin index.html et l'année implicite de l'ancien module.
            page.goto(base+"/lieux/index.html?ressort=ORG-0769&zoom=indien",wait_until="commit")
            ready_commissions(2026,"indien","ctra-outre-mer-v1")
            # Pas de substitution d'année ou de sélection pour une autorité inactive.
            page.goto(base+"/lieux/?annee=1994&ressort=ORG-0766",wait_until="commit")
            ready_commissions(1994,"metropole")
            assert "Ressort demandé non disponible" in page.locator("#map-status").inner_text()
            # Les paramètres inconnus ou invalides n'ouvrent pas un autre site.
            def ready_lieux(message):
                page.wait_for_function(
                    "s=>document.querySelector('#map-status')?.textContent.includes(s)",
                    arg=message,timeout=60000)
                assert urlsplit(page.url).path=="/adlfi-referentiels/lieux/"
                for selector in ("#territoires-toggle","#territoires-panel","#territoires-map-pane"):
                    assert page.locator(selector).count()==0
                assert page.locator("#territoires-link").is_visible()
            for query in ("ressort=invalid","ressort=ORG-0766&annee=9999",
                          "ressort=ORG-0766&ressort=ORG-0769",
                          "ressort=ORG-0766&annee=2026&annee=2015"):
                page.goto(base+"/lieux/?"+query,wait_until="domcontentloaded")
                ready_lieux("18 contours régionaux")
            # Fonds administratifs et recherche sur l'interface actuelle.
            requests.clear()
            page.goto(base+"/lieux/?annee=2013",wait_until="domcontentloaded")
            ready_lieux("22 contours régionaux")
            assert "2013-11-13" in page.locator("#map-status").inner_text()
            page.locator("#level-tool").evaluate("el=>el.open=true")
            page.locator("#level").select_option("departement")
            ready_lieux("96 contours départementaux")
            def year(y):
                page.locator("#year").evaluate("(el,y)=>{el.value=String(y);el.dispatchEvent(new Event('change',{bubbles:true}))}",y)
            for y in (2012,2014):
                year(y);ready_lieux("Repère cartographique affiché : limites IGN de 2015")
            year(2026);ready_lieux("101 contours départementaux")
            page.locator("#search-tool").evaluate("el=>el.open=true")
            page.locator("#search").fill("Bretagne")
            page.locator("#results button").filter(has_text="Région · COG 2026 · 53").first.click()
            page.wait_for_function("document.querySelector('#detail').textContent.includes('Bretagne')",timeout=30000)
            assert not any("/data/territoires/" in u or "/assets/territoires.js" in u for u in requests),requests
            page.screenshot(path=str(args.captures/"lieux-administratif.png"),full_page=True)
            page.set_viewport_size({"width":390,"height":844})
            page.goto(base+"/lieux/?annee=2015&zoom=antilles",wait_until="domcontentloaded")
            page.wait_for_function(
                "()=>document.querySelector('#map-status')?.textContent.includes('contours')",timeout=60000)
            assert page.locator("#territoires-link").is_visible()
            href=page.locator("#territoires-link").evaluate("a=>a.href")
            assert parse_qs(urlsplit(href).query)=={"famille":["commissions"],"annee":["2015"],"zoom":["antilles"]},href
            page.screenshot(path=str(args.captures/"lieux-mobile.png"),full_page=True)
            page.locator("#territoires-link").click()
            ready_commissions(2015,"antilles")
            assert page.locator("#list button").count()==7
            assert not errors,errors
            print("REG1991.56B3 : 14 redirections sous préfixe Pages, URL index.html, défaut de date, autorité inactive, quatre entrées invalides, Lieux administratif et lien mobile.")
            browser.close()

if __name__=="__main__":
    main()
