#!/usr/bin/env python3
"""Assembler un prototype G05 dans une copie de docs, jamais dans docs."""
import argparse, hashlib, json, shutil
from pathlib import Path
from shapely.geometry import shape

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
def require(ok,msg):
    if not ok: raise ValueError(msg)
def read(path): return json.loads(path.read_text(encoding="utf-8"))
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--products",type=Path,required=True,help="Dossier contenant g01/, g02b/, g03b/")
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    out=a.output.resolve()
    require(not out.exists() and not out.is_relative_to(ROOT/"docs"),"sortie interdite/existante")
    recipe=HERE.parent
    reg=read(recipe/"lot01-ressorts-candidates-v01.json")
    qual=read(recipe/"qualification-geometrique-g04-v01.json")
    report=read(recipe/"rapport-g04-audit-compatibilite.json")
    raw=(recipe/"lot01-ressorts-candidates-v01.json").read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==qual["registry_blob"],"registre non concordant")
    hashes=dict(report["backup"]["geometry_files"])
    seen=set()
    files={}
    for product in qual["products"]:
        rel=product["key"]+"/"+product["file"]
        raw=(a.products/rel).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==hashes[rel],"empreinte produit "+rel)
        fc=json.loads(raw)
        keys=set()
        for f in fc["features"]:
            p=f["properties"]
            k=str(f.get("id",p["version_key"]))
            require(k not in keys and k not in seen and p["version_key"]==k,"version dupliquée")
            v=next(v for v in reg["versions"] if v["key"]==k)
            t=next(t for t in reg["territories"] if t["key"]==v["territory_key"])
            require(p["authority_id_candidate"]==t["authority_id_candidate"],"identité ORG")
            require(set(p.get("members_cog",p.get("members",[])))=={m["code"] for m in v["members"]},"composition "+k)
            require(p["geometry_reference_date"]==product["reference_date"],"millésime")
            g=shape(f["geometry"])
            require(g.is_valid and not g.is_empty and g.geom_type in ("Polygon","MultiPolygon"),"géométrie "+k)
            keys.add(k);seen.add(k)
        require(keys==set(product["versions"]),"couverture produit "+rel)
        files[product["file"]]=raw
    require(len(seen)==14 and seen=={v["key"] for v in reg["versions"]},"14 versions")
    require(len({t["authority_id_candidate"] for t in reg["territories"]})==13,"13 autorités")
    # Les artefacts sont copiés à l'octet et la projection documentaire est minimale.
    shutil.copytree(ROOT/"docs",out)
    dst=out/"data/territoires-prototype"
    dst.mkdir()
    for name,raw in files.items(): (dst/name).write_bytes(raw)
    projection={k:reg[k] for k in ("territories","versions","sources")}
    projection.update({"schema":"adlfi.recette.territoires.g05.v1","status":"CANDIDAT_NON_PUBLIABLE","products":qual["products"],"bindings":qual["bindings"]})
    (dst/"registre.json").write_text(json.dumps(projection,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    shutil.copyfile(HERE/"territoires-prototype.js",out/"assets/territoires-prototype.js")
    html=out/"lieux/index.html"
    s=html.read_text(encoding="utf-8")
    needle='<div id="map" class="map"'
    require(s.count(needle)==1,"point d'intégration HTML")
    section='<section class="territoires-prototype" aria-label="Ressorts de la recherche archéologique"><label><input id="territoires-toggle" type="checkbox"> Afficher les ressorts CIRA / CTRA <small>(prototype)</small></label><div id="territoires-panel" hidden><p id="territoires-status" role="status"></p><div id="territoires-list" aria-label="Légende des ressorts"></div><div id="territoires-detail" aria-live="polite"></div></div></section>'
    # Placer la commande après la carte, avant les contrôles de référence.
    anchor='<label class="reference"><input type="checkbox" id="reference"'
    require(s.count(anchor)==1,"point d'intégration contrôle")
    s=s.replace(anchor,section+anchor)
    s=s.replace('</head>','<link rel="stylesheet" href="../assets/territoires-prototype.css">\n</head>',1)
    anchor='<script src="../assets/lieux-multiechelon.js?'
    require(s.count(anchor)==1,"script Lieux")
    s=s.replace(anchor,'<script src="../assets/territoires-prototype.js" defer></script>\n  '+anchor)
    s=s.replace('20261120-recherche-millesime1','g05-prototype-1')
    html.write_text(s,encoding="utf-8")
    js=out/"assets/lieux-multiechelon.js"
    s=js.read_text(encoding="utf-8")
    anchor="  frame();\n }else{state.noMap=true;"
    require(s.count(anchor)==1,"point d'intégration Leaflet")
    s=s.replace(anchor,"  window.AdlfiTerritoiresPrototype.attach(state.map,L,{root:ROOT+'territoires-prototype/',year,reference:()=>$('reference').checked});\n"+anchor)
    js.write_text(s,encoding="utf-8")
    (out/"assets/territoires-prototype.css").write_text(".territoires-prototype{padding:.75rem 1rem;border-top:1px solid #d5dfe2;font-size:.9rem}.territoires-prototype label{font-weight:600;display:flex;align-items:center;gap:.45rem}.territoires-prototype small{font-weight:400}.territoires-prototype [hidden]{display:none!important}#territoires-list{display:flex;flex-wrap:wrap;gap:.35rem}.territoires-row{display:flex;align-items:center;gap:.4rem;background:#fff;border:1px solid #ccd5da;border-radius:4px;padding:.35rem .5rem;cursor:pointer;color:#163b49}.territoires-row[aria-pressed=true]{border:2px solid #163b49}.territoires-swatch{display:inline-block;width:1em;height:1em;border-radius:2px}#territoires-detail{margin-top:.6rem}#territoires-detail h3{margin:.5rem 0}#territoires-detail p{margin:.3rem 0}#territoires-detail ul{columns:2;padding-left:1.3rem} @media(max-width:600px){#territoires-detail ul{columns:1}}",encoding="utf-8")
    print("G05 : 14 versions, 13 autorités ; site de recette assemblé hors docs :",out)
if __name__=="__main__":main()
