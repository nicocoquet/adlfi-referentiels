#!/usr/bin/env python3
"""G03a : qualifier les composants ultramarins disponibles, sans publier un ressort incomplet."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
from shapely import union_all, normalize, orient_polygons
from shapely.geometry import shape, mapping
import shapely

ROOT=Path(__file__).resolve().parents[2]
SOURCES={
    "docs/data/lieux-historique/regions-2026.geojson":"2107000d476c95ec0ec56ffab20e29164d49b479",
    "docs/data/lieux-outremer/contours-communes-spm-2026.geojson":"02baee509597402c9f82f61728d6da0017236690",
    "recette/territoires/lot01-ressorts-candidates-v01.json":"76fd4ec932d711c526729d74a4c55a99c87b379a",
}
DROM={"01","02","03","04","06"}
MISSING={"977","978"}
TOL=1e-10

def require(test,msg):
    if not test:
        raise ValueError(msg)

def load(path):
    raw=(ROOT/path).read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==SOURCES[path],"source modifiée")
    return json.loads(raw)

def valid(g,label):
    require(g.geom_type in ("Polygon","MultiPolygon") and g.is_valid and not g.is_empty and g.area>0,label)
    x0,y0,x1,y1=g.bounds
    require(-180<=x0<=x1<=180 and -90<=y0<=y1<=90,label)

def dissolve(gs):
    return orient_polygons(normalize(union_all(gs)))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    dest=parser.parse_args().output.resolve()
    require(not dest.is_relative_to((ROOT/"docs").resolve()) and not dest.exists(),"sortie interdite ou existante")
    require(shapely.__version__=="2.1.2","version Shapely")
    r,s,reg=[load(p) for p in SOURCES]
    require(r["provenance"]["edition_contours"]=="2026-05-04" and r["provenance"]["generalisation_m"]==100,"fond DROM")
    require(s["provenance"]["edition_geometrie"]=="2026-05-04" and s["provenance"]["generalisation_m"]==100,"fond SPM")
    components={}
    source_codes={}
    for f in r["features"]:
        p=f["properties"]
        c=p["code"]
        if c in DROM:
            require(c not in components and p["annee"]==2026,"DROM")
            components[c]=shape(f["geometry"])
            source_codes[c]=[c]
    require(set(components)==DROM,"5 DROM")
    spm={}
    for f in s["features"]:
        c=f["properties"]["code"]
        require(c not in spm,"doublon SPM")
        spm[c]=shape(f["geometry"])
        valid(spm[c],c)
    require(set(spm)=={"97501","97502"},"2 communes SPM")
    require(spm["97501"].intersection(spm["97502"]).area<=TOL,"recouvrement SPM")
    components["975"]=dissolve([spm[k] for k in sorted(spm)])
    source_codes["975"]=sorted(spm)
    for k,g in components.items():
        valid(g,k)
    overlaps=[]
    for (a,g),(b,h) in itertools.combinations(sorted(components.items()),2):
        ar=g.intersection(h).area
        require(ar<=TOL,"recouvrement "+a+"/"+b)
        overlaps.append({"a":a,"b":b,"area_deg2":ar})
    features=[]
    for c,g in sorted(components.items()):
        features.append({"type":"Feature","id":c,"properties":{"code":c,"level":"region" if c in DROM else "collectivite_outre_mer","source_codes":source_codes[c],"geometry_reference_date":"2026-01-01","geometry_status":"reference_2026","edition":"2026-05-04"},"geometry":mapping(g)})
    versions=[v for v in reg["versions"] if v["territory_key"] in ("cira-outre-mer","ctra-outre-mer")]
    require(len(versions)==3,"trois versions")
    statuses=[]
    complete=[]
    for v in sorted(versions,key=lambda v:v["key"]):
        codes=[m["code"] for m in v["members"]]
        require(len(set(codes))==len(codes),"doublon composant")
        missing=sorted(set(codes)-set(components))
        require(set(missing)<=MISSING,"composant inattendu")
        statuses.append({"version":v["key"],"required":sorted(codes),"missing":missing,"complete":not missing})
        if not missing:
            g=dissolve([components[c] for c in sorted(codes)])
            valid(g,v["key"])
            complete.append({"type":"Feature","id":v["key"],"properties":{"version_key":v["key"],"members":sorted(codes),"geometry_status":"reference_2026","geometry_reference_date":"2026-01-01","valid_from":v["interval"]["from"],"valid_to_exclusive":v["interval"]["to_exclusive"]},"geometry":mapping(g)})
    require(len(complete)==1 and set(complete[0]["properties"]["members"])=={"01","02","03","04"},"seul premier état complet attendu")
    provenance={"status":"NON_VALIDE_NON_PUBLIABLE","source_blobs":SOURCES,"note":"Références 2026 uniquement, aucune restitution historique ; absence de 977 et 978 ; aucune géométrie des états incomplets."}
    report={"status":"G03A_DIAGNOSTIC_NON_PUBLIABLE","components_available":sorted(components),"components_missing":sorted(MISSING),"versions":statuses,"pairwise_overlaps":overlaps}
    dest.mkdir(parents=True)
    for name,obj in [("composants-outre-mer-reference-2026.geojson",{"type":"FeatureCollection","provenance":provenance,"features":features}),("cira-outre-mer-premier-etat-reference-2026.geojson",{"type":"FeatureCollection","provenance":provenance,"features":complete}),("rapport-g03a.json",report)]:
        (dest/name).write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,sort_keys=True))
if __name__=="__main__":
    main()
