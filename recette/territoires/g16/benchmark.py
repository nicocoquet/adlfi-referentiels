#!/usr/bin/env python3
"""G16.4 — mesures locales, invariants de cache et concurrence du lecteur réel."""
import argparse
import contextlib
import functools
import gzip
import http.server
import json
import platform
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"g05"))
from test_prototype_navigateur import historical_site

PREFIX = "/adlfi-referentiels/"
DIST = PREFIX + "data/territoires-diffusion/"
FRAMES = "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        path = urlsplit(self.path).path
        if path.startswith((DIST+"topologies/", DIST+"metadata/")):
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        elif path.startswith(DIST):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *args):
        pass


@contextlib.contextmanager
def serve(docs):
    with tempfile.TemporaryDirectory(prefix="g164-") as tmp:
        root = Path(tmp)
        site = root / "adlfi-referentiels"
        site.mkdir()
        for name in ("data", "assets", "lieux"):
            (site/name).symlink_to((docs/name).resolve(), target_is_directory=True)
        probe = site/"probe"
        probe.mkdir()
        (probe/"index.html").write_text(
            '<!doctype html><meta charset="utf-8">'
            '<script src="../assets/topojson-client-3.1.0.min.js"></script>'
            '<script src="../assets/territoires-diffusion.js"></script>', encoding="utf-8")
        handler = functools.partial(Handler, directory=str(root))
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}"+PREFIX
            finally:
                server.shutdown()
                thread.join(timeout=5)


def static_sizes(docs, m):
    root = docs/"data"
    def size(paths):
        raws = [p.read_bytes() for p in paths]
        return {"files":len(raws), "raw_bytes":sum(map(len, raws)),
                "gzip9_bytes":sum(len(gzip.compress(b, compresslevel=9, mtime=0)) for b in raws)}
    old = size([root/k for k in m["mapping"]])
    new = size([root/"territoires-diffusion"/k for k in ["manifest.json", *m["resources"]]])
    vendor = size([docs/"assets"/k for k in ("topojson-client-3.1.0.min.js", "territoires-diffusion.js")])
    return {"geojson":old, "diffusion":new, "client_additional":vendor,
            "scope":"40 collections ; gzip par fichier, hors HTTP et autres ressources Lieux"}


def setup(browser, width=1400, height=900):
    ctx = browser.new_context(viewport={"width":width, "height":height})
    ctx.add_init_script("performance.setResourceTimingBufferSize(5000)")
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    cdp.send("Network.enable")
    # Playwright routing désactive le cache HTTP ; utiliser CDP pour les tuiles.
    cdp.send("Network.setBlockedURLs", {"urls":["*://tile.openstreetmap.org/*"]})
    requests, errors = [], []
    page.on("request", lambda r: requests.append(urlsplit(r.url).path))
    page.on("pageerror", lambda e: errors.append(str(e)))
    return ctx, page, cdp, requests, errors


def diffusion_requests(requests):
    return [p[len(DIST):] for p in requests if p.startswith(DIST)]


def timing(page):
    return page.evaluate("""()=>performance.getEntriesByType('resource').filter(
      e=>new URL(e.name).pathname.includes('/data/territoires-diffusion/')).map(
      e=>({path:new URL(e.name).pathname.split('/territoires-diffusion/')[1],
        transfer_bytes:e.transferSize, encoded_body_bytes:e.encodedBodySize,
        decoded_body_bytes:e.decodedBodySize, duration_ms:e.duration,
        response_end_ms:e.responseEnd}))""")


def summarize(entries):
    return {"resources":entries, "transfer_bytes":sum(e["transfer_bytes"] for e in entries),
            "encoded_body_bytes":sum(e["encoded_body_bytes"] for e in entries)}


def heap(cdp):
    cdp.send("HeapProfiler.collectGarbage")
    h = cdp.send("Runtime.getHeapUsage")
    return {"used_js_heap_bytes":h["usedSize"], "total_js_heap_bytes":h["totalSize"]}


