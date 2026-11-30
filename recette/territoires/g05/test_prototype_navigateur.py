#!/usr/bin/env python3
"""Recette Chromium du prototype intégré, avec cartes réelles et état administratif conservé."""
import argparse, contextlib, functools, http.server, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

@contextlib.contextmanager
def serve(root):
    handler=functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root))
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try: yield f"http://127.0.0.1:{server.server_port}"
        finally: server.shutdown();thread.join(timeout=5)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--site",type=Path,required=True)
    parser.add_argument("--captures",type=Path,required=True)
    a=parser.parse_args();a.captures.mkdir(parents=True,exist_ok=True)
    with serve(a.site) as base,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1400,"height":900})
        errors=[];requests=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("request",lambda r: requests.append(r.url))
        # Pas de dépendance à la disponibilité des tuiles ; le moteur Leaflet reste réel.
        page.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
        page.goto(base+"/lieux/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_function("document.querySelector('#map-status').textContent.includes('18 contours régionaux')",timeout=60000)
        assert not page.locator("#territoires-toggle").is_checked()
        assert page.locator("#territoires-panel").is_hidden()
        assert not any("/data/territoires/" in r for r in requests)
        def toolbar_check():
            if page.locator(".territoires-layer").count():
                assert page.locator(".controls #territoires-toggle").count()==1
                assert page.locator(".territoires-layer").is_hidden()
                assert page.get_by_text("Afficher les ressorts CIRA / CTRA",exact=True).is_visible()
                assert page.get_by_text("Afficher OpenSeaMap",exact=False).count()==0
                boxes=page.locator(".controls > details, .controls > button, .controls > label").evaluate_all("els=>els.map(e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]})")
                for i,a in enumerate(boxes):
                    for b in boxes[i+1:]:
                        assert min(a[2],b[2])-max(a[0],b[0])<=1 or min(a[3],b[3])-max(a[1],b[1])<=1,(a,b)
        toolbar_check()
        def ready(y,n,drawn):
            page.wait_for_function("""([y,n,d])=>{const p=document.querySelector('#territoires-panel');return p.dataset.state==='ready'&&p.dataset.year===String(y)&&p.dataset.active===String(n)&&p.dataset.drawn===String(d)}""",arg=[y,n,drawn],timeout=30000)
            assert page.locator("#territoires-list button").count()==n
        def year(y):
            page.locator("#year").evaluate("(el,y)=>{el.value=String(y);el.dispatchEvent(new Event('change',{bubbles:true}))}",y)
        def painted():
            # La présence d'un canvas n'atteste pas encore son rendu asynchrone.
            page.wait_for_function("""() => {
              const c=document.querySelector('#territoires-map-pane canvas');
              if(!c||!c.width||!c.height)return false;
              const a=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
              let count=0;for(let i=3;i<a.length;i+=4){if(a[i]&&++count>100)return true;}
              return false;
            }""",timeout=30000)
        def capture(name):
            painted()
            page.evaluate("() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
            page.screenshot(path=str(a.captures/(name+".png")),full_page=True)
        page.locator("#territoires-toggle").check();ready(2026,6,6)
        assert page.locator("#territoires-map-pane canvas").count()==1
        page.locator("#territoires-list button").filter(has_text="CTRA Sud-Est").click()
        assert "ORG-0766" in page.locator("#territoires-detail").inner_text()
        assert "Corse" in page.locator("#territoires-detail").inner_text()
        assert page.locator("#territoires-panel").get_attribute("data-selected")=="ctra-sud-est-v1"
        assert page.locator("#territoires-map-pane").evaluate("el=>getComputedStyle(el).pointerEvents")=="none"
        assert page.locator("#territoires-map-pane canvas").evaluate("el=>getComputedStyle(el).pointerEvents")=="none"
        assert page.locator("#territoires-detail .territoires-sources").get_attribute("open") is None
        page.locator("#territoires-detail summary").click()
        assert page.locator("#territoires-detail a").count()>0
        page.locator("#territoires-detail summary").click()
        capture("g05-ctra-2026")
        page.locator("#territoires-detail .territoires-fit").click()
        capture("g05-ctra-sud-est-cadrage")
        page.locator("#territoires-detail .territoires-close").click()
        assert page.locator("#territoires-panel").get_attribute("data-selected")==""
        assert page.locator("#territoires-detail").inner_text()==""
        page.locator("#reset").click()
        for y,n in [(1994,0),(1995,6),(2007,6),(2008,7),(2014,7),(2015,7),(2017,7),(2018,6),(2026,6)]:
            year(y);ready(y,n,n)
            if y==2017:
                page.wait_for_function("document.querySelector(\'#map-status\').textContent.includes(\'édition 2017-06-19\')",timeout=30000)
                assert "Transition" in page.locator("#territoires-status").inner_text()
                assert page.locator("#territoires-list .is-reference").count()==1
                capture("g05-transition-2017")
        year(2015);ready(2015,7,7)
        page.locator("#reference").uncheck();ready(2015,7,6)
        year(2017);ready(2017,7,6)
        page.locator("#reference").check();ready(2017,7,7)
        page.locator("#territoires-list button").filter(has_text="CIRA Outre-mer").click()
        assert "Saint-Martin" in page.locator("#territoires-detail").inner_text()
        assert page.locator("#territoires-detail .territoires-fit").count()==0
        year(2008);ready(2008,7,7)
        page.locator("#territoires-list button").filter(has_text="CIRA Outre-mer").click()
        assert "Saint-Martin" not in page.locator("#territoires-detail").inner_text()
        year(2026);ready(2026,6,6)
        page.locator("#level-tool").evaluate("el=>el.open=true")
        page.locator("#level").select_option("departement")
        page.wait_for_function("document.querySelector('#map-status').textContent.includes('101 contours départementaux')",timeout=30000)
        ready(2026,6,6)
        page.locator("#search-tool").evaluate("el=>el.open=true")
        page.locator("#search").fill("Bretagne")
        page.locator("#results button").filter(has_text="Région · COG 2026 · 53").first.click()
        page.wait_for_function("document.querySelector('#detail').textContent.includes('Bretagne')",timeout=30000)
        assert page.locator("#territoires-toggle").is_checked()
        page.locator("#territoires-toggle").uncheck()
        assert page.locator("#territoires-panel").is_hidden()
        assert page.locator("#territoires-map-pane canvas").count()==0
        toolbar_check()
        page.set_viewport_size({"width":390,"height":844})
        page.goto(base+"/lieux/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_function("document.querySelector(\'#map-status\').textContent.includes(\'18 contours régionaux\')",timeout=60000)
        toolbar_check()
        page.locator("#territoires-toggle").check();ready(2026,6,6)
        assert page.locator("#territoires-list").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        capture("g05-mobile-2026")
        assert not errors,errors
        print("G05 Chromium OK : transitions, référence, fiches, couche indépendante, recherche administrative")
        browser.close()
if __name__=="__main__":main()
