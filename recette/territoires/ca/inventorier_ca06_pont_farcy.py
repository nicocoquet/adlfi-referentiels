#!/usr/bin/env python3
"""CA06.8A : inventaire Pont-Farcy / Pleines-Œuvres, sans double comptage."""
import argparse
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import csv
import hashlib
import json
import shapefile
from py7zr import SevenZipFile
from pyproj import CRS, Transformer
from shapely.geometry import shape, mapping
from shapely.ops import transform
from projeter_ca02_f05a import ROOT, ARCHIVE_SHA, serial, require, valid
from inventorier_ca02_f05b1 import MVT_SHA, COLS, digest
from corriger_ca02_f05b2 import norm

CODES={"14507","14513","50649","50592","50180"}
LEGAL=[
    {"uri":"https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000036266882",
     "type":"decret","numero":"2017-1756","signature":"2017-12-26","publication":"2017-12-28",
     "effet":"2018-01-01","articles":[1,2,4],"objet":"Transfert du territoire de Pont-Farcy vers la Manche"},
    {"uri":"https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000036543763",
     "type":"arrete","signature":"2017-12-28","publication":"2018-01-26","effet":"2018-01-01",
     "objet":"Commune nouvelle de Tessy-Bocage en lieu et place de Tessy Bocage et Pont-Farcy"}]
