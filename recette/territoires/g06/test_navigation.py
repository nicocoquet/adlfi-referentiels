#!/usr/bin/env python3
"""Recette Chromium G06 : ouverture de chaque version depuis Organismes et retour."""
import argparse, json, sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"g05"))
from test_prototype_navigateur import serve
from assembler_navigation import build_links, read, RECIPE

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--site",type=Path,required=True)
    parser.add_argument("--captures",type=Path,required=True)
    a=parser.parse_args();a.captures.mkdir(parents=True,exist_ok=True)
    links=build_links(read(RECIPE/"lot01-ressorts-candidates-v01.json"),read(RECIPE/"qualification-geometrique-g04-v01.json"))
    with serve(a.site) as base,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1400,"height":900})
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
        for ident,entries in sorted(links.items()):
            for entry in entries:
                page.goto(base+"/organismes/?recette=g06-"+ident+"#"+ident,wait_until="domcontentloaded",timeout=60000)
                page.locator("#details[open] .organismes-ressort-link").filter(has_text=str(entry["year"])).wait_for(timeout=30000)
                assert page.locator("#details[open] .organismes-ressort-link").count()==len(entries)
                link = page.locator("#details[open] .organismes-ressort-link").filter(has_text=str(entry["year"]))
                target = urlsplit(link.evaluate("a=>a.href"))
                params = parse_qs(target.query)
                legacy = {"annee":str(entry["year"]), "niveau":"region", "zoom":entry["zoom"], "ressort":ident}
                if target.path == "/territoires/":
                    # 56B2 : les nouveaux liens sont testés par le parcours
                    # REG1991.56 ; ici on conserve les 14 URL historiques.
                    modern = {k:[v] for k,v in legacy.items() if k != "niveau"}
                    modern["famille"] = ["commissions"]
                    assert params == modern, (ident, target)
                    page.goto(base+"/lieux/?"+urlencode(legacy),wait_until="domcontentloaded",timeout=60000)
                else:
                    assert target.path == "/lieux/" and params == {k:[v] for k,v in legacy.items()}, (ident,target)
                    link.click()
                page.wait_for_function("""v=>{const p=document.querySelector('#territoires-panel');return p?.dataset.state==='ready'&&p.dataset.selected===v}""",arg=entry["version"],timeout=30000)
                assert page.locator("#year").input_value()==str(entry["year"])
                assert page.locator("#territoires-toggle").is_checked()
                assert ident in page.locator("#territoires-detail").inner_text()
                if ident=="ORG-0763":
                    assert ("Saint-Martin" in page.locator("#territoires-detail").inner_text())==(entry["year"]==2015)
                if ident in ("ORG-0760","ORG-0766"):
                    page.screenshot(path=str(a.captures/(ident+".png")),full_page=True)
                page.locator("#territoires-detail .territoires-organisme-link").click()
                page.wait_for_function("document.querySelector('#details')?.open",timeout=30000)
                assert page.url.endswith("#"+ident)
                assert ident in page.locator("#detail-content").inner_text()
        # Une autorité inexistante à la date choisie ne doit pas déplacer la frise.
        page.goto(base+"/lieux/?annee=1994&ressort=ORG-0766",wait_until="domcontentloaded")
        page.wait_for_function("document.querySelector('#territoires-panel')?.dataset.state==='ready'",timeout=30000)
        assert page.locator("#year").input_value()=="1994"
        assert page.locator("#territoires-panel").get_attribute("data-selected")==""
        assert "n’est pas attesté" in page.locator("#territoires-status").inner_text()
        assert page.locator("#territoires-detail .territoires-organisme-link").count()==0
        # Aucun lien ajouté aux conseils ni aux autorités anciennes.
        old=next(r["id"] for r in read(a.site/"data/organismes.json")["authorities"] if r["presentation"]["visible"] and r["id"] not in links and r["id"] not in {"ORG-0770","ORG-0771","ORG-0772"})
        for ident in ["ORG-0770","ORG-0771","ORG-0772",old]:
            page.goto(base+"/organismes/?recette=g06-"+ident+"#"+ident,wait_until="domcontentloaded")
            page.wait_for_function("document.querySelector('#details')?.open",timeout=30000)
            assert page.locator("#detail-content .organismes-ressort-link").count()==0
        assert not errors,errors
        print("G06 Chromium OK : 14 allers-retours, deux états outre-mer, absence de lien indu.")
        browser.close()
if __name__=="__main__":main()