def probe_benchmark(browser, base, m):
    ctx, page, cdp, requests, errors = setup(browser)
    page.goto(base+"probe/")
    before_heap = heap(cdp)
    seen = set()
    steps = []
    def load(rel):
        n = len(requests)
        page.evaluate("performance.clearResourceTimings()")
        result = page.evaluate("""async rel=>{
          const t=performance.now(), fc=await AdlfiTerritoiresDiffusion.load('../data/'+rel);
          return {elapsed_ms:performance.now()-t, features:fc.features.length};
        }""", rel)
        expected = {"manifest.json", m["mapping"][rel]["topology"], m["mapping"][rel]["metadata"]}-seen
        actual = diffusion_requests(requests[n:])
        assert len(actual)==len(set(actual)) and set(actual)==expected, (rel,actual,expected)
        assert result["features"]==m["sources"][rel]["features"], rel
        seen.update(actual)
        steps.append({"collection":rel, **result, **summarize(timing(page)),
                      "requests":actual})
    a = "lieux-historique/regions-2021.geojson"
    b = "lieux-historique/regions-2022.geojson"
    assert m["mapping"][a]["topology"]==m["mapping"][b]["topology"]
    assert m["mapping"][a]["metadata"]!=m["mapping"][b]["metadata"]
    load(a)
    load(b)
    load(a)
    assert steps[1]["requests"]==[m["mapping"][b]["metadata"]]
    assert not steps[2]["requests"] and steps[2]["transfer_bytes"]==0
    for rel in sorted(m["mapping"]):
        load(rel)
    assert seen=={"manifest.json", *m["resources"]}
    after_heap = heap(cdp)
    assert not any(p==PREFIX+"data/"+k for p in requests for k in m["mapping"])
    # Navigation complète : cache JS réinitialisé, même contexte HTTP.
    page.reload(wait_until="load")
    page.evaluate("performance.clearResourceTimings()")
    n = len(requests)
    result = page.evaluate("""async rel=>{
      const t=performance.now(), fc=await AdlfiTerritoiresDiffusion.load('../data/'+rel);
      return {elapsed_ms:performance.now()-t, features:fc.features.length};
    }""", a)
    warm = timing(page)
    expected = {"manifest.json",m["mapping"][a]["topology"],m["mapping"][a]["metadata"]}
    assert set(diffusion_requests(requests[n:]))==expected
    # Resource Timing distingue un hit HTTP local d'un nouveau transfert.
    hits = {e["path"] for e in warm if e["transfer_bytes"]==0 and e["decoded_body_bytes"]>0}
    assert expected-{"manifest.json"} <= hits, (warm,hits)
    assert result["features"]==m["sources"][a]["features"] and not errors, errors
    ctx.close()
    return {"steps":steps, "heap_before":before_heap, "heap_after_40_collections":after_heap,
            "http_reload":{**result, **summarize(warm), "cache_hits":sorted(hits)}}


def baseline(browser, base, m):
    ctx, page, _, _, errors = setup(browser)
    page.goto(base+"probe/")
    results = []
    for year in (2013,2021,2022,2026):
        rel = f"lieux-historique/regions-{year}.geojson"
        page.evaluate("performance.clearResourceTimings()")
        result = page.evaluate("""async rel=>{
          const t=performance.now(), response=await fetch('../data/'+rel,{cache:'force-cache'});
          if(!response.ok)throw Error(response.status);
          const fc=await response.json();
          return {elapsed_ms:performance.now()-t,features:fc.features.length};
        }""", rel)
        entries = page.evaluate("""rel=>performance.getEntriesByType('resource')
          .filter(e=>new URL(e.name).pathname.endsWith('/'+rel))
          .map(e=>({transfer_bytes:e.transferSize,encoded_body_bytes:e.encodedBodySize,
                    decoded_body_bytes:e.decodedBodySize,duration_ms:e.duration}))""", rel)
        assert result["features"]==m["sources"][rel]["features"] and len(entries)==1
        results.append({"collection":rel, **result, **summarize(entries)})
    assert not errors, errors
    ctx.close()
    return results


