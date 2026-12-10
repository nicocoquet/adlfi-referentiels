#!/usr/bin/env python3
"""CA03.2 : réaffectations expérimentales multi-profils sur IGN natif 2020.

Un masque est sélectionné par code propre, statut et parent, indépendamment
du profil. Sa pertinence est déterminée par l'audit de chaque partition.
Les transferts parcellaires et les fusions simples non résolues restent hors
traitement. Aucune restitution historique certifiée.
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
from shapely import union_all
from shapely.geometry import shape, mapping
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, ARCHIVE_SHA, read_pinned, require, serial, valid, check_partition,
)
from inventorier_ca02_f05b1 import MVT_SHA, PKG, COLS, REF, digest, norm
from moteur_ca03_partitions import PROFILES, build_partition, refinement, audit, clean
from corriger_ca02_f05b2 import ATTACHED as LEGACY_ATTACHED, LYON, project_area

# Registre de sélection candidat : F05B1 v2 et CA03.1, logs collationnés.
ATTACHED = {**LEGACY_ATTACHED, "02285": ("02285","59545","COMA")}
AUTONOMOUS = LYON | {"62909"}
UNRESOLVED = {
    "28131":"Dommerville : EN_ATTENTE_ARCHIVES ; masque cadastral 950 non intégré.",
    "80072":"Beauvoir-Rivière : fusion simple ; aucun contour propre retrouvé dans IGN 2020.",
}
EXPECTED = {"1957":{"masks":28,"unresolved":{"28131"}},
            "1965":{"masks":5,"unresolved":{"28131","80072"}}}
LIMITS = [
    "Réaffectations expérimentales de contours contemporains, non limites historiques attestées.",
    "Dates diagnostiques des profils, non dates d'effet des actes.",
    "Mouvements parcellaires F04 et mouvements sans deux codes non traités.",
    "Dommerville et Beauvoir-Rivière non résolues ; aucune substitution de la commune absorbante.",
    "Les préfixes COG ne prouvent pas l'appartenance historique ; compositions candidates.",
    "Toutes les géométries proviennent de la même archive IGN 2020 non généralisée.",
    "Aucune réparation, simplification ou accrochage implicite.",
]

def read_layers(archive, commune_codes, entity_codes, root):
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
    data={}; inventory={}
    for layer,path in layers.items():
        crs=CRS.from_wkt(path.with_suffix(".prj").read_text(encoding="utf-8"))
        require(crs.to_epsg()==4326,"CRS inattendu "+layer)
        cpg=path.with_suffix(".cpg")
        enc=cpg.read_text(errors="replace").strip() if cpg.exists() else "cp1252"
        enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8","65001":"utf-8"}.get(enc.upper(),enc)
        wanted=METRO if layer=="DEPARTEMENT" else commune_codes if layer=="COMMUNE" else entity_codes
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


def selection(case, layers, ds, project):
    old,new=case["COM_AV"],case["COM_AP"]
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
        require(case["MOD"]=="41" and code in AUTONOMOUS,"Mutation non prévue "+old)
        g,attrs=layers["COMMUNE"][code]
        require(attrs["TYPE"]=="COM","Statut communal "+code)
        dept=str(attrs["INSEE_DEP"]);layer="COMMUNE"
    require(norm(attrs["NOM_COM"])==norm(case["LIBELLE_AV"]),"Libellé "+code)
    require(dept==new[:2] and ds[dept].covers(g),"Masque hors département source "+code)
    details={"old":old,"new":new,"date_cog":case["DATE_EFF"],"label":case["LIBELLE_AV"],
             "layer":layer,"own_code":code,"parent_code":parent,"id_ign":attrs["ID"],
             "source_department":dept,"surface_reference_m2":project_area(g,project),
             "status":"MASQUE_CONTEMPORAIN_CANDIDAT_NON_CERTIFIE"}
    return g,details

def run_profile(year,groups,cases,ds,reference,masks,details,project,provenance,output):
    result={"checks":{},"products":{},"masks":[],"unresolved":[]}
    seen=set()
    for c in cases:
        key=(c["DATE_EFF"],c["COM_AV"],c["COM_AP"],c["MOD"])
        require(key not in seen,"Mutation dupliquée")
        seen.add(key)
        if c["COM_AV"] in UNRESOLVED:
            result["unresolved"].append({"case":c,"reason":UNRESOLVED[c["COM_AV"]]})
        else:
            require(key in masks,"Masque manquant")
            result["masks"].append({**details[key],"transitions":c["transitions"],"key":list(key)})
    require(len(result["masks"])==EXPECTED[year]["masks"],"Effectif masques "+year)
    require({x["case"]["COM_AV"] for x in result["unresolved"]}==EXPECTED[year]["unresolved"],
            "Ensemble non résolu "+year)
    for d,e in itertools.combinations(result["masks"],2):
        require(masks[tuple(d["key"])].intersection(masks[tuple(e["key"])]).area==0,
                "Recouvrement entre masques "+year)
    result["total_mask_area_m2"]=sum(d["surface_reference_m2"] for d in result["masks"])
    before_all={};after_all={}
    for serie,group in groups.items():
        baseline={k:clean(union_all([ds[c] for c in v["codes"]])) for k,v in group.items()}
        _,result["checks"][serie+"_before"]=check_partition(baseline,reference)
        before_all[serie]=baseline
        incoming=collections.defaultdict(list);outgoing=collections.defaultdict(list)
        applied=[]
        for d in result["masks"]:
            target,donor=d["transitions"][serie]
            if target==donor:continue
            g=masks[tuple(d["key"])]
            require(baseline[donor].covers(g),"Masque hors ressort donneur "+d["old"])
            incoming[target].append(g);outgoing[donor].append(g)
            applied.append(d["old"])
        after={}
        for k,g in baseline.items():
            remainder=g.difference(union_all(outgoing[k])) if outgoing[k] else g
            after[k]=clean(union_all([remainder,*incoming[k]])) if incoming[k] else clean(remainder)
        _,result["checks"][serie+"_after"]=check_partition(after,reference)
        after_all[serie]=after
        changes=[{"id":k,"label":group[k]["label"],
                  "gain_m2":project_area(g.difference(baseline[k]),project),
                  "loss_m2":project_area(baseline[k].difference(g),project),
                  "changed":not g.equals(baseline[k])} for k,g in after.items()]
        result["products"][serie]={"changes":changes,"applied":applied}
        for stage,geoms in (("avant",baseline),("apres",after)):
            fs=[]
            for k,g in geoms.items():
                geom=mapping(g)
                require(shape(json.loads(json.dumps(geom))).equals(g),"Sérialisation "+k)
                fs.append({"type":"Feature","id":k,"properties":{
                    "observation_id":k,"serie":serie,"label":group[k]["label"],"stage":stage,
                    "composition_source":group[k]["composition_source"],"observation_year":year,
                    "geometry_edition":"2020-11-20","historical_boundary_certified":False,
                    "geometry_status":"EXPERIMENTAL_NON_VALIDE","corrections_communales_candidates":stage=="apres"},
                    "geometry":geom})
            name=f"CA03_2_{year}_{serie}_{stage}_NON_VALIDE.geojson"
            raw=serial({"type":"FeatureCollection","provenance":{**provenance,"profile":PROFILES[year]},"features":fs})
            (output/name).write_bytes(raw)
            result["products"][serie][stage]={"file":name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)}
    for stage,geoms in (("before",before_all),("after",after_all)):
        for p,hs in refinement(groups).items():
            require(geoms["P"][p].equals(union_all([geoms["H"][h] for h in hs])),
                    "Raffinement P/H "+year+" "+stage+" "+p)
        result["checks"]["refinement_"+stage]=True
    return result

def verify_legacy(output, legacy, result):
    """Compare les 70 géométries et surfaces au générateur F05B2 indépendant."""
    old=json.loads((legacy/"rapport_CA02_F05B2.json").read_bytes())
    require(old["status"]=="EXPERIMENTATION_ACHEVEE_NON_VALIDE_NON_PUBLIABLE","Recette historique incomplète")
    require(result["total_mask_area_m2"]==old["total_mask_area_m2"],"Parité surface totale 1957")
    old_masks={d["old"]:d for d in old["masks"]}
    require(len(old_masks)==28,"Masques de référence")
    for d in result["masks"]:
        prior=old_masks[d["old"]]
        for field in ("new","date_cog","layer","own_code","parent_code","id_ign","surface_reference_m2"):
            require(d[field]==prior[field],"Parité masque "+d["old"]+"/"+field)
        require(d["transitions"]==prior["transitions_projection_1957"],"Parité transitions")
    count=0
    for serie in ("P","H"):
        require(result["products"][serie]["changes"]==old["products"][serie]["changes"],
                "Parité surfaces gagnées/perdues "+serie)
        for stage in ("avant","apres"):
            a=json.loads((legacy/old["products"][serie][stage]["file"]).read_bytes())
            b=json.loads((output/result["products"][serie][stage]["file"]).read_bytes())
            aa={f["id"]:f["geometry"] for f in a["features"]}
            bb={f["id"]:f["geometry"] for f in b["features"]}
            require(aa==bb,"Parité exacte coordonnées 1957 "+serie+" "+stage)
            count+=len(aa)
    require(count==70,"70 géométries comparées")
    return {"geometry_count":count,"coordinates_identical":True,"mask_attributes_identical":True,
            "surface_changes_identical":True}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--mouvements",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--legacy",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely 2.1.2 requis")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca03.corrections.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"profiles":{}}
    try:
        require(a.archive.name==PKG and digest(a.archive)==ARCHIVE_SHA,"Archive IGN")
        require(digest(a.mouvements)==MVT_SHA,"Empreinte COG")
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f);require(set(COLS)<=set(reader.fieldnames or []),"Colonnes COG");moves=list(reader)
        require(len(moves)==13734,"Cardinalité COG")
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        corpus,rsha=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        names={f["properties"]["nom"]:f["properties"]["code"] for f in src["features"] if f["properties"]["code"] in METRO}
        require(len(names)==96,"Libellés source")
        partitions={year:build_partition(corpus,names,p) for year,p in PROFILES.items()}
        audits={year:audit(moves,partitions[year],p) for year,p in PROFILES.items()}
        cases={}
        for audit_result in audits.values():
            for c in audit_result["prioritaires"]:
                key=(c["DATE_EFF"],c["COM_AV"],c["COM_AP"],c["MOD"])
                if c["COM_AV"] not in UNRESOLVED:cases[key]=c
        require(len(cases)==30,"30 masques uniques attendus")
        commune_codes=AUTONOMOUS|{v[1] for v in ATTACHED.values()}
        entity_codes={v[0] for v in ATTACHED.values()}
        with tempfile.TemporaryDirectory() as t:
            layers,report["inventory"]=read_layers(a.archive,commune_codes,entity_codes,Path(t))
        ds={c:g for c,(g,_) in layers["DEPARTEMENT"].items()}
        reference,report["source_check"]=check_partition(ds)
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        masks={};details={}
        for key,c in sorted(cases.items()):
            masks[key],details[key]=selection(c,layers,ds,project)
        provenance={"schema":report["schema"],"status":"NON_VALIDE_NON_PUBLIABLE",
                    "source_archive_sha256":ARCHIVE_SHA,"mouvements_sha256":MVT_SHA,
                    "source_commit":SOURCE_COMMIT,"source_git_blob":SOURCE_BLOB,"source_sha256":ssha,
                    "corpus_commit":CORPUS_COMMIT,"corpus_git_blob":CORPUS_BLOB,"corpus_sha256":rsha,
                    "geometry_edition":"2020-11-20","geometry_reference_date":REF,
                    "historical_boundary_certified":False,"limits":LIMITS,
                    "shapely":shapely.__version__,"geos":shapely.geos_version_string}
        report["provenance"]=provenance
        report["unique_mask_count"]=len(masks)
        for year in PROFILES:
            report["profiles"][year]=run_profile(year,partitions[year],audits[year]["prioritaires"],ds,
                                                reference,masks,details,project,provenance,a.output)
        report["regression_1957"]=verify_legacy(a.output,a.legacy,report["profiles"]["1957"])
        report["status"]="EXPERIMENTATION_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
        print(json.dumps({"status":report["status"],"unique_mask_count":len(masks),
                          "regression_1957":report["regression_1957"],"profiles":report["profiles"]},
                         ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA03_2.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
