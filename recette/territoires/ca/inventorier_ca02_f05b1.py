#!/usr/bin/env python3
"""CA02-F05B1 : inventaire des candidats géométriques pour les mouvements F03.
Ne produit ni géométrie historique ni correspondance validée. Les codes et
libellés exacts sont des indices; la continuité territoriale reste à établir.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import tempfile
import unicodedata

import shapefile
from py7zr import SevenZipFile
from pyproj import CRS
from shapely.geometry import shape
from shapely.validation import explain_validity
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, ARCHIVE_SHA, compositions, read_pinned, require, serial,
)

MVT_SHA = "8b339fad8232e97233af3fd9468715af845e2cf8b14cb67b24d9a301ef8645f1"
PKG = "ADMIN-EXPRESS-COG_2-1__SHP__FRA_2020-11-20.7z"
REF = "2020-01-01"
COLS = ("MOD","DATE_EFF","TYPECOM_AV","COM_AV","LIBELLE_AV",
        "TYPECOM_AP","COM_AP","LIBELLE_AP")

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def norm(x):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(x).casefold())
                            if not unicodedata.combining(c)).replace("-"," ").replace("'"," ").replace("’"," ").split())

def priority(moves, groups):
    # Projection statique, pas appartenance historique prouvée.
    maps = {s:{c:k for k,v in g.items() for c in v["codes"]} for s,g in groups.items()}
    for m in maps.values():
        require(m["2A"]==m["2B"],"Corse non commune à la série")
        m["20"]=m["2A"]
    inter=[]; selected=[]; unresolved=[]
    for row in moves:
        a,b=row["COM_AV"],row["COM_AP"]
        if not (a and b and a[:2]!=b[:2] and row["DATE_EFF"]>"1957-12-31"):
            continue
        inter.append(row)
        if any(a[:2] not in m or b[:2] not in m for m in maps.values()):
            unresolved.append({k:row[k] for k in COLS});continue
        transitions={s:[m[a[:2]],m[b[:2]]] for s,m in maps.items()}
        if any(x!=y for x,y in transitions.values()):
            selected.append({**{k:row[k] for k in COLS},"transitions_projection_1957":transitions})
    require(len(inter)==912 and not unresolved and len(selected)==29,
            "Parité F03 : "+str((len(inter),len(unresolved),len(selected))))
    selected.sort(key=lambda r:(r["DATE_EFF"],r["COM_AV"],r["COM_AP"],r["MOD"]))
    require(sum(r["DATE_EFF"]<=REF for r in selected)==29,"Incidence millésime à réexaminer")
    return selected

def connected_events(moves, case):
    # First identify parallel rows in the same event, then later rows
    # connected by code AND administrative status. A merged parent is only
    # a search lead, not a reconstruction of the original territory.
    known={(case["TYPECOM_AV"],case["COM_AV"]),(case["TYPECOM_AP"],case["COM_AP"])}
    selected=[]
    dates=sorted({r["DATE_EFF"] for r in moves if case["DATE_EFF"]<=r["DATE_EFF"]<=REF})
    for date in dates:
        rows=[r for r in moves if r["DATE_EFF"]==date]
        pending=list(rows)
        while True:
            hits=[r for r in pending if any((r["TYPECOM_"+side],r["COM_"+side]) in known
                                          for side in ("AV","AP"))]
            if not hits:break
            for r in hits:
                selected.append({k:r[k] for k in COLS})
                for side in ("AV","AP"):
                    if r["COM_"+side]:
                        known.add((r["TYPECOM_"+side],r["COM_"+side]))
                pending.remove(r)
    return selected

def scan_layer(path, cases):
    cpg=path.with_suffix(".cpg")
    enc=cpg.read_text(errors="replace").strip() if cpg.exists() else "cp1252"
    enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8","65001":"utf-8"}.get(enc.upper(),enc)
    reader=shapefile.Reader(str(path),encoding=enc)
    try:
        crs=CRS.from_wkt(path.with_suffix(".prj").read_text(encoding="utf-8"))
        result={"shape_type":reader.shapeTypeName,"crs":crs.to_string(),
                "fields":[list(f) for f in reader.fields[1:]],"rows":len(reader),
                "matches":[]}
        if reader.shapeType not in (5,15,25):
            result["status"]="NON_POLYGONAL";return result
        bycode=collections.defaultdict(list); byname=collections.defaultdict(list)
        for i,c in enumerate(cases):
            for side in ("AV","AP"):
                bycode[c["COM_"+side]].append((i,side))
                byname[norm(c["LIBELLE_"+side])].append((i,side))
            # Include linked codes, including Cormicy and preserved COMA/COMD.
            # Do not conflate matches through these extra search leads with
            # original before/after matches.
            for code in sorted({r["COM_"+side] for r in c["connected_events"]
                                for side in ("AV","AP") if r["COM_"+side]}
                               - {c["COM_AV"],c["COM_AP"]}):
                bycode[code].append((i,"LIE"))
        for rec in reader.iterRecords():
            attrs=rec.as_dict(); hits=collections.defaultdict(list)
            # Toutes les valeurs textuelles exactes sont signalées avec le nom
            # du champ : ne pas assimiler un code parent à un code propre.
            for field,value in attrs.items():
                if not isinstance(value,str):
                    continue
                value=value.strip()
                for i,side in bycode.get(value,[]):
                    hits[i].append({"side":side,"kind":"code_exact","field":field,"value":value})
                for i,side in byname.get(norm(value),[]):
                    hits[i].append({"side":side,"kind":"libelle_normalise_exact","field":field,"value":value})
            if not hits:continue
            try:
                g=shape(reader.shape(rec.oid).__geo_interface__)
                quality={"type":g.geom_type,"valid":bool(g.is_valid),"empty":bool(g.is_empty),
                         "reason":explain_validity(g),"bounds":list(g.bounds) if not g.is_empty else None}
            except Exception as exc:
                quality={"error":str(exc)}
            for i,match in sorted(hits.items()):
                result["matches"].append({"case_index":i,"record_index":rec.oid,"evidence":match,
                                           "attributes":attrs,"geometry_diagnostic":quality})
        result["status"]="INVENTAIRE_CANDIDATS_NON_VALIDES"
        return result
    finally:
        reader.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--mouvements",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca02.f05b1.v2","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"archive_sha256":ARCHIVE_SHA,
            "mouvements_sha256":MVT_SHA,"geometry_edition":"2020-11-20","cog_reference":REF,
            "limits":["Codes et noms exacts : indices, non validation d'identité ou de géométrie historique.",
                      "Mouvements connexes par code et statut à partir de la date du transfert jusqu’au COG 2020; pistes, non filiation territoriale prouvée.",
                      "Transferts parcellaires F04 hors de cet inventaire; aucune correction appliquée.",
                      "Absence dans l'archive ne démontre pas l'absence de géométrie dans d'autres fonds."]}
    try:
        require(a.archive.name==PKG and digest(a.archive)==ARCHIVE_SHA,"Archive IGN")
        require(digest(a.mouvements)==MVT_SHA,"Empreinte COG")
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f);require(set(COLS)<=set(reader.fieldnames or []),"Colonnes COG");moves=list(reader)
        require(len(moves)==13734,"Cardinalité COG")
        src,_=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        corpus,_=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        names={f["properties"]["nom"]:f["properties"]["code"] for f in src["features"]
               if f["properties"]["code"] in METRO}
        cases=priority(moves,compositions(corpus,names))
        for c in cases:
            c["connected_events"]=connected_events(moves,c)
        report["cases"]=cases;report["layers"]={}
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)
            with SevenZipFile(a.archive,"r") as arc:
                files=arc.getnames()
                report["all_shp"]=sorted(n for n in files if n.lower().endswith(".shp"))
                # ENTITE_RATTACHEE is the delivered class of attached entities.
                # Inventory it explicitly instead of assuming COMMUNE in its name.
                candidates=[n for n in report["all_shp"]
                            if PurePosixPath(n).stem.upper() in
                            {"COMMUNE","COMMUNE_CARTO","ENTITE_RATTACHEE","CHFLIEU_ENTITE_RATTACHEE"}]
                require(any(PurePosixPath(n).stem.upper()=="ENTITE_RATTACHEE" for n in candidates),
                        "Couche des entités rattachées absente")
                require(candidates,"Aucune couche communale détectée")
                lookup={n.casefold():n for n in files}
                targets=[]
                for shp in candidates:
                    for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                        target=lookup.get((shp[:-4]+ext).casefold())
                        if target is None:
                            require(ext==".cpg","Composant manquant "+shp+ext);continue
                        path=PurePosixPath(target)
                        require(not path.is_absolute() and ".." not in path.parts,"Chemin archive interdit")
                        targets.append(target)
                arc.extract(path=out,targets=sorted(set(targets)))
            for shp in candidates:
                report["layers"][shp]=scan_layer(out/shp,cases)
        summary=[]
        for i,c in enumerate(cases):
            matches=[(layer,m) for layer,v in report["layers"].items()
                     for m in v["matches"] if m["case_index"]==i]
            summary.append({"case_index":i,"before":c["COM_AV"],"after":c["COM_AP"],
                "label":c["LIBELLE_AV"],"date":c["DATE_EFF"],
                "layers_with_matches":sorted(set(l for l,m in matches)),
                "match_records":len(matches),
                "code_fields":sorted(set(e["field"] for l,m in matches for e in m["evidence"]
                                         if e["kind"]=="code_exact")),
                "before_code_match":any(e["kind"]=="code_exact" and e["side"]=="AV"
                                        for l,m in matches for e in m["evidence"]),
                "after_code_match":any(e["kind"]=="code_exact" and e["side"]=="AP"
                                       for l,m in matches for e in m["evidence"])})
        report["summary"]=summary
        # Compact evidence for review through CI logs, not just totals.
        report["targeted_review"]=[]
        for i,c in enumerate(cases):
            matches=[(layer,m) for layer,v in report["layers"].items() for m in v["matches"]
                     if m["case_index"]==i and PurePosixPath(layer).stem.upper()!="COMMUNE_CARTO"]
            report["targeted_review"].append({
                "case_index":i,"label":c["LIBELLE_AV"],"mod":c["MOD"],
                "connected_events":c["connected_events"],
                "candidates":[{"layer":PurePosixPath(l).stem,"attributes":m["attributes"],
                               "evidence":m["evidence"],"geometry_diagnostic":m["geometry_diagnostic"]}
                              for l,m in matches]})
        for item in report["targeted_review"]:
            print("CA02_REVIEW "+json.dumps(item,ensure_ascii=False),flush=True)
        report["status"]="INVENTAIRE_ACHEVE_NON_VALIDE_NON_PUBLIABLE"
        print(json.dumps({"status":report["status"],"all_shp":report["all_shp"],
                          "layers":{k:{"rows":v["rows"],"fields":v["fields"],"status":v["status"],
                                      "matches":len(v["matches"])} for k,v in report["layers"].items()},
                          "summary":summary},ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA02_F05B1.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