EXPECTED=[
    ("33","1973-05-01","COM","14507","COM","14513"),
    ("33","1973-05-01","COM","14507","COMA","14507"),
    ("41","2018-01-01","COM","14513","COM","50649"),
    ("32","2018-01-01","COMA","14507","COM","50592"),
    ("32","2018-01-01","COM","50649","COMD","50649"),
    ("32","2018-01-01","COM","50649","COM","50592"),
    ("35","2020-03-31","COMD","50649","COM","50592"),
]
def inventory(archive,root):
    with SevenZipFile(archive,"r") as arc:
        files=arc.getnames(); lookup={x.casefold():x for x in files}; paths={}; targets=[]
        for layer in ("COMMUNE","ENTITE_RATTACHEE","DEPARTEMENT"):
            found=[p for p in files if PurePosixPath(p).name.upper()==layer+".SHP"]
            require(len(found)==1,"Couche non unique "+layer)
            s=found[0]; paths[layer]=root/s
            for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                p=lookup.get((s[:-4]+ext).casefold())
                if p is None:
                    require(ext==".cpg","Composant manquant "+s+ext);continue
                require(not PurePosixPath(p).is_absolute() and ".." not in PurePosixPath(p).parts,"Chemin interdit")
                targets.append(p)
        arc.extract(path=root,targets=sorted(set(targets)))
    result={}
    for layer,path in paths.items():
        require(CRS.from_wkt(path.with_suffix(".prj").read_text(encoding="utf-8")).to_epsg()==4326,"CRS "+layer)
        cpg=path.with_suffix(".cpg")
        enc=cpg.read_text(errors="replace").strip() if cpg.exists() else "cp1252"
        enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8","65001":"utf-8"}.get(enc.upper(),enc)
        selected=[]
        with shapefile.Reader(str(path),encoding=enc) as reader:
            for rec in reader.iterRecords():
                attrs=rec.as_dict()
                if layer=="DEPARTEMENT":
                    match=str(attrs["INSEE_DEP"]) in {"14","50"}
                else:
                    match=str(attrs.get("INSEE_COM")) in CODES or str(attrs.get("INSEE_RATT"))=="50592" or norm(attrs.get("NOM_COM","")) in {norm("Pont-Farcy"),norm("Pleines-Œuvres")}
                if not match:continue
                g=shape(reader.shape(rec.oid).__geo_interface__)
                selected.append((attrs,g))
        result[layer]=selected
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("archive","mouvements","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(digest(a.archive)==ARCHIVE_SHA and digest(a.mouvements)==MVT_SHA,"Empreintes")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca06.pontfarcy.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"archive_sha256":ARCHIVE_SHA,"mouvements_sha256":MVT_SHA,
            "geometry_reference_date":"2020-01-01","legal":LEGAL,
            "limits":["Transfert de 2018 et fusion de 1973 distincts; deux lignes prioritaires ne sont pas deux surfaces.",
                      "Contour IGN contemporain candidat, non preuve de stabilité parcellaire depuis 1946.",
                      "La fusion de 1973 est attestée ici par le COG, acte original non acquis.",
                      "Aucune réaffectation nationale réalisée. Aucun contour absorbant substitué."]}
    try:
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:rows=list(csv.DictReader(f))
        keys=("MOD","DATE_EFF","TYPECOM_AV","COM_AV","TYPECOM_AP","COM_AP")
        require(set(EXPECTED)<={tuple(r[k] for k in keys) for r in rows},"Filiation COG")
        report["mouvements"]=[{k:r[k] for k in COLS} for r in rows if r["COM_AV"] in CODES or r["COM_AP"] in CODES]
        with TemporaryDirectory() as t:layers=inventory(a.archive,Path(t))
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        area=lambda g:transform(project,g).area
        report["inventory"]={k:[{"attributes":a,"valid":bool(valid(g)),"area_m2":area(g) if valid(g) else None} for a,g in v] for k,v in layers.items()}
        parent=[(a,g) for a,g in layers["COMMUNE"] if a.get("INSEE_COM")=="50592"]
        masks=[(a,g) for a,g in layers["ENTITE_RATTACHEE"] if a.get("INSEE_COM")=="50649"]
        report["selection_count"]=len(masks)
        if not masks:
            report["status"]="CONTOUR_PROPRE_ABSENT_NON_PUBLIABLE"
        else:
            require(len(masks)==len(parent)==1,"Code propre ou parent non unique")
            attrs,g=masks[0]; pa,pg=parent[0]
            require(attrs.get("TYPE")=="COMD" and attrs.get("INSEE_RATT")=="50592","Statut ou parent non concordant")
            require(norm(attrs.get("NOM_COM",""))==norm("Pont-Farcy"),"Libellé")
            require(pa.get("TYPE")=="COM" and pa.get("INSEE_DEP")=="50","Parent")
            require(valid(g) and valid(pg) and pg.covers(g),"Inclusion du masque dans Tessy-Bocage")
            dept=[dg for da,dg in layers["DEPARTEMENT"] if da["INSEE_DEP"]=="50"]
            require(len(dept)==1 and dept[0].covers(g),"Inclusion départementale")
            others=[(oa,og) for oa,og in layers["ENTITE_RATTACHEE"] if oa.get("INSEE_RATT")=="50592" and oa.get("INSEE_COM")!="50649"]
            report["relations_autres_entites"]=[{"code":oa.get("INSEE_COM"),"label":oa.get("NOM_COM"),"overlap_m2":area(g.intersection(og)),"covered":g.covers(og)} for oa,og in others if valid(og)]
            # Un contour de Pleines-Œuvres inclus est une preuve de non-double
            # comptage, jamais un deuxième masque. Les autres chevauchements
            # restent visibles dans le diagnostic et ne sont pas corrigés.
            report["selection"]={"code":"50649","parent":"50592","area_m2":area(g),"id_ign":attrs.get("ID"),
                                 "lignes_couvertes_candidates":["14513","14507"],"nombre_masques":1}
            report["status"]="MASQUE_UNIQUE_CANDIDAT_NON_PUBLIABLE"
            raw=serial({"type":"FeatureCollection","features":[{"type":"Feature","id":"PONT-FARCY-2018","geometry":mapping(g),
                "properties":{"source_code":"50649","parent":"50592","target":"CA-S22-P-02","donor":"CA-S22-P-04",
                              "historical_boundary_certified":False,"status":"CANDIDAT_NON_PUBLIABLE"}}]})
            require(shape(json.loads(raw)["features"][0]["geometry"]).equals(g),"Sérialisation")
            (a.output/"pont-farcy-CANDIDAT.geojson").write_bytes(raw)
            report["product_sha256"]=hashlib.sha256(raw).hexdigest()
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport_CA06_8A.json").write_bytes(serial(report))
        print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
