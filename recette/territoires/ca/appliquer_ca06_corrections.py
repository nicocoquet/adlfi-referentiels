#!/usr/bin/env python3
"""CA06.8C : application mutualisée de corrections candidates, quatre états.
Les anciens moteurs restent les références de non-régression.
Aucun contour historique certifié, aucune correction frontalière.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import itertools
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import shapely
from pyproj import Transformer
from shapely import union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, ARCHIVE_SHA, read_pinned, require, serial, check_partition,
)
from inventorier_ca02_f05b1 import MVT_SHA, REF, digest, norm
from moteur_ca03_partitions import PROFILES, build_partition, refinement, clean
from recette_ca04_fondations import PROFILE
import projeter_ca06_national1946 as national
import auditer_ca06_mutations as audit
import construire_ca06_registre_corrections as registre
import moteur_ca03_corrections as legacy_later
import corriger_ca04_s19 as legacy_early

PONT="MASK-PONT-FARCY-2018"
PONT_IGN_ID="COMM_A_D_FR0002200049572"
PONT_AREA=13595144.949961234
LIMITS=[
    "Réaffectations internes expérimentales sur contours IGN 2020 natifs.",
    "Dates d'effet historiques non déduites; compositions candidates, séries indépendantes en 1945 et 1946.",
    "Dommerville et Beauvoir-Rivière non résolus: aucun contour de substitution.",
    "Transferts parcellaires et frontière de 1947 non corrigés; emprise nationale contemporaine.",
    "CA-DIV-001/002/005 et réserves des matrices communales de 1946 maintenues.",
    "Pont-Farcy: deux lignes du COG pour un masque, stabilité parcellaire historique non démontrée.",
    "Aucune réparation, simplification ou accrochage implicite.",
]

def select_masks(reg,layers,ds,project):
    masks={}; details={}
    for mid,d in sorted(reg["dossiers"].items()):
        sel=d["selection_candidate"]
        if sel is None:continue
        code=sel["code"]; layer=sel["layer"]
        g,attrs=layers[layer][code]
        obs=[reg["observations"][i] for i in d["observation_ids"]]
        parent=sel.get("parent")
        if parent:
            pg,pa=layers["COMMUNE"][parent]
            require(attrs["TYPE"]==sel["type"] and attrs["INSEE_RATT"]==parent,"Statut/parent "+mid)
            require(pa["TYPE"]=="COM" and pg.covers(g),"Inclusion parent "+mid)
            dep=pa["INSEE_DEP"]
        else:
            require(attrs["TYPE"]=="COM","Statut communal "+mid)
            dep=attrs["INSEE_DEP"]
        require(ds[dep].covers(g),"Inclusion départementale "+mid)
        if mid==PONT:
            require(code=="50649" and parent=="50592" and dep=="50","Sélection Pont-Farcy")
            require(attrs["ID"]==PONT_IGN_ID and norm(attrs["NOM_COM"])==norm("Pont-Farcy"),"Identité Pont-Farcy")
            require(abs(transform(project,g).area-PONT_AREA)<0.001,"Surface Pont-Farcy CA06.8A")
            require({r["COM_AV"] for r in obs}=={"14507","14513"},"Deux observations Pont-Farcy")
        else:
            require(len(obs)==1,"Observation unique "+mid)
            r=obs[0]
            require(dep==r["COM_AP"][:2] and norm(attrs["NOM_COM"])==norm(r["LIBELLE_AV"]),
                    "Concordance COG/IGN "+mid)
        masks[mid]=g
        details[mid]={"id":mid,"layer":layer,"code":code,"parent":parent,"id_ign":attrs["ID"],
                      "departement_source":dep,"surface_reference_m2":transform(project,g).area,
                      "observation_ids":d["observation_ids"],"status":"MASQUE_CANDIDAT_NON_CERTIFIE"}
    require(len(masks)==33 and PONT in masks,"33 masques candidats")
    for (a,g),(b,h) in itertools.combinations(masks.items(),2):
        require(g.intersection(h).area==0,"Masques recouvrants "+a+"/"+b)
    return masks,details

def apply(base,rules,masks,ref):
    incoming=defaultdict(list); outgoing=defaultdict(list)
    applied=[]; pending=[]
    for r in sorted(rules,key=lambda x:x["id"]):
        mid=r["mask_id"]; target=r["target"]; donor=r["donor"]
        require(target!=donor and target in base and donor in base,"Règle invalide "+r["id"])
        if mid not in masks:
            pending.append(r["id"]);continue
        g=masks[mid]
        require(base[donor].covers(g),"Masque hors donneur "+r["id"])
        require(base[target].intersection(g).area==0,"Masque déjà chez bénéficiaire "+r["id"])
        incoming[target].append(g);outgoing[donor].append(g);applied.append(r["id"])
    after={}
    for k,g in base.items():
        remain=g.difference(union_all(outgoing[k])) if outgoing[k] else g
        after[k]=clean(union_all([remain,*incoming[k]])) if incoming[k] else clean(remain)
    _,checks=check_partition(after,ref)
    for r in rules:
        mid=r["mask_id"]
        if mid not in masks:continue
        require(after[r["target"]].covers(masks[mid]),"Masque absent du bénéficiaire "+r["id"])
        require(after[r["donor"]].intersection(masks[mid]).area==0,"Masque conservé chez donneur "+r["id"])
    expected={k for k,v in incoming.items() if v}|{k for k,v in outgoing.items() if v}
    observed={k for k,g in after.items() if not g.equals(base[k])}
    require(observed==expected,"Ressorts modifiés : inattendus="+str(sorted(observed-expected))+
            "; manquants="+str(sorted(expected-observed)))
    return after,applied,pending,checks

def compare_legacy(year,groups,cases,layers,ds,ref,project,before,after,root):
    mod=legacy_early if year=="1945" else legacy_later
    label="1945-1946" if year=="1945" else year
    masks={}; details={}
    for c in cases:
        if c["COM_AV"] in mod.UNRESOLVED:continue
        key=(c["DATE_EFF"],c["COM_AV"],c["COM_AP"],c["MOD"])
        masks[key],details[key]=mod.selection(c,layers,ds,project)
    root.mkdir()
    result=mod.run_profile(label,groups,cases,ds,ref,masks,details,project,{},root)
    count=0
    for s in ("P","H"):
        for stage,gs in (("avant",before[s]),("apres",after[s])):
            fs=json.loads((root/result["products"][s][stage]["file"]).read_bytes())["features"]
            old={f["id"]:shape(f["geometry"]) for f in fs}
            require(set(old)==set(gs),"Identifiants de référence "+year+"/"+s)
            require(all(old[k].equals(g) for k,g in gs.items()),"Non-régression topologique "+year+"/"+s+"/"+stage)
            count+=len(gs)
    return {"geometries_compared":count,"topological_equality":True,"legacy":mod.__name__}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("archive","historique","mouvements","output"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca06.corrections_mutualisees.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"profiles":{},"regression":{}}
    try:
        require(digest(a.archive)==ARCHIVE_SHA and digest(a.mouvements)==MVT_SHA
                and digest(a.historique)==national.correze.H_SHA,"Empreintes sources")
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        rows,rsha=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        names={f["properties"]["nom"]:f["properties"]["code"] for f in src["features"] if f["properties"]["code"] in METRO}
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:moves=list(csv.DictReader(f))
        require(len(moves)==13734,"Effectif COG")
        ar=audit.calculate(moves,rows,names)
        ar["sources"]={"corpus_commit":CORPUS_COMMIT,"corpus_blob":CORPUS_BLOB,"corpus_sha256":rsha,
                       "departements_sha256":ssha,"mouvements_sha256":MVT_SHA}
        reg=registre.build(ar)
        n={**names,"Seine-Inférieure":names["Seine-Maritime"]}
        groups={"1945":build_partition(rows,n,PROFILE),"1946":national.build(rows,names)[0],
                **{y:build_partition(rows,n,profile) for y,profile in PROFILES.items()}}
        states={dep:mod.propagate(a.historique,a.mouvements)[0] for dep,mod in national.MODULES.items()}
        require(sum(map(len,states.values()))==971,"Communes historiques")
        sels=[d["selection_candidate"] for d in reg["dossiers"].values() if d["selection_candidate"]]
        cc=set().union(*(set(s) for s in states.values()))
        cc.update(s["code"] for s in sels if s["layer"]=="COMMUNE")
        cc.update(s["parent"] for s in sels if "parent" in s)
        ec={s["code"] for s in sels if s["layer"]=="ENTITE_RATTACHEE"}
        with TemporaryDirectory() as t:
            layers,report["inventory"]=legacy_later.read_layers(a.archive,cc,ec,Path(t))
        ds={k:g for k,(g,_) in layers["DEPARTEMENT"].items()}
        ref,report["source_check"]=check_partition(ds)
        fragments={}
        for dep,state in states.items():
            cs={c:layers["COMMUNE"][c][0] for c in state}
            require(all(layers["COMMUNE"][c][1]["TYPE"]=="COM" and
                        layers["COMMUNE"][c][1]["INSEE_DEP"]==dep for c in cs),"Statuts communaux "+dep)
            check_partition(cs,ds[dep])
            expected={k for (k,_),d in national.PARTIAL.items() if d==dep}
            require(set(state.values())==expected,"Ressorts des fractions "+dep)
            mm={k:clean(union_all([cs[c] for c in sorted(state) if state[c]==k])) for k in sorted(expected)}
            check_partition(mm,ds[dep]);fragments.update({(dep,k):g for k,g in mm.items()})
        require(len(fragments)==6,"Six fractions")
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        masks,report["masks"]=select_masks(reg,layers,ds,project)
        reg["dossiers"][PONT]["status"]="SELECTION_CA06_8A_CANDIDATE"
        reg["dossiers"][PONT]["proof_run"]="47429867698"
        reg["counts"]["regles_par_statut_dossier"]=dict(Counter(reg["dossiers"][r["mask_id"]]["status"] for r in reg["regles"].values()))
        reg["limits"]=[x for x in reg["limits"] if "en attente de CA06.8A" not in x]
        reg["limits"].append("Pont-Farcy : sélection CA06.8A reproduite; limite historique non certifiée.")
        report["registry"]=reg["counts"]
        prov={"schema":report["schema"],"status":"NON_VALIDE_NON_PUBLIABLE",
              "historical_boundary_certified":False,"geometry_reference_date":REF,"geometry_edition":"2020-11-20",
              "archive_sha256":ARCHIVE_SHA,"historique_sha256":national.correze.H_SHA,
              "mouvements_sha256":MVT_SHA,"corpus_commit":CORPUS_COMMIT,"corpus_blob":CORPUS_BLOB,
              "corpus_sha256":rsha,"limits":LIMITS,"shapely":shapely.__version__,"geos":shapely.geos_version_string}
        all_applied=[];all_pending=[];total=0
        with TemporaryDirectory() as t:
            for year,group in groups.items():
                before={};after={};rp={"series":{}}
                for s,gg in group.items():
                    base={k:clean(union_all([ds[c] for c in v["codes"]]+
                          [fragments[c,k] for c in v.get("partial_departments",[])])) for k,v in gg.items()}
                    _,before_checks=check_partition(base,ref)
                    rules=[r for r in reg["regles"].values() if r["year"]==year and r["serie"]==s]
                    corrected,applied,pending,checks=apply(base,rules,masks,ref)
                    before[s]=base;after[s]=corrected
                    all_applied.extend(applied);all_pending.extend(pending)
                    for rid in applied:reg["regles"][rid]["status"]="APPLIQUEE_CANDIDATE"
                    for rid in pending:reg["regles"][rid]["status"]="NON_RESOLUE_NON_APPLIQUEE"
                    changes={k:{"gain_m2":transform(project,g.difference(base[k])).area,
                                "loss_m2":transform(project,base[k].difference(g)).area} for k,g in corrected.items()}
                    rps={"before":before_checks,"after":checks,"applied":applied,"pending":pending,
                         "changes":changes,"products":{}}
                    for stage,gs in (("avant",base),("apres",corrected)):
                        fs=[]
                        for k,g in sorted(gs.items()):
                            geom=mapping(g)
                            require(shape(json.loads(json.dumps(geom))).equals(g),"Sérialisation "+k)
                            fs.append({"type":"Feature","id":k,"geometry":geom,"properties":{
                                **gg[k],"observation_id":k,"serie":s,"observation_year":year,"stage":stage,
                                "historical_boundary_certified":False,"geometry_status":"EXPERIMENTAL_NON_PUBLIABLE"}})
                        name=f"CA06-8C-{year}-{s}-{stage}-CANDIDAT.geojson"
                        raw=serial({"type":"FeatureCollection","provenance":prov,"features":fs})
                        (a.output/name).write_bytes(raw)
                        rps["products"][stage]={"file":name,"features":len(fs),"sha256":hashlib.sha256(raw).hexdigest()}
                    rp["series"][s]=rps;total+=len(corrected)
                if year in PROFILES:
                    for gs in (before,after):
                        for k,hs in refinement(group).items():
                            require(gs["P"][k].equals(union_all([gs["H"][h] for h in hs])),"Raffinement "+year)
                if year!="1946":
                    report["regression"][year]=compare_legacy(year,group,ar["profiles"][year]["prioritaires"],layers,
                        ds,ref,project,before,after,Path(t)/year)
                report["profiles"][year]=rp
        require(total==134,"134 ressorts")
        require(Counter(all_applied+all_pending)==Counter(reg["regles"].keys()),"Parité des règles")
        require(sum(x["geometries_compared"] for x in report["regression"].values())==206,"206 géométries comparées")
        require(sum(reg["regles"][rid]["mask_id"]==PONT for rid in all_applied)==1,"Pont-Farcy appliqué une fois")
        report["counts"]={"masques":len(masks),"ressorts":total,"regles_appliquees":len(all_applied),
                          "regles_non_resolues":len(all_pending),"regles_total":141}
        report["pending_rules"]=all_pending
        (a.output/"registre_CA06_8C.json").write_bytes(serial(reg))
        report["status"]="EXPERIMENTATION_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport_CA06_8C.json").write_bytes(serial(report))
        print(json.dumps({"status":report["status"],"counts":report.get("counts"),"regression":report["regression"],
                          "error":report.get("error")},ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