def navigation(browser, base, m, reg, width, height):
    ctx, page, _, requests, errors = setup(browser,width,height)
    steps = []
    def ready(year, level, panel):
        rel = f"lieux-historique/{'regions' if level=='region' else 'departements'}-{year}.geojson"
        count = m["mapping"][rel]["features"]
        label = "régionaux" if level=="region" else "départementaux"
        page.wait_for_function("""([y,n,label])=>{
          const s=document.querySelector('#map-status').textContent;
          return document.querySelector('#map-title').textContent.endsWith(String(y)) &&
            s.includes(' · '+y+'.') && s.includes(n+' contours '+label);
        }""", arg=[year,count,label], timeout=60000)
        if panel:
            date = f"{year}-01-01"
            n = sum(v["interval"]["from"]<=date and
                    (not v["interval"]["to_exclusive"] or date<v["interval"]["to_exclusive"])
                    for v in reg["versions"])
            page.wait_for_function("""([y,n])=>{
              const p=document.querySelector('#territoires-panel');
              return p.dataset.state==='ready'&&p.dataset.year===String(y)&&
                p.dataset.active===String(n)&&p.dataset.drawn===String(n)&&
                document.querySelectorAll('#territoires-list button').length===n;
            }""", arg=[year,n], timeout=60000)
        page.evaluate(FRAMES)
    def year(y):
        page.locator("#year").evaluate("(el,y)=>{el.value=String(y);el.dispatchEvent(new Event('change',{bubbles:true}))}",y)
    def level(l):
        page.locator("#level").evaluate("(el,l)=>{el.value=l;el.dispatchEvent(new Event('change',{bubbles:true}))}",l)
    def step(name,y,l,panel,action,initial=False):
        if not initial:
            page.evaluate("performance.clearResourceTimings()")
        n = len(requests)
        t = time.perf_counter()
        action()
        ready(y,l,panel)
        elapsed = (time.perf_counter()-t)*1000
        steps.append({"scenario":name,"year":y,"level":l,"elapsed_ms":elapsed,
                      "requests":diffusion_requests(requests[n:]), **summarize(timing(page))})
    step("cold",2026,"region",False,
         lambda:page.goto(base+"lieux/?annee=2026",wait_until="domcontentloaded",timeout=60000),True)
    assert not page.locator("#territoires-toggle").is_checked()
    assert not any(p.startswith(PREFIX+"data/territoires/") for p in requests)
    step("commissions",2026,"region",True,lambda:page.locator("#territoires-toggle").check())
    step("departements",2026,"departement",True,lambda:level("departement"))
    step("2021",2021,"departement",True,lambda:year(2021))
    step("2022",2022,"departement",True,lambda:year(2022))
    assert steps[-1]["requests"]==[m["mapping"]["lieux-historique/regions-2022.geojson"]["metadata"]],steps[-1]
    for y in (2013,2015,2017,2026):
        step(str(y),y,"departement",True,lambda y=y:year(y))
    assert not steps[-1]["requests"],steps[-1]
    step("region",2026,"region",True,lambda:level("region"))
    # Rafale de changements sans attendre les rendus intermédiaires.
    def burst():
        page.evaluate("""()=>{const el=document.querySelector('#year');
          for(const y of [2016,2020,2017,2026]){
            el.value=String(y);el.dispatchEvent(new Event('change',{bubbles:true}));
          }}""")
    step("rapid",2026,"region",True,burst)
    # Joindre les décodages administratifs déclenchés par la rafale, puis
    # contrôler l'état final après deux frames supplémentaires.
    page.evaluate("""async()=>{await Promise.all([2016,2020,2017,2026].map(y=>
      AdlfiTerritoiresDiffusion.load('../data/lieux-historique/regions-'+y+'.geojson')))}""")
    page.evaluate(FRAMES)
    # Contrôle non réessayé : une régression ne doit pas être masquée par wait_for_function.
    assert page.locator("#map-status").inner_text().startswith("Échelon Région · 2026."), page.locator("#map-status").inner_text()
    assert page.locator("#territoires-panel").get_attribute("data-year")=="2026"
    assert page.locator("#territoires-panel").get_attribute("data-state")=="ready"
    assert not any(p==PREFIX+"data/"+k for p in requests for k in m["mapping"])
    assert not errors, errors
    ctx.close()
    return {"viewport":[width,height], "steps":steps}


