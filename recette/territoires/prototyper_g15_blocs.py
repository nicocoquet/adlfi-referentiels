#!/usr/bin/env python3
"""G15.2 : prototype de magasin JSON exact par blocs adressés par contenu.
Les index restituent les FeatureCollections complètes, sans modification de coordonnées.
Mesure de transfert théorique (cache parfait), distincte d'un benchmark navigateur.
"""
import argparse
import collections
import gzip
import hashlib
import json
import statistics
import subprocess
from pathlib import Path

BASE="f5f1ed8be1642e3ccae2cb99a09a681509e2b0a4"
YEARS=[2013,*range(2015,2027)]
BUDGET=512*1024
def require(ok,msg):
    if not ok:raise ValueError(msg)
def serial(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def size(b):return {"bytes":len(b),"gzip_bytes":len(gzip.compress(b,compresslevel=9,mtime=0))}
def read(p):return json.loads(p.read_bytes())
def put(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    require(not path.exists(),"Fichier déjà présent "+str(path));path.write_bytes(raw)

def corpus(root):
    registry=read(root/"territoires/registre.json")
    paths=[f"lieux-historique/{level}-{y}.geojson" for y in YEARS for level in ("regions","departements")]
    paths+=["territoires/"+p["file"] for p in registry["products"]]
    require(len(paths)==len(set(paths))==40,"40 collections")
    originals={};pool={};uses=collections.defaultdict(set);indexes={};first={}
    for i,rel in enumerate(paths):
        raw=(root/rel).read_bytes();fc=json.loads(raw)
        originals[rel]=raw
        ix={k:v for k,v in fc.items() if k!="features"};ix["features"]=[]
        for f in fc["features"]:
            g=f["geometry"];h=sha(serial(g))
            if h in pool:require(pool[h]==g,"Collision")
            else:pool[h]=g;first[h]=i
            uses[h].add(i)
            ix["features"].append({**{k:v for k,v in f.items() if k!="geometry"},"geometry_ref":h})
        indexes[rel]=ix
    require(len(pool)==1224 and sum(len(ix["features"]) for ix in indexes.values())==1607,"Effectifs G15.1")
    return registry,paths,originals,pool,uses,indexes,first

def pack(pool,uses,first,variant):
    groups=collections.defaultdict(list)
    for h in pool:
        # Stratégie A : apparition initiale ; stratégie B : mêmes collections consommatrices.
        group=(first[h],) if variant=="first_use" else tuple(sorted(uses[h]))
        groups[group].append(h)
    result={};assignment={}
    def flush(hs):
        if not hs:return
        raw=serial({h:pool[h] for h in hs});key=sha(raw)
        require(key not in result,"Bloc dupliqué")
        require(len(raw)<=BUDGET or len(hs)==1,"Budget de bloc")
        result[key]=raw
        for h in hs:
            require(h not in assignment,"Double affectation");assignment[h]=key
    for group in sorted(groups):
        batch=[];n=2
        for h in sorted(groups[group]):
            addition=len(h)+3+len(serial(pool[h]))+(1 if batch else 0)
            if batch and n+addition>BUDGET:flush(batch);batch=[];n=2;addition-=1
            batch.append(h);n+=addition
        flush(batch)
    require(set(assignment)==set(pool),"Magasin complet")
    return result,assignment

def build(dest,paths,originals,pool,uses,indexes,first,variant):
    blocks,assignment=pack(pool,uses,first,variant)
    # Déterminisme indépendant d'un ordre d'insertion différent.
    reversed_pool=dict(reversed(list(pool.items())))
    require(pack(reversed_pool,uses,first,variant)==(blocks,assignment),"Reproductibilité du partitionnement")
    resources={};dependencies={}
    for h,raw in blocks.items():
        name="blocks/"+h+".json";put(dest/name,raw);resources[name]=size(raw)
    for rel in paths:
        ix=indexes[rel];needed=sorted({assignment[f["geometry_ref"]] for f in ix["features"]})
        name="indexes/"+rel.removesuffix(".geojson")+".json"
        put(dest/name,serial({"schema":"adlfi.recette.geometry_store.v1","blocks":needed,"collection":ix}))
        resources[name]=size((dest/name).read_bytes());dependencies[rel]=[name,*["blocks/"+h+".json" for h in needed]]
        # Lecteur indépendant : chargement par index puis uniquement des blocs déclarés.
        loaded=read(dest/name);gs={}
        for h in loaded["blocks"]:
            raw=(dest/"blocks"/(h+".json")).read_bytes();require(sha(raw)==h,"Empreinte bloc")
            for key,g in json.loads(raw).items():
                require(key not in gs and sha(serial(g))==key,"Empreinte géométrie");gs[key]=g
        fc=loaded["collection"]
        restored={**fc,"features":[{**{k:v for k,v in f.items() if k!="geometry_ref"},"geometry":gs[f["geometry_ref"]]} for f in fc["features"]]}
        require(serial(restored)==serial(json.loads(originals[rel])),"Parité JSON "+rel)
    return resources,dependencies,{"blocks":len(blocks),"oversize_singletons":sum(len(b)>BUDGET for b in blocks.values()),"largest_block_bytes":max(map(len,blocks.values())),"max_blocks_per_collection":max(len(d)-1 for d in dependencies.values())}

def annual(registry):
    products={p["key"]:"territoires/"+p["file"] for p in registry["products"]}
    bindings={(b["version_key"],b["reference_date"]):b for b in registry["bindings"]}
    require(len(bindings)==72,"Associations uniques")
    result={}
    for y in YEARS:
        date=f"{y}-01-01"
        active=[v for v in registry["versions"] if v["interval"]["from"]<=date and (not v["interval"]["to_exclusive"] or date<v["interval"]["to_exclusive"])]
        commission=sorted({products[bindings.get((v["key"],date),v["geometry"])["product_key"]] for v in active})
        result[y]={"region":[f"lieux-historique/regions-{y}.geojson"],
                   "full":[f"lieux-historique/regions-{y}.geojson",f"lieux-historique/departements-{y}.geojson",*commission]}
    return result

def simulate(resources,deps,annual,order,mode):
    cache=set();rows=[]
    for y in order:
        needed={name for rel in annual[y][mode] for name in deps[rel]}
        new=needed-cache;cache.update(needed)
        rows.append({"year":y,"requests":len(new),**{k:sum(resources[name][k] for name in new) for k in ("bytes","gzip_bytes")}})
    return {"steps":rows,**{k:sum(r[k] for r in rows) for k in ("requests","bytes","gzip_bytes")}}
def metrics(resources,deps,years):
    cold={mode:[simulate(resources,deps,years,[y],mode)["steps"][0] for y in YEARS] for mode in ("region","full")}
    return {"storage":{"files":len(resources),**{k:sum(v[k] for v in resources.values()) for k in ("bytes","gzip_bytes")}},
            "cold":cold,
            "cold_medians":{mode:{k:statistics.median(r[k] for r in rows) for k in ("requests","bytes","gzip_bytes")} for mode,rows in cold.items()},
            "cold_maxima":{mode:{k:max(r[k] for r in rows) for k in ("requests","bytes","gzip_bytes")} for mode,rows in cold.items()},
            "journeys":{f"{mode}_{label}":simulate(resources,deps,years,order,mode) for mode in ("region","full") for label,order in (("forward",YEARS),("reverse",list(reversed(YEARS))),("2026_2021_2022",[2026,2021,2022]),("2013_2015_2013",[2013,2015,2013]))}}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(a.source.resolve()),"Sortie interdite")
    require(subprocess.check_output(["git","rev-parse","HEAD"],cwd=a.source,text=True).strip()==BASE,"Commit source")
    require(not subprocess.check_output(["git","status","--porcelain"],cwd=a.source,text=True).strip(),"Corpus non propre")
    registry,paths,originals,pool,uses,indexes,first=corpus(a.source/"docs/data")
    years=annual(registry);a.output.mkdir(parents=True)
    variants={"geojson":metrics({p:size(b) for p,b in originals.items()},{p:[p] for p in paths},years)}
    for variant in ("first_use","same_usage"):
        resources,deps,stats=build(a.output/variant,paths,originals,pool,uses,indexes,first,variant)
        variants[variant]={**metrics(resources,deps,years),"partition":stats}
    report={"status":"PROTOTYPE_NON_PUBLIABLE","source_commit":BASE,"block_budget_bytes":BUDGET,"variants":variants,"limits":["JSON canonique exact, restitution sémantique complète ; pas d'approximation ni d'équivalence topologique substituée.","Deux stratégies déterministes de partition, cible 512 Kio non compressés, géométrie indivisible hors plafond tolérée et comptée.","Calcul des transferts par fichier gzip simulé et cache parfait sur la session ; aucun temps réseau ni rendu mesuré.","Scénario full : région, département, produits de commissions actifs avec repère de référence initial si nécessaire ; registre et autres ressources communs exclus.","Aucun fichier public ni navigateur modifié."]}
    put(a.output/"rapport-g15-blocs.json",serial(report)+b"\n")
    print("G15 blocs",json.dumps({k:{"storage":v["storage"],"cold_medians":v["cold_medians"],"cold_maxima":v["cold_maxima"],"partition":v.get("partition"),"journeys":{n:{k:x[k] for k in ("requests","bytes","gzip_bytes")} for n,x in v["journeys"].items()}} for k,v in variants.items()},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
