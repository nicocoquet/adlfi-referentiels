#!/usr/bin/env python3
"""CA07.7 : comparer les états documentaires 1942/1945 et leurs projections.
Aucune relation de succession juridique ni date d'effet déduite.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import shapely
from shapely import union_all
from shapely.geometry import shape
from shapely.ops import transform
from pyproj import Transformer
from projeter_ca02_f05a import ROOT, require, serial, read_pinned, check_partition, CORPUS_COMMIT, CORPUS_PATH, CORPUS_BLOB
from projeter_ca07_national1942h import REG_COMMIT, REG_PATH, REG_BLOB
import projeter_ca07_national1942p as preh
from moteur_ca03_partitions import clean

ALIASES={"Loire-Inférieure":"Loire-Atlantique","Seine-Inférieure":"Seine-Maritime"}
STATES=("1942-02-12/P","1942-02-12/H","1942-03-27/H")
EXPECTED={STATES[0]:(8,4,2,1),STATES[1]:(27,3,8,8),STATES[2]:(25,4,8,7)}
UNKNOWN={preh.HYP,preh.COND,preh.RESERVE}
FRACTION=preh.FRACTION
LIMITS=[
 "Comparaison des états documentaires, sans date d'effet ni continuité juridique déduite.",
 "Les unités de comparaison ne sont pas de poids surfacique égal.",
 "Les hypothèses P 1942 dérivent partiellement des compositions de 1945 : une identité ne constitue pas une confirmation indépendante.",
 "Les clauses de complément H 1942 sont distinguées des listes explicites.",
 "Les projections utilisent le fond IGN 2020 et des corrections communales candidates différentes selon les états.",
 "Les surfaces de recouvrement ne sont pas des transferts historiques certifiés. Les recouvrements sans correspondance documentaire sont conservés sans seuil de suppression.",
 "Les fractions du Gier et de la Loire, les corrections parcellaires, les frontières de 1947 et Dommerville conservent leurs réserves.",
 "Le contrôle surfacique des intersections est numérique; aucune réparation, grille ou simplification.",
]
PROJECT=Transformer.from_crs(4326,2154,always_xy=True).transform
def norm(n):return ALIASES.get(n,n)
def area(g):return transform(PROJECT,g).area

def documentary(corpus,reg,qual,state):
    s=state[-1];groups=reg["states"][state]["groups"]
    a={};status={};labels={}
    qualified={x["departement"]:x["status"] for x in qual["affectations"]}
    def add(atom,owner,level):
        require(atom not in a,"Atome dupliqué "+atom)
        a[atom]=owner;status[atom]=level
    for k,g in groups.items():
        labels[k]=g["label"]
        for x in g["affectations"]:
            add(norm(x["departement"]),k,qualified[x["departement"]] if s=="P" else x["status"])
        for x in g["fractions"]:
            add(norm(x["departement"])+":"+x["clause"],k,FRACTION)
    b={}
    for r in corpus:
        if r["source_id"]!="CA-S19" or r["serie"]!=s:continue
        k=r["id"];labels[k]=r["label"]
        for n in map(norm,r["composition_source"].split(", ")):
            atoms=[t for t in a if t==n or t.startswith(n+":")]
            require(bool(atoms),"Département absent "+n)
            for t in atoms:
                require(t not in b,"Atome 1945 dupliqué "+t);b[t]=k
    require(set(a)==set(b) and len(a)==91,"Univers commun")
    require(len(set(a.values()))==(6 if s=="P" else 15) and len(set(b.values()))==(7 if s=="P" else 18),"Effectifs")
    links=defaultdict(list)
    for t in sorted(a):links[a[t],b[t]].append(t)
    na,nb=Counter(a.values()),Counter(b.values())
    edges=[];out=Counter();inc=Counter()
    for (i,j),tt in sorted(links.items()):
        n=len(tt);out[i]+=1;inc[j]+=1
        relation=("identique" if n==na[i]==nb[j] else "inclusion_origine" if n==na[i] else
                  "inclusion_destination" if n==nb[j] else "recouvrement_partiel")
        edges.append({"from":i,"to":j,"from_label":labels[i],"to_label":labels[j],"relation":relation,
                      "atoms":tt,"qualification_counts":dict(Counter(status[t] for t in tt)),
                      "independent_of_directional_hypotheses":all(status[t] not in UNKNOWN for t in tt)})
    require(Counter(t for e in edges for t in e["atoms"])==Counter(a.keys()),"Conservation des atomes")
    splits=sorted(k for k,v in out.items() if v>1);merges=sorted(k for k,v in inc.items() if v>1)
    counts=(len(edges),sum(e["relation"]=="identique" for e in edges),len(splits),len(merges))
    require(counts==EXPECTED[state],"Non-régression "+state+str(counts))
    return {"counts":dict(zip(("edges","identiques","divisions","recompositions"),counts)),
            "edges":edges,"divisions":splits,"recompositions":merges,"atoms":91}

def load(root,name,sha):
    path=root/name;raw=path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==sha,"Empreinte "+name)
    obj=json.loads(raw);fs=obj["features"]
    gs={f["id"]:shape(f["geometry"]) for f in fs}
    require(len(gs)==len(fs),"Identifiants "+name)
    check_partition(gs)
    return gs,{f["id"]:f["properties"] for f in fs}

def spatial(a,b,doc,qualified=None):
    ref,_=check_partition(a)
    check_partition(b,ref)
    if qualified is not None:
        q,_=qualified
        check_partition(q,ref)
        for k,g in a.items():
            selected=[h for fid,h in q.items() if fid.startswith(k+"-")]
            require(bool(selected) and union_all(selected).equals(g),"Parité qualification "+k)
    doc_pairs={(e["from"],e["to"]):e for e in doc["edges"]}
    edges=[];row=defaultdict(float);col=defaultdict(float)
    native_row=defaultdict(float);native_col=defaultdict(float)
    for i,g in sorted(a.items()):
        for j,h in sorted(b.items()):
            x=g.intersection(h)
            if x.area<=0:continue
            val=area(x)
            require(val>0,"Surface projetée nulle")
            e={"from":i,"to":j,"surface_reference_m2":val,"native_area_deg2":x.area,
               "fraction_origine":val/area(g),"fraction_destination":val/area(h),
               "documentary_relation":doc_pairs[(i,j)]["relation"] if (i,j) in doc_pairs else None,
               "exact_geometry":g.equals(h)}
            if qualified is not None:
                q,props=qualified
                values=defaultdict(float);native=0.0
                for fid,z in q.items():
                    if not fid.startswith(i+"-"):continue
                    part=z.intersection(h)
                    if part.area<=0:continue
                    values[props[fid]["documentary_status"]]+=area(part)
                    native+=part.area
                require(abs(native-x.area)<=max(1e-10,x.area*1e-10),"Conservation qualification")
                e["qualification_surfaces_m2"]=dict(sorted(values.items()))
                e["documented_reference_m2"]=sum(v for k,v in values.items() if k in preh.DOCUMENTED)
                e["unresolved_reference_m2"]=sum(v for k,v in values.items() if k not in preh.DOCUMENTED)
            edges.append(e);row[i]+=val;col[j]+=val;native_row[i]+=x.area;native_col[j]+=x.area
    # Conservation dans le CRS natif; la projection de contours subdivisés
    # peut introduire de petites différences numériques de superficie.
    require(all(abs(native_row[k]-g.area)<=max(1e-10,g.area*1e-10) for k,g in a.items()),"Conservation lignes native")
    require(all(abs(native_col[k]-g.area)<=max(1e-10,g.area*1e-10) for k,g in b.items()),"Conservation colonnes native")
    extra=[e for e in edges if e["documentary_relation"] is None]
    absent=sorted(set(doc_pairs)-{(e["from"],e["to"]) for e in edges})
    return {"edges":edges,"counts":{"spatial_edges":len(edges),"exact_geometry":sum(e["exact_geometry"] for e in edges),
                    "without_documentary_link":len(extra),"documentary_links_without_area":len(absent)},
            "extra_edges":extra,"absent_documentary_pairs":absent,
            "surface_reference_m2":area(ref),
            "projected_residuals_m2":{"rows":{k:row[k]-area(g) for k,g in a.items()},
                                      "columns":{k:col[k]-area(g) for k,g in b.items()}}}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("p1942","h1942","states1945","output"):p.add_argument("--"+k,type=Path,required=True)
    arg=p.parse_args()
    require(not arg.output.exists() and not arg.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    arg.output.mkdir(parents=True)
    corpus,csha=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
    reg,rsha=read_pinned(REG_COMMIT,REG_PATH,REG_BLOB)
    qual,qsha=read_pinned(preh.REG_COMMIT,preh.REG_PATH,preh.REG_BLOB)
    hrep=json.loads((arg.h1942/"rapport_CA07_3.json").read_bytes())
    prep=json.loads((arg.p1942/"rapport_CA07_6.json").read_bytes())
    oldrep=json.loads((arg.states1945/"rapport_CA06_8C.json").read_bytes())
    require(hrep["status"]==prep["status"]=="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE","Recettes 1942")
    require(oldrep["status"]=="EXPERIMENTATION_ACHEVEE_NON_VALIDE_NON_PUBLIABLE","Recette 1945")
    report={"schema":"adlfi.recette.ca07.transitions.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"sources":{"corpus_sha256":csha,
            "reg_sha256":rsha,"qual_sha256":qsha,"runs":[47482585224,47486001898,47431580226]},"states":{}}
    def read_p(name,expected):
        require(prep["products"][name]["sha256"]==expected,"Manifeste P")
        return load(arg.p1942,name,expected)
    scenario,_=read_p("CA07-6-P1942-scenario-HYPOTHETIQUE.geojson","a287d26dedc836fa6af614da0fa602b068546f719a5b62b9dd556e9af3d1cbc2")
    documented,dprops=read_p("CA07-6-P1942-documentaire-PARTIEL.geojson","5305da5a5a0ab059cea59a2562ac150f56d454fe30e143c9be217890eb1ce55f")
    unknown,uprops=read_p("CA07-6-P1942-lacunes-DIAGNOSTIC.geojson","ee717e8157362e2fcfca84cb89e3a5da5bbd0e8170a7c548b6386726bba33266")
    qualified=({**documented,**unknown},{**dprops,**uprops})
    for state in STATES:
        s=state[-1]
        d=documentary(corpus,reg,qual,state)
        if s=="P":a=scenario
        else:
            name=f"CA07-3-{state.split('/')[0]}-H-apres-CANDIDAT.geojson"
            expected={"1942-02-12/H":"16570c3ced117d2e1cc557e288a586b0acff0f4e4019b73ade51a23892839852",
                      "1942-03-27/H":"7e87d98b4358047c21a616a4228a68a0e825f746c28eab4d05ca3133f2d63993"}[state]
            require(hrep["states"][state]["products"]["apres"]["sha256"]==expected,"Manifeste H")
            a,_=load(arg.h1942,name,expected)
        dest=oldrep["profiles"]["1945"]["series"][s]["products"]["apres"]
        b,_=load(arg.states1945,f"CA06-8C-1945-{s}-apres-CANDIDAT.geojson",dest["sha256"])
        require(set(a)=={e["from"] for e in d["edges"]} and set(b)=={e["to"] for e in d["edges"]},"Identifiants")
        sp=spatial(a,b,d,qualified if s=="P" else None)
        report["states"][state]={"documentary":d,"spatial":sp}
    with (arg.output/"matrice_CA07_7.csv").open("w",encoding="utf-8",newline="") as f:
        fields=["state","from","to","documentary_relation","surface_reference_m2","fraction_origine","fraction_destination","exact_geometry","documented_reference_m2","unresolved_reference_m2"]
        wr=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");wr.writeheader()
        for state,r in report["states"].items():
            for e in r["spatial"]["edges"]:wr.writerow({"state":state,**e})
    report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
    (arg.output/"rapport_CA07_7.json").write_bytes(serial(report))
    print(json.dumps({state:{"documentary":r["documentary"]["counts"],"spatial":r["spatial"]["counts"],
                      "extra":r["spatial"]["extra_edges"]} for state,r in report["states"].items()},ensure_ascii=False),flush=True)

if __name__=="__main__":main()
