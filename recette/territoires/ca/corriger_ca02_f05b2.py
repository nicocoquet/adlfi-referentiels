#!/usr/bin/env python3
"""CA02-F05B2 : réaffectations expérimentales de 28 polygones IGN 2020.
Le fond et les masques proviennent de la même archive originale.
Aucune certification historique, aucun traitement des transferts parcellaires.
"""
import argparse
import collections
import csv
import hashlib
import itertools
import json
from pathlib import Path, PurePosixPath
import tempfile

import shapefile
from py7zr import SevenZipFile
from pyproj import CRS, Transformer
import shapely
from shapely import normalize, orient_polygons, union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, DROM, ARCHIVE_SHA, compositions, read_pinned, require,
    serial, valid, check_partition,
)
from inventorier_ca02_f05b1 import MVT_SHA, PKG, COLS, priority, digest, norm

# Identifications examinées dans les logs F05B1 v2 (run 47324456018).
# Codes propres et parent attendus, jamais sélection par seul libellé.
ATTACHED = {
    "79224": ("79224","49099","COMA"),
    "52210": ("52210","70122","COMA"),
    "51494": ("51494","52182","COMA"),
    "02344": ("51664","51171","COMD"),
}
UNRESOLVED = {"28131":"Dommerville : aucun polygone distinct retrouvé dans IGN 2020"}
LYON = {"69270","69271","69272","69273","69275","69276","69277","69279",
        "69280","69281","69282","69283","69285","69287","69288","69289",
        "69290","69291","69294","69295","69296","69297","69298","69299"}
WARNINGS = [
    "Réaffectation expérimentale de contours contemporains, non restitution historique attestée.",
    "Date d'effet de CA-A08 non établie; composition observée en 1957, géométrie IGN 2020.",
    "Dommerville non résolue; transferts parcellaires F04 non traités; autres mutations possibles.",
    "Les corrections ne sont pas des changements historiques de ressort attestés.",
    "Le contour contemporain ne prouve pas la continuité territoriale depuis 1957.",
    "Aucune généralisation, réparation, tampon ou accrochage de géométrie appliqué.",
]
def read_layers(archive, cases, root):
    with SevenZipFile(archive,"r") as arc:
        files=arc.getnames()
        layers={}
        targets=[]
        for layer in ("DEPARTEMENT","COMMUNE","ENTITE_RATTACHEE"):
            found=[n for n in files if PurePosixPath(n).name.upper()==layer+".SHP"]
            require(len(found)==1,"Couche non unique : "+layer)
            s=found[0];layers[layer]=root/s
            for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                p=s[:-4]+ext
                if p not in files:
                    require(ext==".cpg","Composant manquant "+p);continue
                require(not PurePosixPath(p).is_absolute() and ".." not in PurePosixPath(p).parts,
                        "Chemin archive interdit")
                targets.append(p)
        arc.extract(path=root,targets=targets)
    commune_codes=LYON | {x[1] for x in ATTACHED.values()}
    entity_codes={x[0] for x in ATTACHED.values()}
    data={}; inventory={}
    for layer,path in layers.items():
        crs=CRS.from_wkt(path.with_suffix(".prj").read_text(encoding="utf-8"))
        require(crs.to_epsg()==4326,"CRS inattendu "+layer)
        cpg=path.with_suffix(".cpg")
        enc=cpg.read_text(errors="replace").strip() if cpg.exists() else "cp1252"
        enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8","65001":"utf-8"}.get(enc.upper(),enc)
        wanted=METRO|DROM if layer=="DEPARTEMENT" else commune_codes if layer=="COMMUNE" else entity_codes
        field="INSEE_DEP" if layer=="DEPARTEMENT" else "INSEE_COM"
        rows={}
        with shapefile.Reader(str(path),encoding=enc) as reader:
            inventory[layer]={"rows":len(reader),"sha256_shp":digest(path),"crs":crs.to_string()}
            for rec in reader.iterRecords():
                attrs=rec.as_dict();code=str(attrs[field]).strip()
                if code not in wanted:continue
                require(code not in rows,"Code dupliqué "+layer+" "+code)
                g=shape(reader.shape(rec.oid).__geo_interface__)
                require(valid(g),"Géométrie invalide "+layer+" "+code)
                rows[code]=(g,attrs)
        require(set(rows)==wanted,"Codes absents "+layer+" "+str(wanted-set(rows)))
        data[layer]=rows
    return data, inventory

