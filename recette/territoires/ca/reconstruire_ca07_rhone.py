#!/usr/bin/env python3
"""CA07.2B : reconstruire une emprise candidate du Rhône antérieur à 1967.

Le COG commence en 1943 : ne certifie pas la limite en février 1942.
Défaire les rattachements de communes entières sur le même fond IGN 2020.
Aucune correction parcellaire, aucun découpage du Gier.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import mapping, shape
from shapely.ops import transform
from projeter_ca02_f05a import ROOT, ARCHIVE_SHA, require, serial, check_partition
from inventorier_ca02_f05b1 import MVT_SHA, COLS, digest
from moteur_ca03_corrections import read_layers
from moteur_ca03_partitions import clean
from projeter_ca06_correze import H_SHA

DATES=("1943-01-01","2020-01-01")
EXPECTED={("1967-12-31","01"):6,("1967-12-31","38"):23,("1971-04-01","38"):1}
LIMITS=[
    "Univers COG depuis le 1er janvier 1943; stabilité entre 1942 et 1943 à confirmer indépendamment.",
    "Emprises IGN 2020 natives, non limites historiques attestées.",
    "Les préfixes départementaux et les filiations de communes ne prouvent pas la stabilité des limites parcellaires.",
    "Colombier-Saugnieu : cession à Saint-Bonnet-de-Mure en 1967, rattachement en 1971, rétablissement des limites primitives annoncé en 1972; les deux communes relèvent du même département d'origine.",
    "Métropole de Lyon comprise dans le périmètre départemental de référence IGN 69.",
    "Aucune mutation parcellaire, réparation, généralisation ou correction de frontière nationale appliquée.",
    "Aucun découpage par le Gier ni affectation archéologique automatique.",
]
SOURCES=[
    {"type":"loi","date":"1967-12-29","numero":"67-1205","uri":"https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000000880759"},
    {"type":"reponse_ministerielle","question":11466,"date":"1972-07-18","page":1524,
     "uri":"https://www.senat.fr/comptes-rendus-seances/5eme/pdf/1972/07/q19720718_1508_1528.pdf#page=18",
     "qualification":"Fac-similé contrôlé; atteste le décret du 5 mars 1971 et l'arrêté préfectoral du 22 juin 1972; actes originaux à acquérir."},
]

def read_csv(path):
    with path.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))

def inventory(hist,moves):
    def active(date):
        rows=[r for r in hist if r["TYPECOM"]=="COM" and r["DATE_DEBUT"]<=date
              and (not r["DATE_FIN"] or date<r["DATE_FIN"])]
        require(len(rows)==len({r["COM"] for r in rows}),"Codes COM dupliqués")
        return {r["COM"]:r for r in rows}
    initial,final=map(active,DATES)
    selected=[r for r in moves if DATES[0]<r["DATE_EFF"]<=DATES[1] and r["COM_AV"] and r["COM_AP"]
              and (r["COM_AV"][:2]=="69")!=(r["COM_AP"][:2]=="69")]
    require(len(selected)==30 and all(r["MOD"]=="41" and r["TYPECOM_AV"]==r["TYPECOM_AP"]=="COM"
            and r["COM_AP"].startswith("69") and r["COM_AV"] in initial for r in selected),"30 entrées entières")
    require(Counter((r["DATE_EFF"],r["COM_AV"][:2]) for r in selected)==EXPECTED,"Parité des transferts")
    require(len({r["COM_AP"] for r in selected})==30,"Codes transférés distincts")
    codes={r["COM_AP"] for r in selected}
    later=[r for r in moves if "1967-12-31"<r["DATE_EFF"]<=DATES[1]
           and (r["COM_AV"] in codes or r["COM_AP"] in codes)]
    expected={("1971-04-01","41","38119","69299"),("1972-12-15","31","69274","69286"),
              ("1972-12-15","31","69286","69286")}
    require(len(later)==3 and {(r["DATE_EFF"],r["MOD"],r["COM_AV"],r["COM_AP"]) for r in later}==expected,
            "Filiation après rattachement")
    groups=defaultdict(list)
    for r in selected:
        code="69286" if r["COM_AP"]=="69274" else r["COM_AP"]
        groups[code].append({k:r[k] for k in COLS})
    require(len(groups)==29 and all(c in final for c in groups),"29 communes présentes en 2020")
    result={}
    for c,rr in sorted(groups.items()):
        origins={r["COM_AV"][:2] for r in rr}
        require(len(origins)==1,"Origines mixtes "+c)
        result[c]={"code_2020":c,"label_2020":final[c]["LIBELLE"],"departement_origine":origins.pop(),"observations":rr}
    require(Counter(v["departement_origine"] for v in result.values())=={"01":5,"38":24},"Répartition des masques")
    universe={c for c in final if c.startswith("69")}
    require(len(universe)==267 and sum(c.startswith("69") for c in initial)==269,"Univers COG Rhône")
    require(set(result)<=universe,"Masques hors Rhône")
    return result,universe,{"com_1943":269,"com_2020":267,"com_retenues_2020":238,"lignes":30,"masques":29,
                             "filiations":[{k:r[k] for k in COLS} for r in later]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("archive","historique","mouvements","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(digest(a.archive)==ARCHIVE_SHA and digest(a.historique)==H_SHA and digest(a.mouvements)==MVT_SHA,"Empreintes")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca07.rhone.avant1967.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"sources":SOURCES,
            "archive_sha256":ARCHIVE_SHA,"historique_sha256":H_SHA,"mouvements_sha256":MVT_SHA,
            "geometry_reference_date":"2020-01-01","checks":{}}
    try:
        hist,moves=read_csv(a.historique),read_csv(a.mouvements)
        require(len(moves)==13734,"Effectif COG")
        registry,universe,report["counts"]=inventory(hist,moves)
        report["registry"]=registry
        with TemporaryDirectory() as t:
            layers,report["inventory"]=read_layers(a.archive,universe,set(),Path(t))
        ds={c:g for c,(g,_) in layers["DEPARTEMENT"].items()}
        cs={c:g for c,(g,_) in layers["COMMUNE"].items()}
        require(all(at["TYPE"]=="COM" and at["INSEE_DEP"]=="69" for _,at in layers["COMMUNE"].values()),"Statuts Rhône IGN")
        _,report["checks"]["communes_69"]=check_partition(cs,ds["69"])
        areas={d:clean(union_all([cs[c] for c in sorted(registry) if registry[c]["departement_origine"]==d])) for d in ("01","38")}
        rhone=clean(union_all([cs[c] for c in sorted(universe-set(registry))]))
        _,report["checks"]["rhone_2020_partition"]=check_partition({"01":areas["01"],"38":areas["38"],"69":rhone},ds["69"])
        require(rhone.equals(ds["69"].difference(union_all(list(areas.values())))),"Parité soustraction/union des 238 communes")
        ref=union_all([ds[d] for d in ("01","38","69")])
        after={"01":clean(union_all([ds["01"],areas["01"]])),"38":clean(union_all([ds["38"],areas["38"]])),"69":rhone}
        _,report["checks"]["trois_departements"]=check_partition(after,ref)
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        report["surfaces_reference_m2"]={k:transform(project,g).area for k,g in areas.items()}
        report["surfaces_departements_reference_m2"]={k:transform(project,g).area for k,g in after.items()}
        def write(name,geoms,props):
            fs=[]
            for k,g in sorted(geoms.items()):
                geom=mapping(g)
                require(shape(json.loads(json.dumps(geom))).equals(g),"Sérialisation "+k)
                fs.append({"type":"Feature","id":k,"geometry":geom,"properties":{
                    **props(k),"historical_boundary_certified":False,"status":"CANDIDAT_NON_PUBLIABLE"}})
            raw=serial({"type":"FeatureCollection","features":fs,"provenance":{
                "archive_sha256":ARCHIVE_SHA,"geometry_reference_date":"2020-01-01","limits":LIMITS}})
            (a.output/name).write_bytes(raw)
            return {"features":len(fs),"sha256":hashlib.sha256(raw).hexdigest()}
        report["products"]={
            "departements":write("CA07-2B-Ain-Isere-Rhone-CANDIDAT.geojson",after,lambda k:{"departement_origine":k}),
            "masques":write("CA07-2B-rattachements-CANDIDATS.geojson",{c:cs[c] for c in registry},
                           lambda c:{"departement_origine":registry[c]["departement_origine"],"code_2020":c})}
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport_CA07_2B.json").write_bytes(serial(report))
        print(json.dumps({k:v for k,v in report.items() if k not in ("registry","inventory")},ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
