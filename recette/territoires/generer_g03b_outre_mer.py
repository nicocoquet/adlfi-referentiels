#!/usr/bin/env python3
"""G03b : contours de référence 2026 des collectivités 977/978, puis trois états.
Pas d'assimilation des codes d'application à des communes juridiques.
"""
import argparse, gzip, hashlib, itertools, json, unicodedata
from pathlib import Path
import shapely
from shapely import union_all, normalize, orient_polygons
from shapely.geometry import shape, mapping

ROOT=Path(__file__).resolve().parents[2]
# Empreinte de l'archive géométrique Etalab, distincte de l'audit COG.
ARCHIVE_SHA="4530cbf87a3af387c2da95935376f74b93eabd0a7595eacc5b7e0ed94a0b3778"
BLOBS={
    "docs/data/lieux-historique/regions-2026.geojson":"2107000d476c95ec0ec56ffab20e29164d49b479",
    "docs/data/lieux-outremer/contours-communes-spm-2026.geojson":"02baee509597402c9f82f61728d6da0017236690",
    "docs/data/lieux-outremer/recherche-2026.json":"ae48dc4b906ddf079e22680b2513d3aa93b111ec",
    "docs/data/lieux-antilles-collectivites-2007/chronologie-cog-juridique-2026.json":"4bf97c66e30709c1ff77a43af970bb540788717c",
    "recette/territoires/lot01-ressorts-candidates-v01.json":"76fd4ec932d711c526729d74a4c55a99c87b379a",
}
DROM={"01","02","03","04","06"}
COM={"977":("97701","Saint-Barthélemy"),"978":("97801","Saint-Martin")}
TOL=1e-10
def require(ok,msg):
    if not ok: raise ValueError(msg)
def load(path):
    raw=(ROOT/path).read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==BLOBS[path],"blob modifié : "+path)
    return json.loads(raw)
def valid(g,label):
    require(g.geom_type in ("Polygon","MultiPolygon") and g.is_valid and not g.is_empty and g.area>0,label)
def dissolve(gs):
    return orient_polygons(normalize(union_all(gs)))
