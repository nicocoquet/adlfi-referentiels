#!/usr/bin/env python3
"""G01 : union des régions métropolitaines 2026, sans modification de docs/."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import shapely
from shapely.geometry import shape, mapping
from shapely import union_all, orient_polygons, normalize

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "docs/data/lieux-historique/regions-2026.geojson"
REGISTRY = ROOT / "recette/territoires/lot01-ressorts-candidates-v01.json"
SOURCE_BLOB = "2107000d476c95ec0ec56ffab20e29164d49b479"
REGISTRY_BLOB = "76fd4ec932d711c526729d74a4c55a99c87b379a"
EXPECTED = {
    "ctra-centre-nord": ("ORG-0764", {"11","24","32"}),
    "ctra-est": ("ORG-0765", {"27","44"}),
    "ctra-sud-est": ("ORG-0766", {"84","93","94"}),
    "ctra-sud-ouest": ("ORG-0767", {"75","76"}),
    "ctra-ouest": ("ORG-0768", {"28","52","53"}),
}
METRO = set().union(*(codes for _, codes in EXPECTED.values()))
DROM = {"01","02","03","04","06"}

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
    require(src["type"] == "FeatureCollection" and p["schema"] == "adlfi.lieux.contours.administratifs_2026.v1" and p["edition_contours"] == "2026-05-04" and p["generalisation_m"] == 100, "Provenance du fond")
    regions = {}
    for f in src["features"]:
        prop = f["properties"]
        code = prop["code"]
        require(code not in regions and prop["annee"] == 2026 and prop["niveau"] == "region" and prop["date_reference_COG"] == "2026-01-01", f"Région source : {code}")
        regions[code] = f
    require(set(regions) == METRO | DROM and len(regions) == 18, "Couverture source")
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
    require(len(versions) == 5 and {v["territory_key"] for v in versions} == set(EXPECTED), "Versions CTRA métropolitaines")
    features, geoms, rows, used = [], {}, [], []
    for v in sorted(versions,key=lambda v:ts[v["territory_key"]]["authority_id_candidate"]):
        k=v["territory_key"]
        t=ts[k]
        ident, expected=EXPECTED[k]
        require(t["authority_id_candidate"] == ident and t["family"] == "CTRA" and v["status"] == "composition_reglementaire_attestee", f"Autorité/ressort : {k}")
        codes=[m["code"] for m in v["members"]]
        require(len(codes)==len(expected) and set(codes)==expected, f"Composition : {k}")
        require(all(m["level"]=="region" and m["reference_year"]==2026 and m["label"]==regions[m["code"]]["properties"]["nom"] for m in v["members"]), f"Références : {k}")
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
            "label":t["label"],"family":"CTRA","members_cog":sorted(codes),
            "valid_from":v["interval"]["from"],"valid_to_exclusive":v["interval"]["to_exclusive"],
            "geometry_reference_date":"2026-01-01","geometry_edition":"2026-05-04",
            "geometry_status":"reference_2026","generalisation_m":100
        },"geometry":geom})
        rows.append({"key":k,"codes":sorted(codes),"geometry_type":rt.geom_type,"polygon_parts":len(rt.geoms) if rt.geom_type=="MultiPolygon" else 1,"area_deg2":rt.area,"symmetric_difference_deg2":missing})
    require(len(used)==13 and set(used)==METRO,"Affectation unique des 13 régions")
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
        "status":"NON_VALIDE_NON_PUBLIABLE","schema":"adlfi.recette.territoires.g01.v1",
        "source_path":str(SOURCE.relative_to(ROOT)),"source_git_blob":SOURCE_BLOB,"source_sha256":src_sha,
        "registry_git_blob":REGISTRY_BLOB,"registry_sha256":reg_sha,
        "source_provenance":p,"method":"union Shapely/GEOS, sans nouvelle réparation, simplification ou arrondi",
        "shapely":shapely.__version__,"geos":shapely.geos_version_string,
        "scope":"13 régions métropolitaines uniquement ; contours de référence 2026"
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
    for name,obj in [("ctra-metropole-reference-2026.geojson",fc),("rapport-g01.json",report)]:
        (dest/name).write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
    print("G01 OK : 5 ressorts / 13 régions ; écart de couverture",report["coverage_symmetric_difference_deg2"])
    print("Sortie candidate :",dest)

if __name__=="__main__":
    main()
