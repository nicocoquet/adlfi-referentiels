#!/usr/bin/env python3
"""CA09.4B.4: inventaire des GeoPackage natifs COM 2025, sans assemblage."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import sqlite3
import subprocess
from py7zr import SevenZipFile
from pyproj import CRS
from shapely import from_wkb
from shapely.validation import explain_validity
import struct

SOURCES = {
    "BLM": {"code": "977", "size": 687748, "md5": "1404af56acac48cdbad3fd780044b97e"},
    "MAF": {"code": "978", "size": 668776, "md5": "6919f61cd74912af534acbce787479e1"},
}
BASE = "https://data.geopf.fr/telechargement/download/ADMIN-EXPRESS-COG/"
ROOT = Path(__file__).resolve().parents[3]

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def quote(name):
    return '"' + name.replace('"', '""') + '"'

def geometry(blob):
    require(blob is not None and len(blob) >= 8 and blob[:2] == b"GP", "En-tête GeoPackage invalide")
    require(blob[2] == 0, "Version GeoPackage inconnue")
    flags = blob[3]
    env = (flags >> 1) & 7
    require(env in (0, 1, 2, 3, 4), "Enveloppe GeoPackage inconnue")
    require(not (flags & 32), "Géométrie GeoPackage étendue")
    srs = struct.unpack_from(("<" if flags & 1 else ">") + "i", blob, 4)[0]
    offset = 8 + {0:0, 1:32, 2:48, 3:48, 4:64}[env]
    return srs, from_wkb(blob[offset:])

def inventory(path):
    report = {"filename": path.name, "sha256": sha(path.read_bytes()), "layers": []}
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "Intégrité SQLite")
        layers = db.execute("SELECT table_name,column_name,geometry_type_name,srs_id FROM gpkg_geometry_columns ORDER BY table_name").fetchall()
        require(layers, "Aucune couche géométrique")
        for table, column, kind, srs in layers:
            crsrow = db.execute("SELECT organization,organization_coordsys_id FROM gpkg_spatial_ref_sys WHERE srs_id=?", (srs,)).fetchone()
            require(crsrow and crsrow[0].upper() == "EPSG" and crsrow[1] == 5490, "CRS inattendu")
            require(CRS.from_epsg(5490).is_projected, "CRS non métrique")
            fields = db.execute("PRAGMA table_info(" + quote(table) + ")").fetchall()
            names = [f[1] for f in fields]
            rows = []
            for row in db.execute("SELECT * FROM " + quote(table)):
                values = dict(zip(names, row))
                blob = values.pop(column)
                if blob is None:
                    rows.append({"attributes": values, "null_geometry": True})
                    continue
                actual, g = geometry(blob)
                require(actual == srs, "SRS géométrique divergent")
                rows.append({"attributes": {k:(v.hex() if isinstance(v,bytes) else v) for k,v in values.items()},
                             "type": g.geom_type, "valid": bool(g.is_valid), "empty": bool(g.is_empty),
                             "validity": explain_validity(g), "bounds": list(g.bounds) if not g.is_empty else None,
                             "area_m2": g.area, "geometry_sha256": sha(blob)})
            report["layers"].append({"name":table, "geometry_column":column, "declared_type":kind,
                                     "epsg":5490, "fields":names, "count":len(rows),
                                     "features":sorted(rows,key=lambda x:json.dumps(x,sort_keys=True,default=str))})
    return report

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"), "Sortie interdite")
    a.output.mkdir(parents=True)
    report = {"status":"INVENTAIRE_CANDIDAT_NON_PUBLIABLE", "historical_year":1984,
              "source_edition":"2025-01-01", "geometry_assembly_authorized":False, "territories":{}}
    for zone, source in SOURCES.items():
        name = f"ADMIN-EXPRESS-COG_4-0__GPKG_RGAF09UTM20_{zone}_2025-01-01"
        url = BASE + name + "/" + name + ".7z"
        archive = a.output / (name + ".7z")
        subprocess.run(["curl", "--fail", "--location", "--show-error", "--silent",
                        "--retry", "2", "--connect-timeout", "20", "--max-time", "90",
                        "--max-filesize", str(source["size"]),
                        "--output", str(archive), url], check=True)
        data = archive.read_bytes()
        require(len(data)==source["size"], "Taille archive divergente "+zone)
        require(hashlib.md5(data).hexdigest()==source["md5"], "MD5 IGN divergent "+zone)
        folder = a.output / zone
        folder.mkdir()
        with SevenZipFile(archive,"r") as z:
            names = z.getnames()
            require(all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts for n in names), "Chemin archive interdit")
            gpkg = sorted(n for n in names if n.lower().endswith(".gpkg"))
            require(gpkg, "GeoPackage absent")
            z.extract(path=folder,targets=gpkg)
        report["territories"][zone] = {"code":source["code"], "url":url, "size":len(data),
                                      "md5":source["md5"], "sha256":sha(data),
                                      "archive_entries":names, "geopackages":[inventory(folder/n) for n in gpkg]}
    (a.output/"rapport_CA09_4B4.json").write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({z:{"sha256":v["sha256"],"layers":[[l["name"],l["count"]] for g in v["geopackages"] for l in g["layers"]]} for z,v in report["territories"].items()},ensure_ascii=False))

if __name__ == "__main__":
    main()
