#!/usr/bin/env python3
"""G07.2 : géométries annuelles CTRA métropolitaines, hors publication."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import shapely
from shapely import coverage_is_valid, normalize, orient_polygons, union_all
from shapely.geometry import mapping, shape
from generer_g01_ctra_metropole import ROOT, EXPECTED, METRO, DROM, require, read_pinned, valid

BLOBS = {
    2018: "f70ae3f22518096ea11d283dcfe99b97d6cf00b1",
    2019: "71b4180fe6ad4d34dcc79173a37bacb978af33b4",
    2021: "5ef771d91d7cd2183172e7cf17af00630d9bd870",
    2022: "e37e081c82a9847d61f756c3f45151500cfed0ba",
    2023: "0e074f7a2a273e68f86228a64b7e54639f41964f",
    2024: "ebbb1840288de34ef9ef98c5b3635d8d44be5ff1",
    2025: "b52591dec0d7b08f1a67ecb33ea36460fce904f8",
}
REGISTRY_BLOB = "937808eba90e8bdbc9348639a5ce6a61c04fa606"
AUDIT_BLOB = "972defcaa07c8340bdccdab045b6ba3d71c9c657"
AUDIT_COMMIT = "6c0d5766fb6dc3166bffd633b5acff792f8a96c2"
TOL = 1e-10

def dump(path, obj):
    data = (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    path.write_bytes(data)
    return {"file": path.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def check_coverage(geoms, label):
    for k,g in geoms.items():
        valid(g, f"{label}/{k}")
    require(bool(coverage_is_valid(list(geoms.values()))), f"Arêtes de couverture : {label}")
    overlaps = []
    for (a,g),(b,h) in itertools.combinations(geoms.items(),2):
        area = g.intersection(h).area
        require(area == 0, f"Recouvrement {label} {a}/{b}: {area}")
        overlaps.append(area)
    return max(overlaps, default=0)

def generate_year(year, registry, registry_sha):
    date = f"{year}-01-01"
    path = ROOT / f"docs/data/lieux-historique/regions-{year}.geojson"
    src, sha = read_pinned(path, BLOBS[year])
    p = src["provenance"]
    require(src["type"] == "FeatureCollection" and p["schema"] == "adlfi.lieux.contours.annuels.v1"
            and int(p["annee_geometrie"]) == year and int(p["cog_au_premier_janvier"]) == year
            and p["generalisation_m"] == 100, f"Provenance {year}")
    regions = {}
    for f in src["features"]:
        q = f["properties"]
        code = q["code"]
        require(code not in regions and q["annee"] == year and q["annee_geometrie"] == year
                and q["niveau"] == "region" and q["date_reference_COG"] == date,
                f"Composant {year}/{code}")
        regions[code] = f
    require(set(regions) == METRO | DROM, f"Couverture régionale {year}")
    source_geoms = {c: shape(regions[c]["geometry"]) for c in sorted(METRO)}
    source_overlap = check_coverage(source_geoms, f"régions {year}")
    ts = {t["key"]: t for t in registry["territories"]}
    active = [v for v in registry["versions"] if v["interval"]["from"] <= date
              and (not v["interval"]["to_exclusive"] or date < v["interval"]["to_exclusive"])]
    versions = [v for v in active if v["territory_key"] in EXPECTED]
    require(len(versions) == 5 and {v["territory_key"] for v in versions} == set(EXPECTED),
            f"Versions réglementaires {year}")
    features, rows, used, geoms, bindings = [], [], [], {}, []
    product_key = f"g07-ctra-{year}"
    for v in sorted(versions, key=lambda x:x["key"]):
        k = v["territory_key"]
        t = ts[k]
        ident, expected = EXPECTED[k]
        codes = sorted(m["code"] for m in v["members"])
        require(t["authority_id"] == ident and t["family"] == "CTRA"
                and v["status"] == "composition_reglementaire_attestee"
                and len(codes) == len(expected) and set(codes) == expected
                and all(m["scheme"] == "COG" and m["level"] == "region" for m in v["members"]),
                f"Composition {year}/{k}")
        used.extend(codes)
        ref = union_all([source_geoms[c] for c in codes])
        g = orient_polygons(normalize(ref))
        geom = mapping(g)
        rt = shape(json.loads(json.dumps(geom, allow_nan=False)))
        valid(rt, k)
        diff = rt.symmetric_difference(ref).area
        require(rt.equals(g) and diff <= TOL, f"Écart {year}/{k}: {diff}")
        geoms[k] = rt
        features.append({"type":"Feature","id":v["key"],"properties":{
            "territory_key":k,"version_key":v["key"],"authority_id":ident,"label":t["label"],
            "family":"CTRA","members_cog":codes,"valid_from":v["interval"]["from"],
            "valid_to_exclusive":v["interval"]["to_exclusive"],
            "geometry_reference_date":date,"geometry_edition":str(year),
            "geometry_edition_precision":"year","geometry_status":"contour_cartographique_de_reference",
            "historical_boundary_certified":False,"generalisation_m":100
        },"geometry":geom})
        rows.append({"version_key":v["key"],"codes":codes,
                     "source_labels":[regions[c]["properties"]["nom"] for c in codes],
                     "symmetric_difference_deg2":diff})
        bindings.append({"version_key":v["key"],"product_key":product_key,
                         "reference_date":date,"geometry_edition":str(year),
                         "geometry_edition_precision":"year",
                         "geometry_status":"contour_cartographique_de_reference",
                         "historical_boundary_certified":False})
    require(len(used) == 13 and set(used) == METRO, f"Affectation unique {year}")
    overlap = check_coverage(geoms, f"ressorts {year}")
    diff = union_all(list(geoms.values())).symmetric_difference(union_all(list(source_geoms.values()))).area
    require(diff <= TOL, f"Écart couverture {year}: {diff}")
    fc = {"type":"FeatureCollection","provenance":{
        "schema":"adlfi.recette.territoires.g07.v1","status":"NON_PUBLIABLE",
        "source_path":str(path.relative_to(ROOT)),"source_git_blob":BLOBS[year],
        "source_sha256":sha,"registry_git_blob":REGISTRY_BLOB,"registry_sha256":registry_sha,
        "g04_audit_blob":AUDIT_BLOB,"g04_base_commit":AUDIT_COMMIT,"source_provenance":p,
        "shapely":shapely.__version__,"geos":shapely.geos_version_string,
        "method":"union des régions métropolitaines, sans réparation, simplification ou arrondi supplémentaires",
        "geometry_edition_precision":"year","historical_boundary_certified":False},"features":features}
    report = {"year":year,"source_git_blob":BLOBS[year],"source_sha256":sha,
              "regions":len(used),"features":len(features),"source_max_overlap_deg2":source_overlap,
              "territory_max_overlap_deg2":overlap,"coverage_symmetric_difference_deg2":diff,
              "territories":rows}
    return fc, report, bindings

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    dest = parser.parse_args().output.resolve()
    require(not dest.is_relative_to((ROOT/"docs").resolve()), "Sortie interdite dans docs/")
    require(not dest.exists(), "Sortie déjà existante")
    require(shapely.__version__ == "2.1.2", "Shapely 2.1.2 requis")
    registry, registry_sha = read_pinned(ROOT/"docs/data/territoires/registre.json", REGISTRY_BLOB)
    audit, _ = read_pinned(ROOT/"recette/territoires/rapport-g04-audit-compatibilite.json", AUDIT_BLOB)
    require(audit["base_commit"] == AUDIT_COMMIT, "Audit G04")
    audited = {r["year"]:r for r in audit["annual_audit"]["years"]}
    require(set(BLOBS).isdisjoint(audit["annual_audit"]["needs_reconstruction"]), "Fonds non qualifié")
    for y in BLOBS:
        a = audited[y]
        require(a["reg_invalid"] == a["reg_pairs_positive"] == a["membership_issues"] == 0
                and a["reg_coverage_edges_valid"] and a["max_union_difference_deg2"] == 0,
                f"Qualification G04 {y}")
    dest.mkdir(parents=True)
    reports, products, bindings = [], [], []
    for year in sorted(BLOBS):
        fc, report, bs = generate_year(year, registry, registry_sha)
        file = dump(dest/f"ctra-metropole-{year}-CANDIDAT.geojson", fc)
        report.update(file)
        reports.append(report)
        products.append({"key":f"g07-ctra-{year}",**file,"reference_date":f"{year}-01-01",
                         "edition":str(year),"edition_precision":"year",
                         "versions":[b["version_key"] for b in bs]})
        bindings.extend(bs)
    pairs = {(b["version_key"],b["reference_date"]) for b in bindings}
    require(len(bindings) == len(pairs) == 35, "35 couples uniques")
    require(not pairs.intersection((b["version_key"],b["reference_date"]) for b in registry["bindings"]),
            "Binding existant remplacé")
    dump(dest/"bindings-g07-CANDIDATS.json",{"status":"NON_PUBLIABLE","registry_git_blob":REGISTRY_BLOB,
         "products":products,"bindings":bindings})
    dump(dest/"rapport-g07.json",{"status":"RECETTE_TOPOLOGIQUE_OK_NON_PUBLIABLE",
         "years":reports,"total_features":len(bindings),"tolerance_deg2":TOL,
         "area_unit_note":"degrés carrés, diagnostic numérique uniquement",
         "registry_git_blob":REGISTRY_BLOB,"g04_audit_blob":AUDIT_BLOB})
    print("G07.2 OK : 35 géométries, 7 millésimes, 13 régions par millésime")

if __name__ == "__main__":
    main()
