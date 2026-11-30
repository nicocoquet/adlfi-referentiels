#!/usr/bin/env python3
"""G16.1 : générateur indépendant, déterministe, en lecture seule du corpus."""
import argparse
import collections
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from shapely import normalize, to_wkb
from shapely.geometry import shape

HERE=Path(__file__).resolve().parent
SCHEMA="adlfi.territoires.diffusion.v1"
def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_bytes())
def serial(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def without(obj,*keys):return {k:v for k,v in obj.items() if k not in keys}
def wkb(g):return to_wkb(normalize(g),byte_order=1,output_dimension=2)
def git(source,*args):return subprocess.check_output(["git","-C",str(source),*args],text=True).strip()
def source_inventory(source,config):
    require(config["schema"]=="adlfi.territoires.diffusion.corpus.v1","Schéma corpus")
    require(git(source,"rev-parse","HEAD")==config["source_commit"],"Commit corpus")
    require(not git(source,"status","--porcelain","--untracked-files=all"),"Corpus non propre")
    root=source/"docs/data";reg_rel=config["registry"]
    require(reg_rel=="territoires/registre.json","Chemin registre")
    require(git(source,"rev-parse","HEAD:docs/data/"+reg_rel)==config["registry_git_blob"],"Empreinte Git registre")
    reg=read(root/reg_rel);years=config["years"]
    require(years==sorted(set(years)) and all(type(y) is int and 1900<=y<=2100 for y in years),"Millésimes")
    groups={str(y):{l:f"lieux-historique/{l}-{y}.geojson" for l in ("regions","departements")} for y in years}
    product_keys=set()
    for p in reg["products"]:
        k=p["key"];require(k not in product_keys,"Produit dupliqué");product_keys.add(k)
        require(re.fullmatch(r"[a-z0-9-]+\.geojson",p["file"]),"Chemin produit")
        y=p["reference_date"][:4];group="separe-"+k if k in config["separate_products"] else y
        require(group in groups or k in config["separate_products"],"Produit hors millésime")
        g=groups.setdefault(group,{})
        require("commissions" not in g,"Produit commission en double "+group)
        g["commissions"]="territoires/"+p["file"]
        raw=(root/g["commissions"]).read_bytes()
        if "sha256" in p:require(sha(raw)==p["sha256"],"Empreinte produit "+k)
        if "bytes" in p:require(len(raw)==p["bytes"],"Taille produit "+k)
    require(set(config["separate_products"])<=product_keys,"Produit séparé absent")
    require(all(set(groups[str(y)])=={"regions","departements","commissions"} for y in years),"Échelons annuels")
    paths=[rel for g in groups.values() for rel in g.values()]
    require(len(paths)==len(set(paths))==config["expected"]["collections"],"Périmètre collections")
    require(len(groups)==config["expected"]["groups"],"Périmètre groupes")
    originals={rel:(root/rel).read_bytes() for rel in sorted(paths)}
    registry={"path":reg_rel,"sha256":sha((root/reg_rel).read_bytes()),"git_blob":config["registry_git_blob"]}
    return groups,originals,registry

def write_content(root,kind,obj,resources):
    raw=serial(obj);h=sha(raw);rel=f"{kind}/{h}.json";p=root/rel
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():require(p.read_bytes()==raw,"Collision")
    else:p.write_bytes(raw)
    resources[rel]={"sha256":h,"bytes":len(raw),"kind":kind}
    return rel
def build(source,config,output,work):
    groups,originals,registry=source_inventory(source,config)
    store={};members=collections.defaultdict(list);resources={};mapping={};sources={};n=0
    for group,slots in sorted(groups.items()):
        objects={};metadata={};signature=[]
        for slot,rel in sorted(slots.items()):
            raw=originals[rel];fc=json.loads(raw);require(fc["type"]=="FeatureCollection","Collection "+rel)
            features=fc["features"];require(features,"Collection vide "+rel)
            field="version_key" if slot=="commissions" else "code"
            order=sorted(range(len(features)),key=lambda i:features[i]["properties"][field])
            keys=[features[i]["properties"][field] for i in order]
            require(all(isinstance(k,str) and k for k in keys) and len(set(keys))==len(keys),"Clés "+rel)
            sig=[]
            for i,k in zip(order,keys):
                f=features[i];require(f["type"]=="Feature" and set(f["geometry"])=={"type","coordinates"},"Feature "+rel)
                g=shape(f["geometry"]);require(g.geom_type in ("Polygon","MultiPolygon") and g.is_valid and not g.is_empty and not g.has_z,"Géométrie "+rel)
                sig.append((k,wkb(g)))
            signature.append((slot,tuple(sig)))
            objects[slot]={"type":"FeatureCollection","features":[{"type":"Feature","geometry":features[i]["geometry"]} for i in order]}
            rank={i:j for j,i in enumerate(order)}
            metadata[rel]={"collection":without(fc,"features"),"features":[{"index":rank[i],"metadata":without(f,"geometry")} for i,f in enumerate(features)]}
            sources[rel]={"sha256":sha(raw),"bytes":len(raw),"features":len(features)}
            n+=len(features)
        # Produits séparés ne peuvent pas être mutualisés avec un groupe annuel.
        sig=(group if group.startswith("separe-") else "annuel",tuple(signature))
        if sig not in store:
            src=work/(group+"-input.json");dest=work/(group+"-topo.json")
            src.write_bytes(serial(objects))
            subprocess.run(["node",str(HERE/"codec.cjs"),"build",str(src),str(dest)],check=True)
            topo=read(dest)
            store[sig]=write_content(output,"topologies",topo,resources)
        topo_rel=store[sig];members[topo_rel].append(group)
        meta_rel=write_content(output,"metadata",{"schema":"adlfi.territoires.diffusion.metadata.v1","collections":metadata},resources)
        for slot,rel in slots.items():mapping[rel]={"topology":topo_rel,"metadata":meta_rel,"object":slot,"features":sources[rel]["features"]}
    counts={"collections":len(mapping),"features":n,"groups":len(groups),"topologies":sum(v["kind"]=="topologies" for v in resources.values()),"metadata":sum(v["kind"]=="metadata" for v in resources.values())}
    expected=config["expected"]
    require(counts=={k:expected[k] for k in counts},"Effectifs qualifiés "+repr(counts))
    shared=sorted(sorted(int(y) for y in yy) for yy in members.values() if len(yy)>1)
    require(shared==expected["shared_years"],"Mutualisation qualifiée "+repr(shared))
    manifest={"schema":SCHEMA,"source_commit":config["source_commit"],"registry":registry,"years":config["years"],"counts":counts,"sources":sources,"mapping":mapping,"resources":resources,"groups":dict(members),"quantization":False}
    (output/"manifest.json").write_bytes(serial(manifest)+b"\n")
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",type=Path,required=True);p.add_argument("--config",type=Path,default=HERE/"corpus.json");p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    source=a.source.resolve();output=a.output.resolve()
    require(not output.exists() and not output.is_relative_to(source),"Sortie interdite")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="g16-",dir=output.parent) as tmp:
        stage=Path(tmp)/"diffusion";stage.mkdir()
        manifest=build(source,read(a.config),stage,Path(tmp))
        # La sortie ne devient disponible qu'après contrôle indépendant.
        subprocess.run([sys.executable,str(HERE/"verifier.py"),"--source",str(source),"--config",str(a.config.resolve()),"--distribution",str(stage),"--report",str(Path(tmp)/"rapport.json")],check=True)
        require(not git(source,"status","--porcelain","--untracked-files=all"),"Corpus modifié")
        stage.rename(output)
    print("G16 génération",json.dumps(manifest["counts"],sort_keys=True),flush=True)
if __name__=="__main__":main()
