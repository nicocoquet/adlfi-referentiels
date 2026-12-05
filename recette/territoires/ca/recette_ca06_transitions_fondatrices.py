#!/usr/bin/env python3
"""CA06.6 : transitions documentaires 1945–1946–1957.

Les atomes sont des unités de comparaison, pas des surfaces de même poids.
Aucune continuité juridique, géométrie historique ou date d'effet déduite.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]
COMMIT = "9a5768a4e997ce3db495c4c23072a273c37d3945"
PATH = "recette/territoires/ca/corpus-v0.3/ressorts.json"
BLOB = "da15072a3e5d08f12c78d984d10ca5efae4b409d"
SOURCES = ("CA-S19", "CA-S22", "CA-S08")
ALIASES = {"Loire-Inférieure": "Loire-Atlantique", "Seine-Inférieure": "Seine-Maritime"}
FRAGMENTS = {
    ("CA-S22-P-06", "partie de la Corrèze"): "Corrèze:P06",
    ("CA-S22-P-07", "partie de la Corrèze"): "Corrèze:P07",
    ("CA-S22-P-07", "partie des Landes"): "Landes:P07",
    ("CA-S22-P-08", "partie de la Drôme, formant l'arrondissement de Valence"): "Drôme:P08",
    ("CA-S22-P-10", "partie des Landes"): "Landes:P10",
    ("CA-S22-P-12", "partie de la Drôme"): "Drôme:P12",
}
CORRECTIONS = [
    {"divergence":"CA-DIV-001","source":"CA-S24a","operation":"ajout","observation":"CA-S22-P-12","departement":"Hautes-Alpes"},
    {"divergence":"CA-DIV-002","source":"CA-S24a","operation":"retrait","observation":"CA-S22-H-16","departement":"Nièvre"},
]
EXPECTED = {
    ("P","CA-S19","CA-S22"): (21,0,6,7),
    ("P","CA-S22","CA-S08"): (35,0,11,13),
    ("H","CA-S19","CA-S22"): (25,10,6,4),
    ("H","CA-S22","CA-S08"): (31,3,8,11),
}
COUNTS = {"P": (7,12,17), "H": (18,19,18)}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def tokens(row):
    sep = " ; " if row["source_id"] == "CA-S22" else ", "
    return [ALIASES.get(t,t) for t in row["composition_source"].split(sep)]

def calculate(raw):
    rows = json.loads(raw)
    require(len(rows)==197 and len({r["id"] for r in rows})==197,"Corpus")
    universe = {t for r in rows if r["source_id"]=="CA-S08" and r["serie"]=="P" for t in tokens(r)}
    require(len(universe)==90,"Univers départemental")
    by_department = defaultdict(set)
    for atom in FRAGMENTS.values():
        by_department[atom.split(":")[0]].add(atom)
    require(set(by_department)=={"Corrèze","Drôme","Landes"} and
            all(len(x)==2 for x in by_department.values()),"Six fractions")
    out = {"schema":"adlfi.recette.ca06.transitions_fondatrices.v1",
           "status":"CANDIDAT_NON_PUBLIABLE","corpus_git_blob":BLOB,
           "corpus_sha256":hashlib.sha256(raw).hexdigest(),
           "aliases":ALIASES,"corrections_documentaires":CORRECTIONS,
           "limites":[
               "Les fractions de 1946 sont des unités communes de comparaison; aucune subdivision administrative antérieure n'est affirmée.",
               "CA-DIV-005: interprétation de Saint-Sever à confirmer; fractions landaises candidates.",
               "Les corrections CA-DIV-001 et CA-DIV-002 suivent CA-S24a; rectificatifs réglementaires non acquis.",
               "Les nombres de liens et d'atomes ne mesurent ni surfaces ni population.",
               "Aucune mutation parcellaire, frontière historique ou continuité institutionnelle déduite.",
               "Comparaison par état documentaire, et non par date d'effet.",
           ],"series":{}}
    for serie in ("P","H"):
        atoms = (universe-set(by_department))|set(FRAGMENTS.values()) if serie=="P" else universe
        require(len(atoms)==(93 if serie=="P" else 90),"Cardinalité atomes")
        states = {}; labels = {}; literal = {}; seen = set()
        for source,n in zip(SOURCES,COUNTS[serie]):
            selected = sorted((r for r in rows if r["source_id"]==source and r["serie"]==serie),key=lambda r:r["id"])
            require(len(selected)==n,"Nombre de ressorts "+source+"/"+serie)
            owners = {}; original = Counter()
            for row in selected:
                key = row["id"]; labels[key] = row["label"]
                ts = tokens(row)
                for t in ts:
                    if t in universe:
                        original[t]+=1
                if key=="CA-S22-P-12":
                    require("Hautes-Alpes" not in ts,"Correction devenue obsolète")
                    ts.append("Hautes-Alpes")
                if key=="CA-S22-H-16":
                    require(ts.count("Nièvre")==1,"Correction devenue obsolète")
                    ts.remove("Nièvre")
                for t in ts:
                    if (key,t) in FRAGMENTS:
                        aa={FRAGMENTS[key,t]}; seen.add((key,t))
                    else:
                        require(t in universe,"Clause non résolue "+key+"/"+t)
                        aa=by_department[t] if serie=="P" and t in by_department else {t}
                    for atom in aa:
                        require(atom not in owners,"Double affectation "+source+"/"+atom)
                        owners[atom]=key
            require(set(owners)==atoms and len(set(owners.values()))==n,"Partition "+source+"/"+serie)
            literal[source]={"missing":sorted(universe-set(original)),
                             "duplicates":{k:v for k,v in original.items() if v>1}}
            states[source]=owners
        require(seen==(set(FRAGMENTS) if serie=="P" else set()),"Clauses partielles")
        require(literal["CA-S22"]==({"missing":["Corrèze","Drôme","Hautes-Alpes","Landes"],"duplicates":{}}
                if serie=="P" else {"missing":[],"duplicates":{"Nièvre":2}}),"État littéral 1946")
        transitions=[]
        for a,b in zip(SOURCES,SOURCES[1:]):
            x,y=states[a],states[b]
            sizes_x,sizes_y=Counter(x.values()),Counter(y.values())
            links=defaultdict(list)
            for atom in sorted(atoms):
                links[x[atom],y[atom]].append(atom)
            edges=[]; froms=Counter(); tos=Counter()
            for (i,j),aa in sorted(links.items()):
                nx,ny=sizes_x[i],sizes_y[j]
                rel=("identique" if len(aa)==nx==ny else "inclusion_origine" if len(aa)==nx
                     else "inclusion_destination" if len(aa)==ny else "recouvrement_partiel")
                edges.append({"from":i,"to":j,"from_label":labels[i],"to_label":labels[j],
                              "atomes":aa,"relation":rel})
                froms[i]+=1; tos[j]+=1
            require(Counter(t for e in edges for t in e["atomes"])==Counter(atoms),"Conservation des atomes")
            exact=sum(e["relation"]=="identique" for e in edges)
            splits=sorted(k for k,v in froms.items() if v>1)
            merges=sorted(k for k,v in tos.items() if v>1)
            stats=(len(edges),exact,len(splits),len(merges))
            require(stats==EXPECTED[serie,a,b],"Non-régression "+str((serie,a,b,stats)))
            transitions.append({"from_source":a,"to_source":b,"edges":edges,"divisions":splits,
                                "recompositions":merges,"counts":dict(zip(("edges","identiques","divisions","recompositions"),stats))})
        out["series"][serie]={"atomes":sorted(atoms),"etats":states,"literal":literal,"transitions":transitions}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    require(not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie publique interdite")
    raw=subprocess.check_output(["git","show",f"{COMMIT}:{PATH}"],cwd=ROOT)
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==BLOB,"Blob corpus")
    report=calculate(raw)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("CA06.6 OK: 112 correspondances, 13 compositions identiques; 93/90 unités de comparaison.")

if __name__=="__main__":
    main()
