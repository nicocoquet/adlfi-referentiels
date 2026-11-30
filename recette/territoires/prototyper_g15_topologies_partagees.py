#!/usr/bin/env python3
"""G15.5 : mutualisation annuelle stricte des topologies, métadonnées séparées."""
import argparse
import collections
import hashlib
import json
import subprocess
from pathlib import Path
from shapely import normalize, to_wkb
from shapely.geometry import shape
from prototyper_g15_blocs import corpus, annual, metrics, size, read, require, serial, BASE

def digest(data):return hashlib.sha256(data).hexdigest()
def without(obj,*keys):return {k:v for k,v in obj.items() if k not in keys}
def wkb(g):return to_wkb(normalize(g),byte_order=1,output_dimension=2)
def slot(rel):
    if rel.startswith("lieux-historique/"):return rel.split("/")[1].split("-")[0]
    return "commissions"
def key(f,s):return str(f["properties"]["version_key" if s=="commissions" else "code"])
def write_content(root,kind,obj):
    data=serial(obj);rel=f"{kind}/{digest(data)}.json";dest=root/rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():require(dest.read_bytes()==data,"Collision SHA")
    else:dest.write_bytes(data)
    return rel
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",type=Path,required=True);p.add_argument("--prototype",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--report",type=Path,required=True);a=p.parse_args()
    require(not a.output.exists() and not a.report.exists(),"Sortie existante")
    require(not a.output.resolve().is_relative_to(a.source.resolve()) and not a.report.resolve().is_relative_to(a.source.resolve()),"Sortie dans le corpus")
    require(subprocess.check_output(["git","-C",str(a.source),"rev-parse","HEAD"],text=True).strip()==BASE,"Commit source")
    require(not subprocess.check_output(["git","-C",str(a.source),"status","--porcelain"],text=True).strip(),"Corpus non propre")
    registry,paths,originals,*_=corpus(a.source/"docs/data")
    years=annual(registry);annual_root=a.prototype/"millesime"
    manifest=read(annual_root/"manifest.json");groups=collections.defaultdict(list)
    require(set(manifest["mapping"])==set(paths),"Périmètre G15.3")
    for rel,m in manifest["mapping"].items():groups[m["file"]].append((rel,m["object"]))
    require(len(groups)==14,"13 années + OM")
    a.output.mkdir(parents=True)
    store={};signatures={};resources={};mapping={};members=collections.defaultdict(list)
    for filename,items in sorted(groups.items()):
        topo=read(annual_root/filename)
        require(topo["type"]=="Topology" and "transform" not in topo,"TopoJSON non quantifié")
        objects={};metadata={};signature=[]
        for rel,obj in sorted(items,key=lambda i:slot(i[0])):
            s=slot(rel);require(s not in objects,"Échelon dupliqué")
            original=json.loads(originals[rel]);features=original["features"]
            geometries=topo["objects"][obj]["geometries"]
            require(len(geometries)==len(features),"Effectifs")
            order=sorted(range(len(features)),key=lambda i:key(features[i],s))
            keys=[key(features[i],s) for i in order]
            require(len(keys)==len(set(keys)),"Clés uniques")
            # Les WKB complets (pas uniquement leur empreinte) qualifient l'identité.
            signature.append((s,tuple((key(features[i],s),wkb(shape(features[i]["geometry"]))) for i in order)))
            objects[s]={"type":"GeometryCollection","geometries":[{k:v for k,v in geometries[i].items() if k in ("type","arcs")} for i in order]}
            rank={i:j for j,i in enumerate(order)}
            metadata[rel]={"collection":without(original,"features"),"features":[{"index":rank[i],"metadata":without(f,"geometry")} for i,f in enumerate(features)]}
        # OM séparé même en cas d'identité fortuite. Ne pas déduire une identité institutionnelle.
        sig=(filename=="outre-mer.topojson",tuple(signature))
        if sig not in store:
            bare={"type":"Topology","objects":objects,"arcs":topo["arcs"]}
            if "bbox" in topo:bare["bbox"]=topo["bbox"]
            store[sig]=write_content(a.output,"topologies",bare)
        topo_rel=store[sig];members[topo_rel].append(filename)
        meta_rel=write_content(a.output,"metadata",{"schema":"adlfi.recette.topology-metadata.v1","collections":metadata})
        for rel,obj in items:mapping[rel]={"topology":topo_rel,"metadata":meta_rel,"object":slot(rel)}
    require(set(mapping)==set(paths),"40 collections")
    # Une entrée de manifeste distincte par collection, pas de réutilisation des propriétés d'une autre année.
    out_manifest={"schema":"adlfi.recette.topology-shared.v1","mapping":mapping}
    (a.output/"manifest.json").write_bytes(serial(out_manifest))
    deps={rel:["manifest.json",m["topology"],m["metadata"]] for rel,m in mapping.items()}
    for name in sorted({n for d in deps.values() for n in d}):resources[name]=size((a.output/name).read_bytes())
    # Décodeur JS séparé, puis contrôle GEOS indépendant sur le résultat réellement décodé.
    subprocess.run(["node",str(Path(__file__).with_name("decoder_g15_topologies_partagees.cjs")),str(a.output),str(a.output/"decoded")],check=True)
    counts=collections.Counter()
    for rel in paths:
        x=json.loads(originals[rel]);y=read(a.output/"decoded"/rel)
        require(without(x,"features")==without(y,"features"),"Métadonnées collection "+rel)
        require(len(x["features"])==len(y["features"]),"Effectifs "+rel)
        for f,g in zip(x["features"],y["features"]):
            require(without(f,"geometry")==without(g,"geometry"),"Métadonnées feature "+rel)
            h,j=shape(f["geometry"]),shape(g["geometry"])
            require(h.geom_type==j.geom_type and h.is_valid and j.is_valid and not h.is_empty and not j.is_empty,"Validité "+rel)
            require(h.equals(j) and wkb(h)==wkb(j),"Égalité stricte "+rel)
            counts["equal_topology"]+=1;counts["equal_normalized_wkb"]+=1
            if f["geometry"]==g["geometry"]:counts["identical_json_coordinates"]+=1
    require(counts["equal_topology"]==1607,"1607 occurrences")
    variants={"geojson":metrics({p:size(b) for p,b in originals.items()},{p:[p] for p in paths},years)}
    baseline_deps={rel:["manifest.json",m["file"]] for rel,m in manifest["mapping"].items()}
    baseline_resources={name:size((annual_root/name).read_bytes()) for name in sorted({n for d in baseline_deps.values() for n in d})}
    variants["millesime"]=metrics(baseline_resources,baseline_deps,years)
    variants["partage"]=metrics(resources,deps,years)
    report={"status":"PROTOTYPE_NON_PUBLIABLE","source_commit":BASE,"variants":variants,"topologies":len(store),"metadata_files":len({m["metadata"] for m in mapping.values()}),"groups":dict(members),"validation":dict(counts),"limits":["Comparaison stricte des clés par échelon et WKB normalisés complets, égalité GEOS confirmée sur toutes les restitutions. Aucun seuil, aucune quantification, ni déduction d'identité juridique.","Les ordres et points de départ des anneaux peuvent changer ; la restitution octet pour octet des GeoJSON n'est pas revendiquée.","Métadonnées de collection et de chaque feature conservées dans l'ordre original, index de correspondance indépendant de l'ordre des géométries partagées.","Manifeste, topologies et métadonnées comptés, client commun exclu. Gzip simulé et cache parfait sur les scénarios G15.3 ; pas de benchmark navigateur pour cette variante.","Registre et autres ressources communs exclus."]}
    a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_bytes(serial(report)+b"\n")
    print("G15 partage",json.dumps({**{k:v for k,v in report.items() if k!="variants"},"variants":{k:{"storage":v["storage"],"cold_medians":v["cold_medians"],"cold_maxima":v["cold_maxima"],"journeys":{n:{k:x[k] for k in ("requests","bytes","gzip_bytes")} for n,x in v["journeys"].items()}} for k,v in variants.items()}},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
