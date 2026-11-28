#!/usr/bin/env python3
"""Diagnostic G02 des fonds de Lieux 2015. Ne corrige ni ne publie de géométrie."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
from shapely import union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    "regions": "715228912b363d0207fe27ca7665b2169ea70b22",
    "departements": "8ced8804e11a64f56bdbb6e6306cef5dbd87fb2e",
}
GROUPS = {
    "centre-nord": ["11","22","24","31"],
    "est": ["21","26","41","42","43"],
    "centre-est": ["82","83"],
    "sud-est": ["91","93","94"],
    "sud-ouest": ["54","72","73","74"],
    "ouest": ["23","25","52","53"],
}
REG_TO_CIRA = {c:k for k,cs in GROUPS.items() for c in cs}
PROJ = Transformer.from_crs(4326,2154,always_xy=True).transform

def require(test, msg):
    if not test:
        raise ValueError(msg)

def load(level):
    path = ROOT / f"docs/data/lieux-historique/{level}-2015.geojson"
    raw=path.read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==SOURCES[level],"source modifiée")
    data=json.loads(raw)
    require(data["provenance"]["edition_IGN"]=="2015-03-04","édition")
    result={}
    for f in data["features"]:
        p=f["properties"]
        c=p["code"]
        g=shape(f["geometry"])
        require(c not in result and p["annee"]==2015 and g.is_valid and not g.is_empty,"entité invalide "+c)
        result[c]=(p,g)
    return result

def area(g):
    return transform(PROJ,g).area

def pairs(geoms, parent):
    rows=[]
    features=[]
    for (a,g),(b,h) in itertools.combinations(sorted(geoms.items()),2):
        if not g.intersects(h):
            continue
        inter=g.intersection(h)
        if inter.area<=0:
            continue
        row={"a":a,"b":b,"cira_a":parent[a],"cira_b":parent[b],"area_deg2":inter.area,"area_m2_approx":area(inter)}
        rows.append(row)
        features.append({"type":"Feature","properties":row,"geometry":mapping(inter)})
    return rows,features

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    dest=parser.parse_args().output.resolve()
    require(not dest.is_relative_to((ROOT/"docs").resolve()) and not dest.exists(),"sortie interdite ou existante")
    r,d=load("regions"),load("departements")
    require(len(r)==22 and len(d)==96 and set(r)==set(REG_TO_CIRA),"effectifs COG")
    require(all(p["code_region_parent"] in r for p,g in d.values()),"rattachement")
    rg={c:g for c,(p,g) in r.items()}
    dg={c:g for c,(p,g) in d.items()}
    parents={c:p["code_region_parent"] for c,(p,g) in d.items()}
    rd={}
    for c,(p,g) in r.items():
        members={k for k,v in parents.items() if v==c}
        require(members==set(p["departements"]),"composition "+c)
        rd[c]=union_all([dg[k] for k in sorted(members)])
    rr,rf=pairs(rg,REG_TO_CIRA)
    dr,df=pairs(dg,{k:REG_TO_CIRA[v] for k,v in parents.items()})
    ur,uf=pairs(rd,REG_TO_CIRA)
    diffs=[{"region":c,"difference_symetrique_m2_approx":area(rg[c].symmetric_difference(rd[c]))} for c in sorted(r)]
    report={"status":"DIAGNOSTIC_NON_PUBLIABLE","source_blobs":SOURCES,
        "area_note":"Intersection calculée en WGS84 ; aire approximative du résultat en Lambert-93. Aucune valeur juridique.",
        "regions_publiees":rr,"departements_publies":dr,"regions_recomposees_depuis_departements":ur,
        "differences_regions_publiees_vs_recomposees":diffs,
        "counts":{"region_overlaps":len(rr),"region_cross_cira":sum(x["cira_a"]!=x["cira_b"] for x in rr),
                  "department_overlaps":len(dr),"department_cross_cira":sum(x["cira_a"]!=x["cira_b"] for x in dr),
                  "recomposed_region_overlaps":len(ur),"recomposed_cross_cira":sum(x["cira_a"]!=x["cira_b"] for x in ur)}}
    dest.mkdir(parents=True)
    for name,obj in [("rapport-g02-diagnostic.json",report),("recouvrements-regions.geojson",{"type":"FeatureCollection","features":rf}),("recouvrements-departements.geojson",{"type":"FeatureCollection","features":df}),("recouvrements-regions-recomposees.geojson",{"type":"FeatureCollection","features":uf})]:
        (dest/name).write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,sort_keys=True))

if __name__=="__main__":
    main()