def forced_race(browser, base, m, reg):
    """Inverser réellement l'ordre de résolution, sans modifier les fichiers publics."""
    ctx, page, _, requests, errors = setup(browser)
    page.goto(base+"lieux/?annee=2026",wait_until="domcontentloaded",timeout=60000)
    def admin2026():
        page.wait_for_function("""()=>document.querySelector('#map-status').textContent.includes('Échelon Région · 2026. 18 contours régionaux')""",timeout=60000)
    def panel2026():
        date = "2026-01-01"
        n = sum(v["interval"]["from"]<=date and
                (not v["interval"]["to_exclusive"] or date<v["interval"]["to_exclusive"])
                for v in reg["versions"])
        page.wait_for_function("""n=>{const p=document.querySelector('#territoires-panel');
          return p.dataset.state==='ready'&&p.dataset.year==='2026'&&
            p.dataset.active===String(n)&&p.dataset.drawn===String(n)}""",arg=n,timeout=60000)
    def change(y):
        page.locator("#year").evaluate("(el,y)=>{el.value=String(y);el.dispatchEvent(new Event('change',{bubbles:true}))}",y)
    admin2026()
    page.locator("#territoires-toggle").check()
    panel2026()
    rel = "lieux-historique/regions-2013.geojson"
    delayed = m["mapping"][rel]["metadata"]
    assert delayed not in diffusion_requests(requests), "La ressource doit être froide"
    page.evaluate("""path=>{
      const original=window.fetch.bind(window);
      let release;
      const gate=new Promise(r=>release=r);
      window.g164Race={held:false,released:false,release:()=>{window.g164Race.released=true;release()}};
      window.fetch=async(...args)=>{
        const result=await original(...args);
        const url=new URL(args[0] instanceof Request?args[0].url:args[0],document.baseURI);
        if(url.pathname.endsWith('/'+path)){
          window.g164Race.held=true;
          await gate;
        }
        return result;
      };
    }""", delayed)
    change(2013)
    page.wait_for_function("()=>window.g164Race.held",timeout=60000)
    assert page.locator("#year").input_value()=="2013"
    change(2026)
    admin2026()
    panel2026()
    assert page.evaluate("()=>!window.g164Race.released")
    page.evaluate("()=>window.g164Race.release()")
    # Joindre les reconstructions effectivement attendues par les couches 2013.
    collections = [k for k in m["mapping"] if k==rel or
                   (k.startswith("territoires/") and k.endswith("-2013.geojson"))]
    page.evaluate("""async paths=>{await Promise.all(paths.map(
      p=>AdlfiTerritoiresDiffusion.load('../data/'+p)))}""",collections)
    page.evaluate(FRAMES)
    assert page.locator("#map-status").inner_text().startswith("Échelon Région · 2026. 18 contours régionaux")
    assert page.locator("#territoires-panel").get_attribute("data-year")=="2026"
    assert page.locator("#territoires-panel").get_attribute("data-state")=="ready"
    assert page.locator("#year").input_value()=="2026"
    assert not errors, errors
    ctx.close()
    return {"held_collection":rel,"held_resource":delayed,"latest_year":2026,
            "latest_ready_before_release":True,"latest_preserved_after_release":True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    a = parser.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    m = json.loads((a.docs/"data/territoires-diffusion/manifest.json").read_bytes())
    reg = json.loads((a.docs/"data/territoires/registre.json").read_bytes())
    report = {"status":"MESURES_G16_4_NON_PUBLIEES","python":platform.python_version(),
              "platform":platform.platform(),"static":static_sizes(a.docs,m),
              "limits":["HTTP local non compressé ; gzip9 théorique par fichier",
                        "cache HTTP simulé par en-têtes explicites ; aucun résultat CDN",
                        "temps navigation jusqu'à état DOM et deux frames, pas métrique visuelle exhaustive",
                        "tas JS après GC dans le lecteur isolé, pas RSS ni mesure sur appareil mobile",
                        "référence GeoJSON : fetch et parsing seuls, sans vérification SHA ni rendu",
                        "un passage par scénario/viewport ; aucune conclusion statistique ni seuil temporel"]}
    def checkpoint():
        (a.output/"rapport-g16-4.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    report["status"]="MESURES_G16_4_PARTIELLES_NON_PUBLIEES"
    checkpoint()
    # Le benchmark G16.4 mesure historiquement les couches superposées.
    # Garder le protocole et étiqueter explicitement le témoin employé.
    migrated='id="territoires-link"' in (a.docs/"lieux/index.html").read_text(encoding="utf-8")
    report["interface"]="temoin_historique_pre_56B3" if migrated else "site_soumis"
    with historical_site(a.docs) as site, serve(site) as base, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True,args=["--no-sandbox"])
        report["chromium"] = browser.version
        report["probe"] = probe_benchmark(browser,base,m)
        checkpoint()
        report["baseline"] = baseline(browser,base,m)
        checkpoint()
        report["navigation"] = []
        for w,h in ((1400,900),(390,844)):
            report["navigation"].append(navigation(browser,base,m,reg,w,h))
            checkpoint()
        report["forced_race"] = forced_race(browser,base,m,reg)
        browser.close()
    report["status"]="MESURES_G16_4_NON_PUBLIEES"
    checkpoint()
    print("G16.4 : invariants validés ; rapport",a.output/"rapport-g16-4.json",flush=True)


if __name__=="__main__":
    main()
