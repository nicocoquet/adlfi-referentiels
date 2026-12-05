#!/usr/bin/env python3
"""CA09.3B : modèle régional de 1984, projection métropolitaine candidate.
Ne crée aucune direction administrative ni aucune autorité SER.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unicodedata
import shapely
from shapely import union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform
from pyproj import Transformer
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, PARIS, ARCHIVE_SHA, ALIASES, read_pinned, require,
    serial, check_partition,
)
from inventorier_ca02_f05b1 import MVT_SHA, COLS, digest
from moteur_ca03_partitions import clean
from moteur_ca03_corrections import read_layers, selection, ATTACHED
from appliquer_ca06_corrections import apply

REG_COMMIT="dc59c390bea7b2c610fb910e910cee0e31d7d621"
REG_PATH="recette/territoires/ca/ca09-regionalisation-1984-CANDIDAT.json"
REG_BLOB="9b42442f17cd604210b02f262d7216f5863edc1e"
DATE="1984-11-24" # Date de publication, non date d'effet
PROJECT=Transformer.from_crs(4326,2154,always_xy=True).transform
LIMITS=[
 "Annexe I consolidée au 04/08/2000, version strictement 1984 non acquise; restitution candidate.",
 "La publication du 24/11/1984 sert de date diagnostique, aucune date d'effet déduite.",
 "Modèle territorial régional, non liste des directions P/H effectivement constituées.",
 "Projection sur fond IGN 2020 natif; correction communale Gernicourt candidate.",
 "Transfert Les Angles/Avignon 2007 connu mais non corrigé; autres transferts parcellaires non exhaustivement recensés.",
 "Les quatre régions ultramarines sont documentées, non projetées dans cette recette. Guadeloupe : Saint-Barthélemy et Saint-Martin sortis en 2007; Mayotte non incluse.",
 "Les frontières historiques ne sont pas certifiées. Aucune réparation, simplification ou accrochage.",
]
def key(n):
    n=unicodedata.normalize("NFKC",n).replace("’","'").replace("‐","-")
    return n.casefold().replace(" ","-")
def area(g):return transform(PROJECT,g).area

def compositions(reg,src,rows):
    names={key(f["properties"]["nom"]):f["properties"]["code"] for f in src["features"]}
    require(len(names)==101,"Libellés source")
    require(names[key("La Réunion")]=="974","Libellé Réunion")
    names[key("Réunion")]="974"
    groups={};all_codes=[]
    for r in reg["regions"]:
        codes=[names[key(n)] for n in r["departements"]]
        all_codes.extend(codes)
        require(len(codes)==len(set(codes)),"Doublon régional")
        groups[r["id"]]={**r,"codes":sorted(codes)}
    require(len(groups)==26 and Counter(all_codes)==Counter(METRO|{"971","972","973","974"}),"100 départements")
    metro={k:r for k,r in groups.items() if r["perimetre"]=="METROPOLE"}
    require(len(metro)==22 and set(c for r in metro.values() for c in r["codes"])==METRO,"Métropole")
    # Vérification indépendante des 45 liens par expansion des observations 1965.
    for serie,expected in (("P",(21,22,20)),("H",(22,23,20))):
        old={};new={k:set(r["codes"]) for k,r in metro.items()}
        for r in rows:
            if r["source_id"]!="CA-S15" or r["serie"]!=serie:continue
            ts=r["composition_source"].split(", ");cs=set()
            paired={"Seine","Seine-et-Oise"}.intersection(ts)
            if paired:
                require(paired=={"Seine","Seine-et-Oise"},"Paris 1965");cs.update(PARIS)
            for n in ts:
                if n in paired:continue
                if n=="Corse":cs.update(("2A","2B"))
                else:cs.add(names[key(ALIASES.get(n,n))])
            old[r["id"]]=cs
        require(Counter(c for cs in old.values() for c in cs)==Counter(METRO),"1965 partition")
        found={}
        for i,a in old.items():
            for j,b in new.items():
                x=a&b
                if x:
                    found[i,j]=(x,"identique" if a==b else "inclusion_origine" if x==a else "inclusion_destination" if x==b else "recouvrement_partiel")
        tr=next(t for t in reg["transitions1965_to_regional_model"] if t["serie"]==serie)
        require(len(tr["edges"])==len(found),"Effectifs liens")
        for e in tr["edges"]:
            require(found[e["from"],e["to"]]==({names[key(n)] for n in e["comparison_units"]},e["relation"])
                and e["institutional_successor"] is None,"Relation 1965/1984")
        require((len(old),len(found),sum(v[1]=="identique" for v in found.values()))==expected,"Non-régression")
    return metro

def audit(moves,groups):
    owners={c:k for k,r in groups.items() for c in r["codes"]}
    missing=[];cross=[];within=[];other=[]
    def dep(c):return c[:3] if c.startswith("97") else c[:2]
    for r in moves:
        if not DATE<r["DATE_EFF"]<="2020-01-01":continue
        row={k:r[k] for k in COLS};a,b=r["COM_AV"],r["COM_AP"]
        if not a or not b:missing.append(row);continue
        a,b=dep(a),dep(b)
        if a==b:continue
        if a not in owners or b not in owners:other.append(row);continue
        if owners[a]!=owners[b]:
            cross.append({**row,"target":owners[a],"donor":owners[b]})
        else:within.append(row)
    require(len(cross)==1 and (cross[0]["COM_AV"],cross[0]["COM_AP"],cross[0]["MOD"],cross[0]["DATE_EFF"])==("02344","51664","41","2016-12-31"),"Gernicourt")
    require(len(within)==5 and not other,"Audit métropole")
    require(len(missing)==19 and sum(r["COM_AP"].startswith("976") for r in missing)==17 and
            {r["COM_AV"] for r in missing if r["COM_AV"]}=={"97123","97127"},"Audit outre-mer")
    return {"cross":cross,"within_region":within,"missing_endpoints":missing,"other":other}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("archive","mouvements","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    require(digest(a.archive)==ARCHIVE_SHA and digest(a.mouvements)==MVT_SHA,"Empreintes")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca09.regional1984.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"checks":{},"products":{}}
    try:
        reg,rsha=read_pinned(REG_COMMIT,REG_PATH,REG_BLOB)
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        rows,csha=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        groups=compositions(reg,src,rows)
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:moves=list(csv.DictReader(f))
        require(len(moves)==13734,"Effectif COG")
        ar=audit(moves,groups);report["audit"]=ar
        require(ATTACHED["02344"]==("51664","51171","COMD"),"Sélection antérieure")
        with TemporaryDirectory() as t:
            layers,report["inventory"]=read_layers(a.archive,{"51171"},{"51664"},Path(t))
        ds={k:g for k,(g,_) in layers["DEPARTEMENT"].items()}
        ref,report["checks"]["native"]=check_partition(ds)
        before={k:clean(union_all([ds[c] for c in r["codes"]])) for k,r in groups.items()}
        _,report["checks"]["before"]=check_partition(before,ref)
        r=ar["cross"][0];g,meta=selection(r,layers,ds,PROJECT)
        after,applied,pending,checks=apply(before,[{"id":"02344","mask_id":"02344","target":r["target"],"donor":r["donor"]}],{"02344":g},ref)
        require(applied==["02344"] and not pending,"Correction")
        report["checks"]["after"]=checks;report["mask"]=meta
        require(r["target"]=="CA09-REG-02" and r["donor"]=="CA09-REG-13","Ressorts")
        report["changed_regions"]=[k for k in sorted(before) if not before[k].equals(after[k])]
        require(report["changed_regions"]==["CA09-REG-02","CA09-REG-13"],"Deux régions")
        prov={"schema":report["schema"],"status":"CANDIDAT_NON_PUBLIABLE","historical_boundary_certified":False,
            "registre_commit":REG_COMMIT,"registre_blob":REG_BLOB,"registre_sha256":rsha,"names_sha256":ssha,"corpus_sha256":csha,
            "archive_sha256":ARCHIVE_SHA,"mouvements_sha256":MVT_SHA,"geometry_reference_date":"2020-01-01",
            "date_acte":"1984-11-20","date_publication":DATE,"date_effet":None,"scope":"METROPOLE","limits":LIMITS}
        for stage,gs in (("avant",before),("apres",after)):
            features=[]
            for k,geom in sorted(gs.items()):
                props={x:v for x,v in groups[k].items() if x!="geometry"}
                features.append({"type":"Feature","id":k,"geometry":mapping(geom),"properties":{
                    **props,"geometry_status":"CANDIDAT_NON_PUBLIABLE","historical_boundary_certified":False,
                    "stage":stage,"institutional_authority_id":None}})
            raw=serial({"type":"FeatureCollection","provenance":prov,"features":features})
            rt={f["id"]:shape(f["geometry"]) for f in json.loads(raw)["features"]}
            require(all(rt[k].equals(v) for k,v in gs.items()),"Sérialisation")
            check_partition(rt,ref)
            name=f"CA09-3-1984-regions-METROPOLE-{stage}-CANDIDAT.geojson"
            (a.output/name).write_bytes(raw)
            report["products"][stage]={"file":name,"features":len(features),"sha256":hashlib.sha256(raw).hexdigest(),
                "surface_reference_m2":{k:area(v) for k,v in gs.items()}}
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport_CA09_3B.json").write_bytes(serial(report))
        print(json.dumps({k:v for k,v in report.items() if k not in ("audit","inventory","limits")},ensure_ascii=False),flush=True)

if __name__=="__main__":main()