def norm(s):
    return "".join(x for x in unicodedata.normalize("NFD",s.casefold()) if not unicodedata.combining(x))
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    a=parser.parse_args()
    dest=a.output.resolve()
    require(not dest.is_relative_to((ROOT/"docs").resolve()) and not dest.exists(),"sortie interdite/existante")
    require(shapely.__version__=="2.1.2","Shapely")
    raw=a.archive.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA,"archive Etalab différente")
    src=json.loads(gzip.decompress(raw))
    r,s,idx,chrono,reg=[load(k) for k in BLOBS]
    require(idx["cog_ref"]=="2026-01-01" and idx["edition_geom"]=="2026-05-04","index")
    lookup=dict(idx["autres"])
    require(r["provenance"]["edition_contours"]=="2026-05-04" and r["provenance"]["generalisation_m"]==100,"fond DROM")
    require(s["provenance"]["edition_geometrie"]=="2026-05-04" and s["provenance"]["generalisation_m"]==100,"fond SPM")
    components={}
    for f in r["features"]:
        c=f["properties"]["code"]
        if c in DROM:
            require(c not in components,"doublon DROM")
            components[c]=shape(f["geometry"])
    require(set(components)==DROM,"5 DROM")
    spm={f["properties"]["code"]:shape(f["geometry"]) for f in s["features"]}
    require(len(s["features"])==2 and set(spm)=={"97501","97502"},"SPM")
    components["975"]=dissolve([spm[k] for k in sorted(spm)])
    wanted={x[0] for x in COM.values()}
    extracted={}
    for f in src["features"]:
        p=f.get("properties") or {}
        c=str(p.get("code") or "")
        if c in wanted:
            require(c not in extracted,"doublon "+c)
            extracted[c]=f
    require(set(extracted)==wanted,"codes d'application absents de l'archive : "+repr(sorted(wanted-set(extracted))))
    features=[]
    for c,(app,name) in sorted(COM.items()):
        require(lookup.get("COMER:COM:"+app)==name and lookup.get("COMER:TERRITOIRE:"+c)==name,"index COG "+c)
        rel=[x for x in chrono["relations"] if x["collectivite"]["code"]==c and x["code_cinq_positions"]["code"]==app]
        require(len(rel)==1 and rel[0]["code_cinq_positions"]["type"]=="CODE_APPLICATION_5_POSITIONS_NON_COMMUNE","relation COG "+c)
        f=extracted[app]
        p=f["properties"]
        require(norm(str(p.get("nom") or ""))==norm(name),"libellé source "+app)
        g=shape(f["geometry"])
        valid(g,c)
        x0,y0,x1,y1=g.bounds
        if c=="977":
            require(-63.2<x0<x1<-62.65 and 17.7<y0<y1<18.03,"emprise Saint-Barthélemy")
        else:
            require(-63.3<x0<x1<-62.8 and 17.95<y0<y1<18.3,"emprise Saint-Martin")
        components[c]=g
        features.append({"type":"Feature","id":c,"properties":{"code":c,"nom":name,"niveau":"collectivite_outre_mer","ref_cog":"COMER:TERRITOIRE:"+c,"code_application_source":app,"type_code_application":"CODE_APPLICATION_5_POSITIONS_NON_COMMUNE","geometry_reference_date":"2026-01-01","geometry_status":"reference_2026","edition_geometrie":"2026-05-04","limite_juridique_homologuee":False},"geometry":mapping(g)})
    require(set(components)==DROM|{"975","977","978"},"8 territoires")
    for k,g in components.items(): valid(g,k)
    overlaps=[]
    for (a,g),(b,h) in itertools.combinations(sorted(components.items()),2):
        ar=g.intersection(h).area
        require(ar<=TOL,"recouvrement "+a+"/"+b)
        overlaps.append({"a":a,"b":b,"area_deg2":ar})
    ts={t["key"]:t for t in reg["territories"]}
    versions=[v for v in reg["versions"] if v["territory_key"] in ("cira-outre-mer","ctra-outre-mer")]
    require(len(versions)==3,"trois versions")
    results=[]
    for v in sorted(versions,key=lambda v:v["key"]):
        codes=[m["code"] for m in v["members"]]
        expected=DROM|{"975","977","978"} if v["key"]!="cira-outre-mer-v1" else {"01","02","03","04"}
        require(set(codes)==expected and len(codes)==len(expected),"composition "+v["key"])
        g=dissolve([components[c] for c in sorted(codes)])
        valid(g,v["key"])
        require(g.symmetric_difference(union_all([components[c] for c in sorted(codes)])).area<=TOL,"union")
        t=ts[v["territory_key"]]
        results.append({"type":"Feature","id":v["key"],"properties":{"version_key":v["key"],"territory_key":v["territory_key"],"authority_id_candidate":t["authority_id_candidate"],"label":t["label"],"family":t["family"],"members":sorted(codes),"geometry_reference_date":"2026-01-01","geometry_status":"reference_2026","valid_from":v["interval"]["from"],"valid_to_exclusive":v["interval"]["to_exclusive"]},"geometry":mapping(g)})
    prov={"status":"CANDIDAT_NON_PUBLIABLE","source_archive_sha256":ARCHIVE_SHA,"source_url":"https://etalab-datasets.geo.data.gouv.fr/contours-administratifs/2026/geojson/communes-100m.geojson.gz","source_blobs":BLOBS,"cog_ref":"2026-01-01","edition":"2026-05-04","generalisation_m":100,"note":"Contours de référence 2026, pas des restitutions historiques ni de limites homologuées ; aucune attribution ARK nouvelle."}
    report={"status":"CANDIDAT_NON_PUBLIABLE","collectivites":[f["properties"] for f in features],"components":sorted(components),"versions":[f["properties"] for f in results],"overlaps":overlaps}
    dest.mkdir(parents=True)
    for name,obj in [("contours-collectivites-antilles-2026-candidat.geojson",{"type":"FeatureCollection","provenance":prov,"features":features}),("commissions-outre-mer-reference-2026.geojson",{"type":"FeatureCollection","provenance":prov,"features":results}),("rapport-g03b.json",report)]:
        (dest/name).write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    main()
