#!/usr/bin/env python3
"""Contrôle du produit de diffusion : inventaire exhaustif et restitution indépendante."""
import argparse
import collections
import gzip
import json
import re
import subprocess
import tempfile
from pathlib import Path
from shapely.geometry import shape
from generer import HERE, SCHEMA, source_inventory, read, require, serial, sha, without, wkb

def verify(source,config,dist):
    groups,originals,registry=source_inventory(source,config)
    manifest=read(dist/"manifest.json")
    require(set(manifest)=={"schema","source_commit","registry","years","counts","sources","mapping","resources","groups","quantization"},"Clés manifeste")
    require(manifest["schema"]==SCHEMA and manifest["quantization"] is False,"Schéma")
    require(manifest["source_commit"]==config["source_commit"] and manifest["registry"]==registry and manifest["years"]==config["years"],"Provenance")
    require(set(manifest["sources"])==set(manifest["mapping"])==set(originals),"Collections")
    resources=manifest["resources"];expected=config["expected"]
    require(set(resources)=={m[k] for m in manifest["mapping"].values() for k in ("topology","metadata")},"Dépendances")
    require(all(not p.is_symlink() for p in dist.rglob("*")),"Lien symbolique interdit")
    actual={p.relative_to(dist).as_posix() for p in dist.rglob("*") if p.is_file()}
    require(actual=={"manifest.json",*resources},"Fichiers orphelins/manquants")
    totals={"bytes":0,"gzip_bytes":0}
    for rel in sorted(actual):
        raw=(dist/rel).read_bytes();totals["bytes"]+=len(raw);totals["gzip_bytes"]+=len(gzip.compress(raw,compresslevel=9,mtime=0))
        if rel=="manifest.json":continue
        require(re.fullmatch(r"(topologies|metadata)/[a-f0-9]{64}\.json",rel),"Chemin ressource")
        h=sha(raw);kind=rel.split("/")[0]
        require(rel==f"{kind}/{h}.json" and resources[rel]=={"sha256":h,"bytes":len(raw),"kind":kind},"Empreinte ressource "+rel)
    features=0;members=collections.defaultdict(list);shared_metadata=set()
    for group,slots in sorted(groups.items()):
        mappings=[manifest["mapping"][rel] for rel in slots.values()]
        topologies={m["topology"] for m in mappings};metadata={m["metadata"] for m in mappings}
        require(len(topologies)==len(metadata)==1,"Groupe "+group)
        topo_rel=next(iter(topologies));meta_rel=next(iter(metadata));members[topo_rel].append(group)
        require(meta_rel not in shared_metadata,"Métadonnées annuelles partagées");shared_metadata.add(meta_rel)
        topo=read(dist/topo_rel);meta=read(dist/meta_rel)
        require(set(topo)<= {"type","bbox","objects","arcs"} and topo["type"]=="Topology","Topologie")
        require(set(topo["objects"])==set(slots),"Objets "+group)
        require(meta["schema"]=="adlfi.territoires.diffusion.metadata.v1" and set(meta["collections"])==set(slots.values()),"Métadonnées "+group)
        for slot,rel in slots.items():
            raw=originals[rel];n=len(json.loads(raw)["features"]);features+=n
            require(manifest["sources"][rel]=={"sha256":sha(raw),"bytes":len(raw),"features":n},"Source "+rel)
            require(manifest["mapping"][rel]=={"topology":topo_rel,"metadata":meta_rel,"object":slot,"features":n},"Association "+rel)
    require(manifest["groups"]==dict(members),"Groupes")
    shared=sorted(sorted(int(y) for y in yy) for yy in members.values() if len(yy)>1)
    require(shared==expected["shared_years"],"Partage annuel")
    counts={"collections":len(originals),"features":features,"groups":len(groups),"topologies":len(members),"metadata":len(shared_metadata)}
    require(manifest["counts"]==counts=={k:expected[k] for k in counts},"Effectifs")
    checked=0
    with tempfile.TemporaryDirectory(prefix="g16-verify-") as work:
        decoded=Path(work)/"decoded"
        subprocess.run(["node",str(HERE/"codec.cjs"),"decode",str(dist),str(decoded)],check=True)
        for rel,raw in originals.items():
            x=json.loads(raw);y=read(decoded/rel)
            require(without(x,"features")==without(y,"features"),"Provenance "+rel)
            require(len(x["features"])==len(y["features"]),"Effectifs "+rel)
            for f,g in zip(x["features"],y["features"]):
                require(without(f,"geometry")==without(g,"geometry"),"Métadonnées "+rel)
                h,j=shape(f["geometry"]),shape(g["geometry"])
                require(h.geom_type==j.geom_type and h.is_valid and j.is_valid and not j.is_empty and not j.has_z,"Validité "+rel)
                require(h.equals(j) and wkb(h)==wkb(j),"Égalité stricte "+rel)
                checked+=1
    require(checked==features,"Parité")
    return {"status":"RECETTE_G16_OK_NON_PUBLIE","source_commit":config["source_commit"],"counts":counts,"shared_years":shared,"equal_topology":checked,"equal_normalized_wkb":checked,"manifest_sha256":sha((dist/"manifest.json").read_bytes()),"distribution":{**totals,"files":len(actual)}}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",type=Path,required=True);p.add_argument("--config",type=Path,default=HERE/"corpus.json");p.add_argument("--distribution",type=Path,required=True);p.add_argument("--report",type=Path,required=True);a=p.parse_args()
    require(not a.report.exists() and not a.report.resolve().is_relative_to(a.source.resolve()) and not a.report.resolve().is_relative_to(a.distribution.resolve()),"Rapport hors corpus/distribution")
    report=verify(a.source.resolve(),read(a.config),a.distribution.resolve())
    a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_bytes(serial(report)+b"\n")
    print("G16 vérification",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
