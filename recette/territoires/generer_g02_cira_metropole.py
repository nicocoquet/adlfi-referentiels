#!/usr/bin/env python3
"""G02 : union des régions métropolitaines 2015, sans modification de docs/."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import shapely
from shapely.geometry import shape, mapping
from shapely import union_all, orient_polygons, normalize

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "docs/data/lieux-historique/regions-2015.geojson"
REGISTRY = ROOT / "recette/territoires/lot01-ressorts-candidates-v01.json"
SOURCE_BLOB = "715228912b363d0207fe27ca7665b2169ea70b22"
REGISTRY_BLOB = "76fd4ec932d711c526729d74a4c55a99c87b379a"
EXPECTED = {
    "cira-centre-nord": ("ORG-0757", {"11","22","24","31"}),
    "cira-est": ("ORG-0758", {"21","26","41","42","43"}),
    "cira-centre-est": ("ORG-0759", {"82","83"}),
    "cira-sud-est": ("ORG-0760", {"91","93","94"}),
    "cira-sud-ouest": ("ORG-0761", {"54","72","73","74"}),
    "cira-ouest": ("ORG-0762", {"23","25","52","53"}),
}
METRO = set().union(*(codes for _, codes in EXPECTED.values()))

def require(ok, message):
    if not ok:
        raise ValueError(message)

def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

def read_pinned(path, blob):
    b = path.read_bytes()
    require(git_blob(b) == blob, f"Source différente du blob contrôlé : {path}")
    return json.loads(b), hashlib.sha256(b).hexdigest()

def valid(g, label):
    require(g.geom_type in ("Polygon","MultiPolygon") and g.is_valid and not g.is_empty and g.area > 0, f"Géométrie invalide : {label}")
    x0,y0,x1,y1 = g.bounds
    require(-180 <= x0 <= x1 <= 180 and -90 <= y0 <= y1 <= 90, f"Coordonnées hors WGS84 : {label}")

def generate():
    require(shapely.__version__ == "2.1.2", "Utiliser Shapely 2.1.2")
    src, src_sha = read_pinned(SOURCE, SOURCE_BLOB)
    reg, reg_sha = read_pinned(REGISTRY, REGISTRY_BLOB)
    p = src["provenance"]
    require(src["type"] == "FeatureCollection" and p["schema"] == "adlfi.lieux.contours.historiques.v1" and p["edition_IGN"] == "2015-03-04" and p["cog_au_premier_janvier"] == "2015" and p["precision_coordonnees_degres"] == 0.00001, "Provenance du fond")
    regions = {}
    for f in src["features"]:
        prop = f["properties"]
        code = prop["code"]
        require(code not in regions and prop["annee"] == 2015 and prop["niveau"] == "region", f"Région source : {code}")
        regions[code] = f
    require(set(regions) == METRO and len(regions) == 22, "Couverture source")
    source_geoms = {c: shape(regions[c]["geometry"]) for c in sorted(METRO)}
    for c,g in source_geoms.items():
        valid(g,c)
    ref = union_all(list(source_geoms.values()))
    valid(ref,"union source")
    # Tolérance numérique, non correction : en degrés carrés (diagnostic topologique).
    # Les écarts mesurés sont consignés sans arrondi ; aucun buffer/snap/make_valid.
    tol = 1e-10
    source_overlap = []
    for (a,g),(b,h) in itertools.combinations(source_geoms.items(),2):
        area = g.intersection(h).area
        if area > 0:
            source_overlap.append({"a":a,"b":b,"area_deg2":area})
        require(area <= tol, f"Recouvrement régional source : {a}/{b} : {area}")
    ts = {t["key"]:t for t in reg["territories"]}
    require(len(ts) == len(reg["territories"]), "Clés ressort dupliquées")
    versions = [v for v in reg["versions"] if v["territory_key"] in EXPECTED]
    require(len(versions) == 6 and {v["territory_key"] for v in versions} == set(EXPECTED), "Versions CIRA métropolitaines")
    features, geoms, rows, used = [], {}, [], []
    for v in sorted(versions,key=lambda v:ts[v["territory_key"]]["authority_id_candidate"]):
        k=v["territory_key"]
        t=ts[k]
        ident, expected=EXPECTED[k]
        require(t["authority_id_candidate"] == ident and t["family"] == "CIRA" and v["status"] == "composition_reglementaire_attestee", f"Autorité/ressort : {k}")
        codes=[m["code"] for m in v["members"]]
        require(len(codes)==len(expected) and set(codes)==expected, f"Composition : {k}")
        require(all(m["level"]=="region" and m["reference_year"]==2015 and m["label"]==regions[m["code"]]["properties"]["nom"] for m in v["members"]), f"Références : {k}")
        used.extend(codes)
        g=orient_polygons(normalize(union_all([source_geoms[c] for c in sorted(codes)])))
        valid(g,k)
        geom=mapping(g)
        rt=shape(json.loads(json.dumps(geom)))
        valid(rt,k+" sérialisé")
        require(g.equals(rt), f"Sérialisation : {k}")
        missing=max(rt.symmetric_difference(union_all([source_geoms[c] for c in sorted(codes)])).area,0)
        require(missing<=tol, f"Écart à la composition : {k}")
        geoms[k]=rt
        features.append({"type":"Feature","id":v["key"],"properties":{
            "territory_key":k,"version_key":v["key"],"authority_id_candidate":ident,
            "label":t["label"],"family":"CIRA","members_cog":sorted(codes),
            "valid_from":v["interval"]["from"],"valid_to_exclusive":v["interval"]["to_exclusive"],
            "geometry_reference_date":"2015-01-01","geometry_edition":"2015-03-04",
            "geometry_status":"reference_2015","generalisation_m":100
        },"geometry":geom})
        rows.append({"key":k,"codes":sorted(codes),"geometry_type":rt.geom_type,"polygon_parts":len(rt.geoms) if rt.geom_type=="MultiPolygon" else 1,"area_deg2":rt.area,"symmetric_difference_deg2":missing})
    require(len(used)==22 and set(used)==METRO,"Affectation unique des 22 régions")
    overlaps=[]
    for (a,g),(b,h) in itertools.combinations(geoms.items(),2):
        area=g.intersection(h).area
        overlaps.append({"a":a,"b":b,"area_deg2":area})
        require(area<=tol,f"Recouvrement : {a}/{b} : {area}")
    merged=union_all(list(geoms.values()))
    valid(merged,"union des ressorts")
    diff=merged.symmetric_difference(ref).area
    require(diff<=tol,f"Écart de couverture : {diff}")
    fc={"type":"FeatureCollection","provenance":{
        "status":"NON_VALIDE_NON_PUBLIABLE","schema":"adlfi.recette.territoires.g02.v1",
        "source_path":str(SOURCE.relative_to(ROOT)),"source_git_blob":SOURCE_BLOB,"source_sha256":src_sha,
        "registry_git_blob":REGISTRY_BLOB,"registry_sha256":reg_sha,
        "source_provenance":p,"method":"union Shapely/GEOS, sans nouvelle réparation, simplification ou arrondi",
        "shapely":shapely.__version__,"geos":shapely.geos_version_string,
        "scope":"22 régions métropolitaines uniquement ; contours de référence 2015, non rétroprojetés comme limites historiques 1994–2014 ni assimilés au fond 2016–2017"
    },"features":features}
    report={"status":"RECETTE_TOPOLOGIQUE_OK_NON_PUBLIABLE","source_sha256":src_sha,
        "registry_sha256":reg_sha,"features":len(features),"regions":len(used),"source_overlap":source_overlap,
        "pairwise_overlaps":overlaps,"coverage_symmetric_difference_deg2":diff,"tolerance_deg2":tol,
        "area_unit_note":"degrés carrés, diagnostic numérique uniquement ; pas de superficie physique",
        "territories":rows}
    return fc,report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    dest=a.output.resolve()
    require(not dest.is_relative_to((ROOT/"docs").resolve()),"Sortie interdite dans docs/")
    require(not dest.exists(),"Dossier de sortie déjà existant")
    fc,report=generate()
    dest.mkdir(parents=True)
    for name,obj in [("cira-metropole-reference-2015.geojson",fc),("rapport-g02.json",report)]:
        (dest/name).write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
    print("G02 OK : 6 ressorts / 22 régions ; écart de couverture",report["coverage_symmetric_difference_deg2"])
    print("Sortie candidate :",dest)

if __name__=="__main__":
    main()
