#!/usr/bin/env python3
"""CA02-F05B3A : diagnostic cadastral de Dommerville, sans correction IGN.

Inventorier toutes les sections et tous les préfixes d'Angerville, comparer
les unions et les emprises. Le préfixe 131 est une hypothèse à contrôler,
pas une preuve que les limites de 1957 sont conservées.
"""
import argparse
import collections
import gzip
import hashlib
import itertools
import json
from pathlib import Path

import shapely
from shapely import union_all
from shapely.geometry import shape
from shapely.ops import transform
from shapely.validation import explain_validity
from pyproj import Transformer
from projeter_ca02_f05a import ROOT, require, serial, valid

BASE = "https://cadastre.data.gouv.fr/data/etalab-cadastre/2026-09-01/geojson/communes/91/91016/"
LAYERS = ("communes", "prefixes_sections", "sections")
EXPECTED = {
    "communes":"8be1b5da73029d5c83878faf74190f636b12fdfe7fdb6d6553dbd29bd2df745c",
    "prefixes_sections":"c3771a48aaeb093961302c6c2fda2f3e27ce9b5b0867efe7e762381d62e8f29b",
    "sections":"752610d6cc3a8eb8565b97d07b86c3f2463cf44f9b0bc6de01c2e1ca0161011c",
}
PROJECT = Transformer.from_crs(4326,2154,always_xy=True).transform

def area(g):
    return transform(PROJECT,g).area

def describe(g):
    if g is None:
        return {"valid":False,"status":"NON_CONSTRUCTIBLE"}
    return {"type":g.geom_type,"valid":bool(g.is_valid),"empty":bool(g.is_empty),
            "reason":explain_validity(g),"bounds":list(g.bounds),
            "area_m2":area(g) if valid(g) else None}

def usable(g):
    return g is not None and valid(g)

def difference(g,h):
    if not valid(g) or not valid(h):
        return {"status":"NON_COMPARABLE_INVALIDITE"}
    return {"status":"MESURE","equals":bool(g.equals(h)),
            "g_h_m2":area(g.difference(h)),"h_g_m2":area(h.difference(g)),
            "difference_symetrique_m2":area(g.symmetric_difference(h))}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sources",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely 2.1.2 requis")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca02.f05b3a.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "source":"Cadastre Etalab, PCI DGFiP","edition":"2026-09-01",
            "commune":"91016","ancienne_commune_candidate":"28131",
            "prefixe_hypothese":"131","historical_boundary_certified":False,
            "sources":{},"layers":{},"checks":{},
            "limits":["Les identifiants cadastraux ne prouvent pas la continuité d'une limite administrative.",
                      "Jodainville signalé comme resté en Eure-et-Loir par Loterre; acte original à collationner.",
                      "Aucune insertion du cadastre 2026 dans le fond IGN 2020.",
                      "Le producteur assemble les feuilles sans correction topologique; pas de réparation implicite."]}
    try:
        layers={}
        for layer in LAYERS:
            name=f"cadastre-91016-{layer}.json.gz"
            raw=(a.sources/name).read_bytes()
            report["sources"][layer]={"url":BASE+name,"sha256":hashlib.sha256(raw).hexdigest(),
                                      "octets":len(raw)}
            require(report["sources"][layer]["sha256"]==EXPECTED[layer],"Source différente "+layer)
            fc=json.loads(gzip.decompress(raw))
            require(fc["type"]=="FeatureCollection","Format "+layer)
            rows=[]; diagnostics=[]
            for f in fc["features"]:
                raw_geom=f["geometry"]
                try:
                    g=shape(raw_geom)
                    diag=describe(g)
                except (ValueError,TypeError,shapely.errors.GEOSException) as exc:
                    g=None
                    polys=(raw_geom["coordinates"] if raw_geom["type"]=="MultiPolygon"
                           else [raw_geom["coordinates"]] if raw_geom["type"]=="Polygon" else [])
                    diag={"valid":False,"status":"NON_CONSTRUCTIBLE","error":str(exc),
                          "raw_type":raw_geom["type"],
                          "rings_too_short":[{"polygon_index":i,"ring_index":j,"coordinates":ring}
                             for i,poly in enumerate(polys) for j,ring in enumerate(poly) if len(ring)<4]}
                rows.append((f["properties"],g))
                diagnostics.append({"properties":f["properties"],"geometry":diag})
            require(bool(rows),"Couche vide "+layer)
            layers[layer]=rows
            report["layers"][layer]={"count":len(rows),"features":diagnostics,
                                       "non_constructible":sum(g is None for _,g in rows)}
        sections=collections.defaultdict(list)
        for pr,g in layers["sections"]:
            prefix=pr.get("prefixe")
            require(isinstance(prefix,str) and len(prefix)==3,"Préfixe de section non interprétable")
            sections[prefix].append(g)
        report["checks"]["sections_by_prefix"]={k:{"count":len(gs),
            "all_valid":all(usable(g) for g in gs)} for k,gs in sorted(sections.items())}
        # Prefixes layer fields are recorded without assuming its identifier schema.
        # Only a genuine explicit prefix attribute is eligible for comparison.
        prefixes=collections.defaultdict(list)
        for pr,g in layers["prefixes_sections"]:
            if isinstance(pr.get("prefixe"),str):
                prefixes[pr["prefixe"]].append(g)
        report["checks"]["prefixes_explicit"]={k:len(v) for k,v in sorted(prefixes.items())}
        for k,gs in sorted(sections.items()):
            if all(usable(g) for g in gs):
                merged=union_all(gs)
                report["checks"]["sections_by_prefix"][k]["union"]=describe(merged)
                if k in prefixes and all(usable(g) for g in prefixes[k]):
                    report["checks"]["sections_by_prefix"][k]["comparison_prefix_layer"]=difference(merged,union_all(prefixes[k]))
        allsections=[g for _,g in layers["sections"]]
        communes=[g for _,g in layers["communes"]]
        if all(usable(g) for g in allsections+communes):
            report["checks"]["sections_vs_commune"]=difference(union_all(allsections),union_all(communes))
        report["checks"]["unions_bloquees_par_invalidite"]=[k for k,gs in sorted(sections.items()) if not all(usable(g) for g in gs)]
        report["status"]="INVENTAIRE_CADASTRAL_ACHEVE_NON_VALIDE"
        print(json.dumps(report,ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA02_F05B3A.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
