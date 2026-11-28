#!/usr/bin/env python3
"""Mesurer et tester l'adaptation des sorties G02b au contrat public Lieux.
Jamais de remplacement automatique des fichiers publiés.
"""
import argparse, hashlib, json
from pathlib import Path
from shapely import coverage_is_valid, union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform

ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/"docs/data/lieux-historique"
BLOBS={"departements":"8ced8804e11a64f56bdbb6e6306cef5dbd87fb2e","regions":"715228912b363d0207fe27ca7665b2169ea70b22"}
LIMIT=1050000

def require(ok,msg):
    if not ok: raise ValueError(msg)
def write(path,obj):
    data=(json.dumps(obj,ensure_ascii=False,separators=(",",":"),sort_keys=True)+"\n").encode()
    path.write_bytes(data)
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def valid(gs):
    return all(g.is_valid and not g.is_empty and g.area>0 and g.geom_type in ("Polygon","MultiPolygon") for g in gs)
def read_original(level):
    raw=(SRC/f"{level}-2015.geojson").read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==BLOBS[level],"fond historique modifié")
    return json.loads(raw)
def by_code(fc):
    d={f["properties"]["code"]:f for f in fc["features"]}
    require(len(d)==len(fc["features"]),"doublon")
    return d
def round_geometry(g,digits):
    # Les coordonnées communes sont arrondies de façon identique ; aucun snap
    # ou make_valid. Une variante qui échoue est écartée, pas réparée.
    def fn(x,y,z=None):
        return [round(v,digits) for v in x],[round(v,digits) for v in y]
    return transform(fn,g)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    a=parser.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"sortie interdite/existante")
    a.output.mkdir(parents=True)
    old={l:read_original(l) for l in BLOBS}
    new={l:json.loads((a.input/f"{l}-2015-candidat.geojson").read_text()) for l in BLOBS}
    for l in BLOBS:
        require(set(by_code(old[l]))==set(by_code(new[l])),"codes différents "+l)
        require(new[l]["provenance"]["archive_sha256"]=="7831ad942f3c0646d7b9ebf9ba480dcf746d6f69d46834b38e36fa6681c1060e","archive source")
    d={c:shape(f["geometry"]) for c,f in by_code(new["departements"]).items()}
    oldr=by_code(old["regions"])
    oldd=by_code(old["departements"])
    require(valid(list(d.values())) and coverage_is_valid(list(d.values())),"G02b départements")
    report={"status":"DIAGNOSTIC_NON_PUBLIABLE","old_bytes":{l:(SRC/f"{l}-2015.geojson").stat().st_size for l in BLOBS},"limit_per_file":LIMIT,"variants":[]}
    for digits in [None,7,6,5]:
        label="full" if digits is None else str(digits)
        ds=d if digits is None else {c:round_geometry(g,digits) for c,g in d.items()}
        ok=valid(list(ds.values()))
        edges=bool(coverage_is_valid(list(ds.values()))) if ok else False
        row={"digits":digits,"department_valid":ok,"coverage_edges_valid":edges}
        if not (ok and edges):
            row["status"]="REFUSE_TOPOLOGIE"
            report["variants"].append(row)
            continue
        rs={c:union_all([ds[k] for k in sorted(f["properties"]["departements"])]) for c,f in oldr.items()}
        rg=list(rs.values())
        if not valid(rg) or not coverage_is_valid(rg):
            row["status"]="REFUSE_REGIONS"
            report["variants"].append(row)
            continue
        require(union_all(list(ds.values())).symmetric_difference(union_all(rg)).area<=1e-10,"couverture")
        for l,geoms,of in [("departements",ds,oldd),("regions",rs,oldr)]:
            p=dict(old[l]["provenance"])
            p.pop("precision_coordonnees_degres",None)
            p.update({"usage":"affichage seulement, simplification topologique commune 100 m","method":"coverage_simplify Visvalingam-Whyatt en Lambert-93, puis reprojection et unions","archive_sha256":new[l]["provenance"]["archive_sha256"],"precision_coordonnees_degres":None if digits is None else 10**(-digits),"statut_recette":"CANDIDAT_NON_PUBLIABLE"})
            fc={"type":"FeatureCollection","provenance":p,"features":[{"type":"Feature","properties":of[c]["properties"],"geometry":mapping(geoms[c])} for c in sorted(geoms)]}
            # Contrat documentaire exact conservé.
            require({c:f["properties"] for c,f in by_code(fc).items()}=={c:f["properties"] for c,f in of.items()},"propriétés")
            row[l]=write(a.output/f"{l}-2015-{label}.geojson",fc)
        row["status"]="COMPATIBLE_BUDGET" if all(row[l]["bytes"]<LIMIT for l in BLOBS) else "DEPASSEMENT_BUDGET"
        row["max_rounding_difference_deg2"]=max(ds[c].symmetric_difference(d[c]).area for c in ds)
        report["variants"].append(row)
    write(a.output/"rapport-g04-compatibilite.json",report)
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    main()