def clean(g):
    return orient_polygons(normalize(g))

def project_area(g, project):
    return transform(project,g).area

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--mouvements",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely 2.1.2 requis")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca02.f05b2.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"archive_sha256":ARCHIVE_SHA,
            "mouvements_sha256":MVT_SHA,"geometry_edition":"2020-11-20",
            "cog_reference":"2020-01-01","warnings":WARNINGS,"checks":{},"products":{},
            "unresolved":UNRESOLVED}
    try:
        require(a.archive.name==PKG and digest(a.archive)==ARCHIVE_SHA,"Archive IGN")
        require(digest(a.mouvements)==MVT_SHA,"Empreinte COG")
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f);require(set(COLS)<=set(reader.fieldnames or []),"Colonnes COG");moves=list(reader)
        require(len(moves)==13734,"Cardinalité COG")
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        corpus,rsha=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        names={f["properties"]["nom"]:f["properties"]["code"] for f in src["features"] if f["properties"]["code"] in METRO}
        groups=compositions(corpus,names)
        cases=priority(moves,groups)
        with tempfile.TemporaryDirectory() as t:
            layers,report["inventory"]=read_layers(a.archive,cases,Path(t))
        ds={c:g for c,(g,_) in layers["DEPARTEMENT"].items() if c in METRO}
        reference,report["checks"]["source"]=check_partition(ds)
        # Work in native source coordinates for exact common edges; Lambert-93
        # only for surface measurements. Avoid mixing simplified and raw borders.
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        masks={};details=[]
        for case in cases:
            old,new=case["COM_AV"],case["COM_AP"]
            if old in UNRESOLVED:continue
            if old in ATTACHED:
                code,parent,kind=ATTACHED[old]
                g,attrs=layers["ENTITE_RATTACHEE"][code]
                require(attrs["TYPE"]==kind and attrs["INSEE_RATT"]==parent,"Statut/parent "+code)
                parent_g,parent_attrs=layers["COMMUNE"][parent]
                require(parent_g.covers(g),"Entité non incluse dans parent "+code)
                dept=str(parent_attrs["INSEE_DEP"])
                layer="ENTITE_RATTACHEE"
            else:
                code=new;parent=None
                require(case["MOD"]=="41" and code in LYON,"Mutation non prévue "+old)
                g,attrs=layers["COMMUNE"][code]
                require(attrs["TYPE"]=="COM","Statut communal "+code)
                dept=str(attrs["INSEE_DEP"]);layer="COMMUNE"
            require(norm(attrs["NOM_COM"])==norm(case["LIBELLE_AV"]),"Libellé "+code)
            require(dept==new[:2] and ds[dept].covers(g),"Masque hors département source "+code)
            require(old not in masks,"Masque dupliqué")
            masks[old]=g
            details.append({"old":old,"new":new,"date_cog":case["DATE_EFF"],"label":case["LIBELLE_AV"],
                            "layer":layer,"own_code":code,"parent_code":parent,"id_ign":attrs["ID"],
                            "source_department":dept,"surface_reference_m2":project_area(g,project),
                            "transitions_projection_1957":case["transitions_projection_1957"],
                            "status":"MASQUE_CONTEMPORAIN_CANDIDAT_NON_CERTIFIE"})
        require(len(masks)==28 and len(details)==28,"28 masques attendus")
        for (c,g),(d,h) in itertools.combinations(sorted(masks.items()),2):
            require(g.intersection(h).area==0,"Masques recouvrants "+c+"/"+d)
        report["masks"]=details
        report["total_mask_area_m2"]=sum(d["surface_reference_m2"] for d in details)
        provenance={"schema":report["schema"],"status":"NON_VALIDE_NON_PUBLIABLE",
                    "source_archive_sha256":ARCHIVE_SHA,"mouvements_sha256":MVT_SHA,
                    "source_commit":SOURCE_COMMIT,"source_git_blob":SOURCE_BLOB,
                    "source_sha256":ssha,"corpus_commit":CORPUS_COMMIT,"corpus_git_blob":CORPUS_BLOB,
                    "corpus_sha256":rsha,"corpus_source":"CA-S08","composition_observation_year":1957,
                    "geometry_edition":"2020-11-20","geometry_reference_date":"2020-01-01",
                    "historical_boundary_certified":False,"warnings":WARNINGS,
                    "shapely":shapely.__version__,"geos":shapely.geos_version_string}
        products={};corrected={}
        for serie,group in groups.items():
            baseline={k:clean(union_all([ds[c] for c in v["codes"]])) for k,v in group.items()}
            _,report["checks"][serie+"_before"]=check_partition(baseline,reference)
            incoming=collections.defaultdict(list);outgoing=collections.defaultdict(list)
            for d in details:
                target,donor=d["transitions_projection_1957"][serie]
                require(target!=donor,"Réaffectation interne inattendue")
                g=masks[d["old"]]
                require(baseline[donor].covers(g),"Masque hors ressort donneur "+d["old"])
                incoming[target].append(g);outgoing[donor].append(g)
            after={}
            for k,g in baseline.items():
                remainder=g.difference(union_all(outgoing[k])) if outgoing[k] else g
                after[k]=clean(union_all([remainder,*incoming[k]])) if incoming[k] else clean(remainder)
            _,report["checks"][serie+"_after"]=check_partition(after,reference)
            corrected[serie]=after
            changes=[]
            for k,g in after.items():
                old=baseline[k]
                gain=project_area(g.difference(old),project)
                loss=project_area(old.difference(g),project)
                changes.append({"id":k,"label":group[k]["label"],"gain_m2":gain,"loss_m2":loss,
                                "changed":not g.equals(old)})
            report["products"][serie]={"changes":changes}
            for stage,geoms in (("avant",baseline),("apres",after)):
                fs=[]
                for k,g in geoms.items():
                    geom=mapping(g);require(shape(json.loads(json.dumps(geom))).equals(g),"Sérialisation")
                    fs.append({"type":"Feature","id":k,"properties":{"observation_id":k,"serie":serie,
                        "label":group[k]["label"],"stage":stage,"historical_boundary_certified":False,
                        "geometry_status":"EXPERIMENTAL_NON_VALIDE","composition_observation_year":1957,
                        "geometry_edition":"2020-11-20","corrections_communales_candidates":stage=="apres"},
                        "geometry":geom})
                name=f"CA02_F05B2_{serie}_{stage}_NON_VALIDE.geojson"
                products[name]=serial({"type":"FeatureCollection","provenance":provenance,"features":fs})
                report["products"][serie][stage]={"file":name,"sha256":hashlib.sha256(products[name]).hexdigest()}
        for i in range(1,17):
            require(corrected["P"][f"CA-S08-P-{i:02}"].equals(corrected["H"][f"CA-S08-H-{i:02}"]),
                    "Divergence P/H hors Aix")
        require(corrected["P"]["CA-S08-P-17"].equals(union_all([corrected["H"]["CA-S08-H-17"],
                    corrected["H"]["CA-S08-H-18"]])),"Union Aix")
        report["checks"]["P_H"]={"identiques_hors_Aix":16,"union_Aix":True}
        for name,raw in products.items():(a.output/name).write_bytes(raw)
        report["status"]="EXPERIMENTATION_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
        print(json.dumps({"status":report["status"],"masks":details,"total_mask_area_m2":report["total_mask_area_m2"],
                          "checks":report["checks"],"products":report["products"]},ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA02_F05B2.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
