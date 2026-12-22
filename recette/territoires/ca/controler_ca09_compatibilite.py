#!/usr/bin/env python3
"""CA09.4B.5: compatibilité métrique des trois composants, sans export."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path, PurePosixPath
import sqlite3
from tempfile import TemporaryDirectory
import shapefile
from py7zr import SevenZipFile
from pyproj import CRS, Transformer
from shapely.geometry import shape
from shapely.ops import transform, unary_union
from inventorier_ca09_com2025 import geometry, require
from inventorier_ca09_outremer1984 import EXPECTED

COM_SHA = {
    "BLM":"51af058a67076e491a710891a216fb232ff02d0212682b4e06c0995f8bfa9f0f",
    "MAF":"97fa085668a9b22947aa5a043fe1cf4042cffd008a79a0afbb0fca6de0690730",
}

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def department(archive):
    require(digest(archive)==EXPECTED,"Archive 2020 divergente")
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        with SevenZipFile(archive,"r") as z:
            names=z.getnames()
            shp=[n for n in names if PurePosixPath(n).name.upper()=="DEPARTEMENT.SHP"]
            require(len(shp)==1,"Couche département non unique")
            stem=shp[0][:-4]
            targets=[stem+e for e in (".shp",".shx",".dbf",".prj",".cpg") if stem+e in names]
            require(len(targets)>=4 and all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts for n in targets),"Composants archive")
            z.extract(path=root,targets=targets)
        p=root/shp[0]
        crs=CRS.from_wkt(p.with_suffix(".prj").read_text())
        require(crs.to_epsg()==4326,"CRS 2020 inattendu")
        enc=p.with_suffix(".cpg").read_text().strip() if p.with_suffix(".cpg").exists() else "cp1252"
        enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8","65001":"utf-8"}.get(enc.upper(),enc)
        with shapefile.Reader(str(p),encoding=enc) as r:
            gs=[shape(r.shape(rec.oid).__geo_interface__) for rec in r.iterRecords() if str(rec.as_dict()["INSEE_DEP"]).strip()=="971"]
        require(len(gs)==1,"971 non unique")
        require(gs[0].is_valid and not gs[0].is_empty,"Contour natif 971 invalide")
        t=Transformer.from_crs(crs,5490,always_xy=True,allow_ballpark=False)
        return transform(t.transform,gs[0])

def com(folder,zone,code):
    archives=list(folder.glob("*_"+zone+"_2025-01-01.7z"))
    require(len(archives)==1 and digest(archives[0])==COM_SHA[zone],"Archive COM divergente")
    with TemporaryDirectory() as tmp:
        with SevenZipFile(archives[0],"r") as z:
            names=[n for n in z.getnames() if n.lower().endswith(".gpkg")]
            require(len(names)==1 and all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts for n in names),"GeoPackage non unique")
            z.extract(path=tmp,targets=names)
        p=Path(tmp)/names[0]
        with sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True) as db:
            row=db.execute("SELECT column_name,srs_id FROM gpkg_geometry_columns WHERE table_name='collectivite_territoriale'").fetchall()
            require(len(row)==1,"Couche COM non unique")
            col,srs=row[0]
            crs=db.execute("SELECT organization,organization_coordsys_id FROM gpkg_spatial_ref_sys WHERE srs_id=?",(srs,)).fetchone()
            require(crs and crs[0].upper()=="EPSG" and crs[1]==5490,"CRS COM inattendu")
            cur=db.execute('SELECT * FROM collectivite_territoriale')
            rows=cur.fetchall()
            require(len(rows)==1,"Entité COM non unique")
            attrs=dict(zip([d[0] for d in cur.description],rows[0]))
            actual,g=geometry(attrs.pop(col))
            require(actual==srs,"SRS géométrique divergent")
            require(any(str(v).strip()==code for v in attrs.values()),"Code COM absent des attributs")
            return g

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--com-dir",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(Path(__file__).resolve().parents[3]/"docs"),"Sortie interdite")
    gs={"971":department(a.archive),"977":com(a.com_dir,"BLM","977"),"978":com(a.com_dir,"MAF","978")}
    for code,g in gs.items():
        require(g.is_valid and not g.is_empty and g.geom_type in ("Polygon","MultiPolygon"),"Géométrie invalide "+code)
    pairs=[]
    for (c,g),(d,h) in itertools.combinations(gs.items(),2):
        pairs.append({"codes":[c,d],"intersection_m2":g.intersection(h).area,"distance_m":g.distance(h),"disjoint":g.disjoint(h)})
    u=unary_union(list(gs.values()))
    total=sum(g.area for g in gs.values())
    report={"status":"DIAGNOSTIC_NON_PUBLIABLE","epsg":5490,"historical_year":1984,
            "historical_boundary_certified":False,"assembly_authorized":False,
            "sources":{"971":{"edition":"2020-11-20","sha256":EXPECTED},"977":{"edition":"2025-01-01","sha256":COM_SHA["BLM"]},"978":{"edition":"2025-01-01","sha256":COM_SHA["MAF"]}},
            "components":{c:{"area_m2":g.area,"parts":len(g.geoms) if g.geom_type=="MultiPolygon" else 1,"bounds":list(g.bounds)} for c,g in gs.items()},
            "pairs":pairs,"union":{"valid":u.is_valid,"area_m2":u.area,"sum_m2":total,"difference_m2":u.area-total},
            "limits":["Union expérimentale en mémoire uniquement.","Sources de millésimes différents; aucune certification historique."]}
    a.output.mkdir(parents=True)
    (a.output/"rapport_CA09_4B5.json").write_text(json.dumps(report,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n")
    print(json.dumps(report,ensure_ascii=False))
    require(all(v["disjoint"] for v in pairs),"Composants non disjoints")
    require(u.is_valid and abs(u.area-total)<0.001,"Bilan surfacique divergent")

if __name__=="__main__":
    main()
