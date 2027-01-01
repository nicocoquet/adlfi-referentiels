#!/usr/bin/env python3
"""CA03.1 : moteur paramétré de projection et audit des mutations, 1957/1965.

Les profils décrivent des observations documentaires, non des intervalles de
validité. Toutes les projections utilisent un même fond contemporain figé.
Le filtrage par préfixe COG est un diagnostic, non une preuve territoriale.
Les masques identifiés ne sont pas appliqués dans cette étape.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import tempfile

import shapely
from py7zr import SevenZipFile
from shapely import normalize, orient_polygons, union_all
from shapely.geometry import shape, mapping
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, DROM, ALIASES, PARIS, ARCHIVE_SHA, read_pinned,
    require, serial, check_partition, compositions as legacy_compositions,
)
from inventorier_ca02_f05b1 import (
    PKG, MVT_SHA, COLS, REF, digest, connected_events, scan_layer,
    priority as legacy_priority,
)

PROFILES = {
    "1957": {"source":"CA-S08", "acte":"1957-02-08", "publication":"1957-03-05",
             "diagnostic_date":"1957-12-31","counts":{"P":17,"H":18},"expected_priority":29},
    "1965": {"source":"CA-S15", "acte":"1965-01-11", "publication":"1965-01-21",
             "diagnostic_date":"1965-12-31","counts":{"P":21,"H":22},"expected_priority":7},
}
EXPECTED_1965 = {"80831","02285","79224","80072","52210","28131","02344"}
LIMITS = [
    "Compositions transcrites candidates, non nouvelle collation du Journal officiel.",
    "Date diagnostique de fin d'année, non date d'effet de l'acte.",
    "Projection statique des codes et libellés historiques; préfixe COG non preuve d'appartenance.",
    "Fond départemental IGN 2020 généralisé à 100 m; limites historiques non certifiées.",
    "Aucune mutation communale ou parcellaire appliquée à ces projections.",
    "Les mouvements sans deux codes et les échanges parcellaires sont hors filtre inter-préfixes.",
    "Dommerville reste en attente des archives; aucun masque cadastral ajouté.",
    "Inventaire communal et entités rattachées: indices géométriques, non continuité historique démontrée.",
]

def clean(g):
    return orient_polygons(normalize(g))

def build_partition(rows, names, profile):
    selected=[r for r in rows if r["source_id"]==profile["source"]]
    require(len(selected)==sum(profile["counts"].values()),"Effectif du profil")
    require(len({r["id"] for r in selected})==len(selected),"Identifiants dupliqués")
    groups={}
    for serie,count in profile["counts"].items():
        rs=sorted((r for r in selected if r["serie"]==serie),key=lambda r:r["id"])
        require(len(rs)==count,"Effectif série "+serie)
        groups[serie]={}; historical=[]
        for r in rs:
            labels=r["composition_source"].split(", ")
            require(len(labels)==len(set(labels)),"Libellé dupliqué")
            historical.extend(labels)
            pair={"Seine","Seine-et-Oise"}.intersection(labels)
            codes=[]
            if pair:
                require(pair=={"Seine","Seine-et-Oise"},"Départements parisiens séparés : modèle non applicable")
                codes.extend(sorted(PARIS))
            for n in labels:
                if n in pair:continue
                if n=="Corse":
                    codes.extend(["2A","2B"]);continue
                key=ALIASES.get(n,n)
                require(key in names,"Libellé sans projection candidate : "+n)
                codes.append(names[key])
            require(len(codes)==len(set(codes)),"Codes dupliqués dans le ressort")
            groups[serie][r["id"]]={"label":r["label"],"composition_source":r["composition_source"],
                                     "codes":sorted(codes)}
        require(len(historical)==len(set(historical))==90,"90 libellés historiques par série")
        require(collections.Counter(c for x in groups[serie].values() for c in x["codes"])==
                collections.Counter(METRO),"Partition des 96 codes "+serie)
    return groups

def refinement(groups):
    """Série H doit raffiner P pour ces deux profils seulement."""
    out={}
    for p,pv in groups["P"].items():
        pc=set(pv["codes"])
        hs=[h for h,hv in groups["H"].items() if set(hv["codes"])<=pc]
        require(hs and set().union(*(set(groups["H"][h]["codes"]) for h in hs))==pc,
                "H ne raffine pas P : "+p)
        out[p]=sorted(hs)
    require(collections.Counter(h for hs in out.values() for h in hs)==
            collections.Counter(groups["H"].keys()),"Raffinement non unique")
    return out

def audit(moves, groups, profile):
    maps={s:{c:k for k,v in g.items() for c in v["codes"]} for s,g in groups.items()}
    for m in maps.values():
        require(m["2A"]==m["2B"],"Corse non commune à la série")
        m["20"]=m["2A"]
    inter=[]; selected=[]; unresolved=[]; missing=[]
    for row in moves:
        if not profile["diagnostic_date"]<row["DATE_EFF"]<=REF:continue
        a,b=row["COM_AV"],row["COM_AP"]
        data={k:row[k] for k in COLS}
        if not a or not b:
            missing.append(data);continue
        if a[:2]==b[:2]:continue
        inter.append(data)
        if any(a[:2] not in m or b[:2] not in m for m in maps.values()):
            unresolved.append(data);continue
        transitions={s:[m[a[:2]],m[b[:2]]] for s,m in maps.items()}
        if any(x[0]!=x[1] for x in transitions.values()):
            selected.append({**data,"transitions":transitions})
    selected.sort(key=lambda r:(r["DATE_EFF"],r["COM_AV"],r["COM_AP"],r["MOD"]))
    require(not unresolved,"Préfixes non résolus : "+str(unresolved[:5]))
    require(len(selected)==profile["expected_priority"],"Effectif prioritaire inattendu")
    return {"inter_prefixes":len(inter),"prioritaires":selected,"extremites_absentes":missing,
            "non_resolus":unresolved}

def inventory(archive,moves,cases):
    require(archive.name==PKG and digest(archive)==ARCHIVE_SHA,"Archive IGN")
    cases=[{**c,"connected_events":connected_events(moves,c)} for c in cases]
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        with SevenZipFile(archive,"r") as arc:
            files=arc.getnames(); paths={}; targets=[]
            for layer in ("COMMUNE","ENTITE_RATTACHEE"):
                found=[n for n in files if PurePosixPath(n).name.upper()==layer+".SHP"]
                require(len(found)==1,"Couche non unique "+layer)
                s=found[0];paths[layer]=root/s
                lookup={n.casefold():n for n in files}
                for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                    target=lookup.get((s[:-4]+ext).casefold())
                    if target is None:
                        require(ext==".cpg","Composant manquant "+s+ext);continue
                    p=PurePosixPath(target)
                    require(not p.is_absolute() and ".." not in p.parts,"Chemin archive interdit")
                    targets.append(target)
            arc.extract(path=root,targets=sorted(set(targets)))
        layers={layer:scan_layer(path,cases) for layer,path in paths.items()}
    review=[]
    for i,c in enumerate(cases):
        item={"case":c,"candidates":[{"layer":layer,**m} for layer,v in layers.items()
                                    for m in v["matches"] if m["case_index"]==i]}
        review.append(item)
        print("CA03_REVIEW "+json.dumps(item,ensure_ascii=False),flush=True)
    return {"layers":layers,"review":review}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--mouvements",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    args=p.parse_args()
    require(not args.output.exists() and not args.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely 2.1.2 requis")
    args.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca03.moteur.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"profiles":{},"products":{}}
    try:
        require(digest(args.mouvements)==MVT_SHA,"Empreinte COG")
        with args.mouvements.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f);require(set(COLS)<=set(reader.fieldnames or []),"Colonnes COG");moves=list(reader)
        require(len(moves)==13734,"Cardinalité COG")
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        corpus,rsha=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        prov=src["provenance"]
        require(prov["archive_sha256"]==ARCHIVE_SHA and prov["generalisation_m"]==100 and
                prov["edition_IGN"]=="2020-11-20","Provenance IGN")
        features={f["properties"]["code"]:f for f in src["features"]}
        require(len(features)==len(src["features"])==101 and set(features)==METRO|DROM,"101 départements")
        names={features[c]["properties"]["nom"]:c for c in METRO}
        require(len(names)==96,"Libellés source non uniques")
        ds={c:shape(features[c]["geometry"]) for c in sorted(METRO)}
        ref,report["source_check"]=check_partition(ds)
        report["sources"]={"corpus_commit":CORPUS_COMMIT,"corpus_blob":CORPUS_BLOB,"corpus_sha256":rsha,
                           "source_commit":SOURCE_COMMIT,"source_blob":SOURCE_BLOB,"source_sha256":ssha,
                           "mouvements_sha256":MVT_SHA,"archive_sha256":ARCHIVE_SHA,
                           "source_reference":REF,"source_provenance":prov,
                           "shapely":shapely.__version__,"geos":shapely.geos_version_string}
        products={}; partitions={}; audits={}
        for year,profile in PROFILES.items():
            groups=build_partition(corpus,names,profile)
            partitions[year]=groups
            split=refinement(groups)
            a=audit(moves,groups,profile);audits[year]=a
            report["profiles"][year]={"profile":profile,"groups":groups,"refinement":split,
                                       "audit":a,"checks":{}}
            geoms={}
            for serie,group in groups.items():
                gs={k:clean(union_all([ds[c] for c in v["codes"]])) for k,v in group.items()}
                _,q=check_partition(gs,ref);report["profiles"][year]["checks"][serie]=q
                geoms[serie]=gs
                fs=[]
                for k,g in gs.items():
                    geom=mapping(g)
                    require(shape(json.loads(json.dumps(geom))).equals(g),"Sérialisation")
                    fs.append({"type":"Feature","id":k,"properties":{"observation_id":k,"serie":serie,
                        "label":group[k]["label"],"composition_source":group[k]["composition_source"],
                        "departements_source_2020":group[k]["codes"],"observation_year":year,
                        "geometry_status":"PROJECTION_CANDIDATE_NON_VALIDE",
                        "historical_boundary_certified":False,"corrections_appliquees":False},"geometry":geom})
                name=f"CA03_{year}_{serie}_projection_IGN2020_NON_VALIDE.geojson"
                products[name]=serial({"type":"FeatureCollection","provenance":{
                    "status":"NON_VALIDE_NON_PUBLIABLE","profile":profile,"sources":report["sources"],
                    "historical_boundary_certified":False,"limits":LIMITS},"features":fs})
            for k,hs in split.items():
                require(geoms["P"][k].equals(union_all([geoms["H"][h] for h in hs])),
                        "Raffinement géométrique "+year+" "+k)
            report["profiles"][year]["checks"]["refinement_P_H"]=True
        # Exact regression against the original F05A/F03 methods, not merely counts.
        require(partitions["1957"]==legacy_compositions(corpus,names),"Parité compositions 1957")
        old=legacy_priority(moves,partitions["1957"])
        require([{**{k:c[k] for k in COLS},"transitions":c["transitions_projection_1957"]} for c in old]
                ==audits["1957"]["prioritaires"],"Parité lignes prioritaires 1957")
        require({c["COM_AV"] for c in audits["1965"]["prioritaires"]}==EXPECTED_1965,"Sept cas 1965")
        # Regional comparison, preserving exact source labels and membership sets.
        regions=[r for r in corpus if r["source_id"]=="CA-S40"]
        require(len(regions)==21,"21 régions source 1960")
        def key(labels):
            return frozenset(ALIASES.get(n,n) for n in labels.split(", "))
        keys={key(r["composition_source"]):r["id"] for r in regions}
        require(len(keys)==21,"Compositions régionales distinctes")
        matches={}
        for serie,group in partitions["1965"].items():
            matches[serie]={k:keys.get(key(v["composition_source"])) for k,v in group.items()}
        require(sum(x is not None for x in matches["P"].values())==21 and
                sum(x is not None for x in matches["H"].values())==20,"Concordance régionale")
        report["comparison_CA_S40_CA_S15"]=matches
        report["regression_1957"]={"compositions":True,"priority_rows":True}
        report["inventory_1965"]=inventory(args.archive,moves,audits["1965"]["prioritaires"])
        for name,raw in products.items():
            (args.output/name).write_bytes(raw)
            report["products"][name]={"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)}
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
        print(json.dumps({"status":report["status"],"profiles":{y:{
            "checks":v["checks"],"inter_prefixes":v["audit"]["inter_prefixes"],
            "priority_count":len(v["audit"]["prioritaires"])} for y,v in report["profiles"].items()},
            "regression_1957":report["regression_1957"],"products":report["products"]},ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (args.output/"rapport_CA03_1.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
