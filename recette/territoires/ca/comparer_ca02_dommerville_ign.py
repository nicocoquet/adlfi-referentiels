#!/usr/bin/env python3
"""CA02-F05B3A2 : confronter le masque cadastral 950 à IGN 2020.

Diagnostic uniquement. Aucune réaffectation, aucun découpage, aucune réparation.
L'intersection et la différence sont mesurées, jamais employées pour modifier
les données. Le préfixe 950 est un candidat documenté, non une limite certifiée.
"""
import argparse
import gzip
import json
from pathlib import Path, PurePosixPath
import tempfile

import shapefile
from py7zr import SevenZipFile
from pyproj import CRS
import shapely
from shapely import union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform
from projeter_ca02_f05a import ROOT, ARCHIVE_SHA, require, serial, valid
from inventorier_ca02_f05b1 import PKG, digest
from diagnostiquer_ca02_dommerville import EXPECTED, BASE, PROJECT, area, describe, difference

def read_cadastral(sources, layer):
    path=sources/f"cadastre-91016-{layer}.json.gz"
    require(digest(path)==EXPECTED[layer],"Source cadastrale différente "+layer)
    fc=json.loads(gzip.decompress(path.read_bytes()))
    require(fc["type"]=="FeatureCollection","Format "+layer)
    return fc["features"]

def read_ign(archive):
    out={}
    inventory={}
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        with SevenZipFile(archive,"r") as arc:
            names=arc.getnames(); paths={}; targets=[]
            for layer in ("COMMUNE","DEPARTEMENT"):
                matches=[n for n in names if PurePosixPath(n).name.upper()==layer+".SHP"]
                require(len(matches)==1,"Couche non unique "+layer)
                s=matches[0];paths[layer]=root/s
                for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                    target=s[:-4]+ext
                    if target not in names:
                        require(ext==".cpg","Composant manquant "+target);continue
                    p=PurePosixPath(target)
                    require(not p.is_absolute() and ".." not in p.parts,"Chemin archive")
                    targets.append(target)
            arc.extract(path=root,targets=targets)
        for layer,path in paths.items():
            crs=CRS.from_wkt(path.with_suffix(".prj").read_text(encoding="utf-8"))
            require(crs.to_epsg()==4326,"CRS "+layer)
            cpg=path.with_suffix(".cpg")
            enc=cpg.read_text(errors="replace").strip() if cpg.exists() else "cp1252"
            enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8","65001":"utf-8"}.get(enc.upper(),enc)
            wanted={"91016"} if layer=="COMMUNE" else {"28","91","45"}
            field="INSEE_COM" if layer=="COMMUNE" else "INSEE_DEP"
            inventory[layer]={"sha256_shp":digest(path),"crs":crs.to_string()}
            with shapefile.Reader(str(path),encoding=enc) as reader:
                for rec in reader.iterRecords():
                    attrs=rec.as_dict();code=str(attrs[field]).strip()
                    if code not in wanted:continue
                    require(code not in out,"Code dupliqué "+code)
                    g=shape(reader.shape(rec.oid).__geo_interface__)
                    require(valid(g),"Géométrie IGN invalide "+code)
                    out[code]=(g,attrs)
            require(wanted<=set(out),"Codes IGN manquants")
    return out,inventory

def relation(mask, other):
    pm=transform(PROJECT,mask);po=transform(PROJECT,other)
    return {"covers_mask":bool(other.covers(mask)),
            "intersection_m2":area(mask.intersection(other)),
            "mask_outside_m2":area(mask.difference(other)),
            "boundaries_intersect":bool(mask.boundary.intersects(other.boundary)),
            "boundary_distance_m":pm.boundary.distance(po.boundary),
            "geometry_distance_m":pm.distance(po)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--sources",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely 2.1.2 requis")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca02.f05b3a2.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"archive_ign_sha256":ARCHIVE_SHA,
            "edition_ign":"2020-11-20","edition_cadastre":"2026-09-01",
            "prefixe":"950","ancienne_commune_candidate":"28131",
            "sources_cadastre_sha256":EXPECTED,
            "limits":["Identité cadastrale candidate, pas continuité historique démontrée.",
                      "Jodainville et décret du 30/09/1974 à collationner.",
                      "Comparaison de sources et millésimes différents; aucun ajustement.",
                      "Les surfaces en Lambert-93 ne constituent pas des superficies historiques officielles."]}
    try:
        require(a.archive.name==PKG and digest(a.archive)==ARCHIVE_SHA,"Archive IGN")
        sections=read_cadastral(a.sources,"sections")
        fs=[f for f in sections if f["properties"].get("prefixe")=="950"]
        require({f["properties"]["id"] for f in fs}=={"91016950ZD","91016950ZE","91016950ZH"} and len(fs)==3,
                "Trois sections attendues")
        gs=[shape(f["geometry"]) for f in fs]
        require(all(valid(g) for g in gs),"Sections invalides")
        mask=union_all(gs);require(valid(mask),"Union 950 invalide")
        pref=[f for f in read_cadastral(a.sources,"prefixes_sections") if f["properties"].get("prefixe")=="950"]
        require(len(pref)==1,"Préfixe 950 non unique")
        pref_geom=shape(pref[0]["geometry"])
        require(valid(pref_geom) and mask.equals(pref_geom),"Divergence avec la couche de préfixes")
        commune=read_cadastral(a.sources,"communes")
        require(len(commune)==1 and commune[0]["properties"]["id"]=="91016","Commune cadastrale")
        cg=shape(commune[0]["geometry"]);require(valid(cg),"Limite cadastrale invalide")
        ign,report["inventory"]=read_ign(a.archive)
        require(ign["91016"][1]["INSEE_DEP"]=="91","Angerville IGN hors Essonne")
        report["mask"]=describe(mask)
        report["source_sections"]=[f["properties"] for f in fs]
        report["comparisons"]={"cadastre_angerville":relation(mask,cg),
                               "ign_angerville":relation(mask,ign["91016"][0]),
                               "ign_essonne":relation(mask,ign["91"][0]),
                               "ign_eure_et_loir":relation(mask,ign["28"][0]),
                               "ign_loiret":relation(mask,ign["45"][0]),
                               "angerville_cadastre_vs_ign":difference(cg,ign["91016"][0])}
        report["status"]="COMPARAISON_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
        fc={"type":"FeatureCollection","provenance":{
            "schema":report["schema"],"status":"NON_VALIDE_NON_PUBLIABLE",
            "source":"Cadastre Etalab / PCI DGFiP","edition":"2026-09-01",
            "sections_sha256":EXPECTED["sections"],"prefixes_sha256":EXPECTED["prefixes_sections"],
            "historical_boundary_certified":False,"limits":report["limits"]},
            "features":[{"type":"Feature","properties":{"label":"Dommerville — masque cadastral candidat",
                       "prefixe":"950","source_sections":["ZD","ZE","ZH"],
                       "historical_boundary_certified":False},"geometry":mapping(mask)}]}
        (a.output/"masque_cadastral_950_NON_VALIDE.geojson").write_bytes(serial(fc))
        print(json.dumps(report,ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA02_F05B3A2.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
