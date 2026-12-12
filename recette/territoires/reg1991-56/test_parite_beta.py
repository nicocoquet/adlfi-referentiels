#!/usr/bin/env python3
"""REG1991.56A: parité du nouveau module avant retrait de la surcouche Lieux.
Les liens Organismes existants restent en place. On transforme leur destination
uniquement dans la recette, sans prétendre qu'une redirection existe déjà.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "g05"))
from test_prototype_navigateur import serve

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", required=True, type=Path)
    parser.add_argument("--captures", required=True, type=Path)
    args = parser.parse_args()
    site = args.site.resolve()
    args.captures.mkdir(parents=True, exist_ok=True)
    registry = json.loads((site / "data/territoires/registre.json").read_bytes())
    territories = {t["key"]: t for t in registry["territories"]}
    def active(year):
        d = f"{year}-01-01"
        return [v for v in registry["versions"] if v["interval"]["from"] <= d and
                (v["interval"]["to_exclusive"] is None or d < v["interval"]["to_exclusive"])]
    def expected(year, reference):
        return sum(reference or any(b["version_key"] == v["key"] and b["reference_date"] == f"{year}-01-01"
                                    for b in registry["bindings"]) for v in active(year))
    with serve(site) as base, sync_playwright() as pw:
        subprocess.run(["node", str(HERE.parent / "reg1991-55/test_commissions.cjs"),
                        str(site / "territoires"), base + "/territoires/"], check=True)
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("https://tile.openstreetmap.org/**", lambda r: r.abort())
        def ready(year, reference=True):
            page.wait_for_function(
                """() => ['ready','error'].includes(document.body.dataset.state)""", timeout=60000)
            assert page.locator("body").get_attribute("data-state") == "ready", page.locator("#map-status").inner_text()
            assert page.locator("#famille").input_value() == "commissions"
            assert page.locator("#year").input_value() == str(year)
            assert page.locator("#list button").count() == len(active(year))
            n = expected(year, reference)
            if active(year):
                assert f"{n} tracés activés" in page.locator("#map-status").inner_text()
            else:
                assert "Aucune CIRA/CTRA" in page.locator("#map-status").inner_text()
        count = 0
        for ident in sorted(registry["catalogue_links"]):
            # Le catalogue traite le fragment à l'initialisation, pas sur
            # hashchange. Une URL de recette distincte force une navigation
            # documentaire, comme dans la recette historique G06.
            page.goto(base + "/organismes/?recette=reg1991-56-" + ident + "#" + ident,
                      wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function(
                """id => document.querySelector('#details')?.open &&
                    document.querySelector('#detail-content')?.textContent.includes(id) &&
                    document.querySelector('#details[open] .organismes-ressort-link')""",
                arg=ident, timeout=30000)
            links = page.locator("#details[open] .organismes-ressort-link").evaluate_all("els=>els.map(e=>e.href)")
            versions = [v for v in registry["versions"] if territories[v["territory_key"]]["authority_id"] == ident]
            assert len(links) == len(versions), (ident, links)
            seen = set()
            for href in links:
                params = parse_qs(urlsplit(href).query)
                assert params["ressort"] == [ident], (ident, href, params)
                year = int(params["annee"][0])
                v, = [v for v in active(year) if territories[v["territory_key"]]["authority_id"] == ident]
                assert v["key"] not in seen
                seen.add(v["key"])
                target = base + "/territoires/?" + urlencode({"famille":"commissions","annee":year,"ressort":ident})
                page.goto(target, wait_until="domcontentloaded", timeout=60000)
                ready(year)
                assert page.locator("#list button[aria-pressed=true]").get_attribute("data-key") == v["key"]
                detail = page.locator("#detail")
                for member in v["members"]:
                    assert member["label"] in detail.inner_text(), (ident, member)
                assert ident in detail.inner_text()
                assert "Leaflet 1.9.4" in page.locator("#map-engine").inner_text()
                page.locator("#documents a").first.wait_for(timeout=10000)
                if ident in {"ORG-0759","ORG-0763","ORG-0766","ORG-0769"}:
                    page.screenshot(path=str(args.captures / f"{ident}-{year}.png"), full_page=True)
                # link() normalise les destinations en URL absolues.
                # Vérifier la destination exacte, puis suivre le lien réel.
                return_url = base + "/organismes/#" + ident
                back = detail.locator(f'a[href="{return_url}"]')
                assert back.count() == 1, (ident, detail.locator("a").evaluate_all("els=>els.map(e=>e.href)"))
                back.click()
                page.wait_for_function("document.querySelector('#details')?.open", timeout=30000)
                assert page.url.endswith("#"+ident)
                assert ident in page.locator("#detail-content").inner_text()
                count += 1
        assert count == len(registry["versions"]) == 14
        for year in (1994,1995,2007,2008,2013,2014,2015,2016,2017,2018,2020,2026):
            page.goto(base + f"/territoires/?famille=commissions&annee={year}", wait_until="domcontentloaded")
            ready(year)
            if year in (2015,2017):
                page.locator("#reference").uncheck()
                ready(year, False)
                page.locator("#reference").check()
                ready(year)
        page.goto(base + "/territoires/?famille=commissions&annee=1994&ressort=ORG-0766",
                  wait_until="domcontentloaded")
        ready(1994)
        assert page.locator("#list button[aria-pressed=true]").count() == 0
        assert "Ressort demandé non disponible" in page.locator("#map-status").inner_text()
        assert not errors, errors
        print("REG1991.56A : 14 destinations candidates et retours, 12 jalons, 4 bascules de référence, autorité inactive.")
        browser.close()

if __name__ == "__main__":
    main()
