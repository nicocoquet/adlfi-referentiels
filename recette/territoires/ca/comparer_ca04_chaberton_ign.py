#!/usr/bin/env python3
"""CA04.5C : comparer le polygone graphique de 1947 aux fonds IGN 2020.

Diagnostic uniquement. Aucune différence n'est assimilée à une cession
juridique. Aucune correction, fusion, accrochage ou généralisation.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import tempfile
import numpy as np
import shapefile
from py7zr import SevenZipFile
from pyproj import CRS, Transformer
from shapely.geometry import shape
from shapely.ops import transform
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, ARCHIVE_SHA,
    METRO, DROM, read_pinned, require, serial, valid
)
from controler_ca04_transformation import sha

DIR=Path(__file__).resolve().parent
CHRONO=DIR/"ca04-chaberton-chronologie-CANDIDAT.json"
PRODUCT_SHA="cfa27298bc982d95f03f9e4c0a7524dbdc7b785457d1317b689691d96a0a8a29"

# Reference canonical digest computed independently from artifacts 15921734293
# and 15923846445. Only the run-specific calibration report hash is excluded.
CANONICAL_SHA="e62bcdf4fbee1f1192eeeebb2af3912d68a782c8592935c9f5ee546d78edcf31"

def canonical_sha(candidate):
    normalized=dict(candidate)
    provenance=dict(candidate["provenance"])
    del provenance["calage_sha256"]
    normalized["provenance"]=provenance
    return hashlib.sha256(json.dumps(normalized,sort_keys=True,separators=(",",":"),
        ensure_ascii=False,allow_nan=False).encode("utf-8")).hexdigest()

def read_native(archive,root):
    require(sha(archive)==ARCHIVE_SHA,"Archive IGN divergente")
    with SevenZipFile(archive,"r") as arc:
        files=arc.getnames()
        matches=[n for n in files if PurePosixPath(n).name.upper()=="DEPARTEMENT.SHP"]
        require(len(matches)==1,"Couche DEPARTEMENT non unique")
        shp=matches[0]
        wanted=[]
        for ext in (".shp",".shx",".dbf",".prj",".cpg"):
            f=shp[:-4]+ext
            if f not in files:
                require(ext==".cpg","Composant manquant "+f)
                continue
            require(not PurePosixPath(f).is_absolute() and ".." not in PurePosixPath(f).parts,"Chemin archive interdit")
            wanted.append(f)
        arc.extract(path=root,targets=wanted)
    path=root/shp
    crs=CRS.from_wkt(path.with_suffix(".prj").read_text(encoding="utf-8"))
    require(crs.to_epsg()==4326,"CRS IGN natif inattendu")
    cpg=path.with_suffix(".cpg")
    enc=cpg.read_text(errors="replace").strip() if cpg.exists() else "cp1252"
    enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8","65001":"utf-8"}.get(enc.upper(),enc)
    ds={}
    with shapefile.Reader(str(path),encoding=enc) as reader:
        for record in reader.iterRecords():
            code=str(record.as_dict()["INSEE_DEP"]).strip()
            if code not in METRO: continue
            require(code not in ds,"Département dupliqué")
            g=shape(reader.shape(record.oid).__geo_interface__)
            require(valid(g),"Contour invalide "+code)
            ds[code]=g
    require(set(ds)==METRO,"96 départements attendus")
    return ds,{"archive_sha256":ARCHIVE_SHA,"components_sha256":{PurePosixPath(f).suffix:sha(root/f) for f in wanted},
        "source_crs":4326,"edition":"2020-11-20","generalisation_m":None,"department_count":len(ds)}

def compare(poly,new,old,dep,project):
    g=transform(project,dep)
    require(valid(g),"Projection départementale invalide")
    inside=poly.intersection(g)
    outside=poly.difference(g)
    require(abs(inside.area+outside.area-poly.area)<0.001,"Bilan surfacique")
    boundary=g.boundary
    # Stations fixées en longueur curviligne du tracé graphique ; pas des points homologues.
    # Les lignes IGN peuvent être plus proches d'une autre portion de frontière.
    count=math.ceil(new.length/100)
    distances=[]
    for i in range(count+1):
        frac=i/count
        pt=new.interpolate(frac,normalized=True)
        distances.append({"fraction":frac,"chainage_m":frac*new.length,
            "distance_to_boundary_m":pt.distance(boundary)})
    def stats(rows):
        a=np.array([v["distance_to_boundary_m"] for v in rows])
        return {"n":len(a),"median_m":float(np.median(a)),"p95_m":float(np.quantile(a,.95)),
                "max_m":float(a.max()),"count_over_100m":int((a>100).sum()),
                "count_over_250m":int((a>250).sum())}
    return g,{"candidate_area_m2":poly.area,"intersection_m2":inside.area,
        "outside_reference_m2":outside.area,"intersection_fraction":inside.area/poly.area,
        "new_trace_boundary_distance":stats(distances),"stations":distances,
        "old_trace_boundary_distance_indicative_m":old.distance(boundary)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--candidate",required=True,type=Path)
    p.add_argument("--polygon-report",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca04.chaberton-comparaison.v1",
        "status":"DIAGNOSTIC_NON_VALIDE_NON_PUBLIABLE","historical_boundary_certified":False,
        "mask_integration_authorized":False}
    try:
        candidate=json.loads(a.candidate.read_bytes())
        previous=json.loads(a.polygon_report.read_bytes())
        chrono=json.loads(CHRONO.read_bytes())
        require(sha(a.candidate)==previous["product_sha256"],"Intégrité binaire CA04.5B")
        require(candidate["provenance"]==previous["provenance"],"Provenance CA04.5B divergente")
        require(canonical_sha(candidate)==CANONICAL_SHA,"Produit canonique CA04.5B divergent")
        require(previous["status"]=="EXPERIMENTAL_NON_VALIDE_NON_PUBLIABLE" and previous["polygons_generated"]==1
            and not previous["mask_integration_authorized"],"Statut candidat")
        require(chrono["events"][1]["entry_into_force"]=="1973-06-30","Chronologie")
        feats={f["id"]:shape(f["geometry"]) for f in candidate["features"]}
        require(len(feats)==len(candidate["features"])==3,"Trois géométries attendues")
        p0=feats["FRIT47-S04-POLYGONE-CANDIDAT"]
        n0=feats["FRIT47-M08-NEW-CANDIDAT"]
        o0=feats["FRIT47-M08-OLD-CANDIDAT"]
        require(valid(p0) and n0.is_simple and o0.is_simple and p0.boundary.equals(n0.union(o0)),"Topologie candidate")
        project=Transformer.from_crs(4326,2154,always_xy=True,allow_ballpark=False).transform
        poly,new,old=[transform(project,g) for g in (p0,n0,o0)]
        require(valid(poly) and new.is_simple and old.is_simple,"Projection invalide")
        require(abs(poly.area-previous["area_lambert93_m2"])<1,"Parité projection L93")
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        prov=src["provenance"]
        require(prov["archive_sha256"]==ARCHIVE_SHA and prov["edition_IGN"]=="2020-11-20"
            and prov["generalisation_m"]==100,"Provenance généralisée")
        generalized={f["properties"]["code"]:shape(f["geometry"]) for f in src["features"]}
        require(set(generalized)==METRO|DROM and len(generalized)==len(src["features"])==101,"101 départements")
        with tempfile.TemporaryDirectory() as tmp:
            native,native_prov=read_native(a.archive,Path(tmp))
        # Verify that the local window contains no French internal departmental boundary.
        # The buffer is only a comparison window, never a correction of any geometry.
        window=poly.buffer(1000)
        for ds in (native,generalized):
            for code,g in ds.items():
                if code=="05" or code not in METRO:continue
                require(not transform(project,g).intersects(window),"Autre département dans la fenêtre "+code)
        gn,mn=compare(poly,new,old,native["05"],project)
        gg,mg=compare(poly,new,old,generalized["05"],project)
        report.update({"candidate_sha256":sha(a.candidate),"reference_binary_sha256":PRODUCT_SHA,
            "candidate_canonical_sha256":canonical_sha(candidate),"polygon_report_sha256":sha(a.polygon_report),
            "chronology_sha256":sha(CHRONO),"source_native":native_prov,
            "source_generalized":{"commit":SOURCE_COMMIT,"path":SOURCE_PATH,"blob":SOURCE_BLOB,
                "sha256":ssha,"provenance":prov},"metric_crs":2154,"department":"05",
            "comparison":{"native":mn,"generalized_100m":mg},
            "local_reference_difference":{"window_buffer_m":1000,
                "native_minus_generalized_m2":gn.difference(gg).intersection(window).area,
                "generalized_minus_native_m2":gg.difference(gn).intersection(window).area},
            "limits":["Les contours IGN 2020 ne sont pas un état de 1947.",
                "Une différence surfacique ne mesure pas à elle seule une modification de souveraineté.",
                "Stations à pas nominal de 100 m : distances au bord le plus proche, non appariement de bornes.",
                "Seuils 100 et 250 m descriptifs, non critères de validation historique.",
                "Le polygone source est approximatif, et le secteur a fait l'objet d'une rectification entrée en vigueur le 30/06/1973.",
                "Aucun masque produit, aucune correction du fond, aucun tracé de 1973 extrapolé."],
            "status":"COMPARAISON_EFFECTUEE_NON_VALIDE_NON_PUBLIABLE","masks_generated":0})
        print(json.dumps({k:v for k,v in report.items() if k not in ("comparison","source_generalized")},ensure_ascii=False),flush=True)
        print(json.dumps({"comparison":{k:{kk:vv for kk,vv in v.items() if kk!="stations"} for k,v in report["comparison"].items()}},ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc)
        raise
    finally:
        (a.output/"rapport_CA04_5C.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
