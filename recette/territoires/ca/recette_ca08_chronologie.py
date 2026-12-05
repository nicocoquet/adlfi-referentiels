#!/usr/bin/env python3
"""CA08.1 : contrôler le registre chronologique, sans inférer de succession.
Le contrôle reconstruit les relations à partir des affectations atomiques.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
REG=ROOT/"recette/territoires/ca/ca08-chronologie-fondatrice-CANDIDAT.json"
DATES=["1942-02-12","1942-03-27","1945-12-14","1946-11-19","1957-02-08","1965-01-11"]
COUNTS=[(6,15),(6,15),(7,18),(12,19),(17,18),(21,22)]
EXPECTED=[(6,6,0,0,6),(17,12,1,2,13),(8,4,2,1,0),(25,4,8,7,0),
          (21,0,6,7,0),(25,10,6,4,0),(35,0,11,13,0),(31,3,8,11,0),
          (32,4,10,9,0),(33,5,10,9,0)]
UNKNOWN={"HYPOTHESE_DIRECTIONNELLE","COMPLEMENT_CONDITIONNEL"}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def blob(raw):return hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()

def validate(d):
    require(d["status"]=="CANDIDAT_NON_PUBLIABLE" and not d["historical_boundary_certified"],"Statut")
    sources={}
    for s in d["sources"]:
        path=s["path"]
        raw=(ROOT/path).read_bytes()
        require(blob(raw)==s["git_blob"],"Source modifiée "+path)
        sources[Path(path).name]=json.loads(raw)
    require(len(sources)==4,"Sources")
    corpus={x["id"]:x for x in sources["ressorts.json"]}
    acts={x["id"]:x for x in sources["actes.json"]}
    obs={x["id"]:x for x in d["observations"]}
    require(len(obs)==len(d["observations"])==157,"Observations")
    for k,r in obs.items():
        require(r["institutional_authority_id"] is None,"Autorité non établie "+k)
        require({a:b for a,b in r.items() if a!="institutional_authority_id"}==corpus[k],"Transcription altérée "+k)
    states=d["states"]
    require([s["date_acte"] for s in states]==DATES,"Dates")
    universe={s:set(v) for s,v in d["atom_universe"].items()}
    require({s:len(v) for s,v in universe.items()}=={"P":94,"H":91},"Univers")
    maps=[];seen=set();memberships=0
    for st,counts in zip(states,COUNTS):
        act=acts[st["act_id"]]
        require(st["id"]=="CA-ETAT-"+st["date_acte"] and st["source_id"]==act["source_id"] and
                st["date_acte"]==act["date_acte"] and st["date_publication"]==act["date_publication"] and
                st["date_effet"]==act["date_effet_explicite"] is None,"Datation")
        mm={}
        for s,n in zip(("P","H"),counts):
            items=st["series"][s]["members"]
            require(len(items)==st["series"][s]["count"]==n,"Effectif")
            require(len({x["observation_id"] for x in items})==n,"Appartenance dupliquée")
            m={}
            for item in items:
                k=item["observation_id"];seen.add(k);memberships+=1
                require(obs[k]["serie"]==s,"Série")
                require(item["mode"]==("OBSERVATION_DE_CET_ACTE" if obs[k]["source_id"]==st["source_id"]
                    else "REEMPLOI_DOCUMENTAIRE"),"Mode")
                require(obs[k]["source_id"]==st["source_id"] or
                    st["source_id"]=="CA-S34" and obs[k]["source_id"]=="CA-S33","Réemploi hors mars 1942")
                require(bool(item["atomes"]),"Composition vide")
                for t,q in item["atomes"].items():
                    require(t not in m,"Double affectation "+t);m[t]=(k,q)
            require(set(m)==universe[s],"Couverture")
            mm[s]=m
        maps.append(mm)
    require(seen==set(obs) and memberships==176,"Couverture observations")
    require(len(d["transitions"])==10,"Transitions")
    total=Counter()
    for z,tr in enumerate(d["transitions"]):
        i=z//2;s=("P","H")[z%2]
        require((tr["from_state"],tr["to_state"],tr["serie"])==(states[i]["id"],states[i+1]["id"],s),"Chronologie")
        a,b=maps[i][s],maps[i+1][s]
        na=Counter(x[0] for x in a.values());nb=Counter(x[0] for x in b.values())
        pairs=defaultdict(list)
        for t in sorted(universe[s]):pairs[a[t][0],b[t][0]].append(t)
        got={(e["from"],e["to"]):e for e in tr["edges"]}
        require(set(got)==set(pairs) and len(got)==len(tr["edges"]),"Relations")
        out=Counter();inc=Counter();exact=0;reuse=0
        for (x,y),tt in pairs.items():
            e=got[x,y];n=len(tt)
            r="identique" if n==na[x]==nb[y] else "inclusion_origine" if n==na[x] else "inclusion_destination" if n==nb[y] else "recouvrement_partiel"
            require(e["atomes"]==tt and e["relation"]==r and e["same_observation"]==(x==y)
                and e["dependance_hypotheses"]==any(a[t][1] in UNKNOWN or b[t][1] in UNKNOWN for t in tt)
                and e["institutional_successor"] is None,"Qualification "+x+"/"+y)
            exact+=r=="identique";reuse+=x==y;out[x]+=1;inc[y]+=1
        counts=(len(pairs),exact,sum(v>1 for v in out.values()),sum(v>1 for v in inc.values()),reuse)
        require(counts==EXPECTED[z] and tr["counts"]==dict(zip(("edges","identiques","divisions","recompositions","reemploi"),counts)),"Effectifs transitions")
        total.update(edges=counts[0],identical_compositions=exact,reused_observations=reuse)
    expected={"states":6,"observations":157,"memberships":176,"transitions":10,**total}
    require(d["counts"]==expected=={"states":6,"observations":157,"memberships":176,"transitions":10,"edges":233,"identical_compositions":48,"reused_observations":19},"Bilan")
    return expected

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    require(not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie publique interdite")
    raw=REG.read_bytes()
    counts=validate(json.loads(raw))
    result={"status":"RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE","registry_sha256":hashlib.sha256(raw).hexdigest(),"counts":counts,
            "institutional_successions_asserted":0,"checks":["source_blob","literal_observations","state_memberships","dates","coverage","transition_recomputation","qualification","counts"]}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False))

if __name__=="__main__":main()
