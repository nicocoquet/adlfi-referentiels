#!/usr/bin/env python3
"""G15.1 : diagnostic en lecture seule du corpus G14.
Identité JSON, normalisation GEOS, égalité topologique et segments communs.
Aucune tolérance ni modification des fonds sources.
"""
import argparse
import collections
import gzip
import hashlib
import itertools
import json
import subprocess
from pathlib import Path
from shapely import normalize, to_wkb
from shapely.geometry import shape
from shapely.ops import transform
from pyproj import Transformer

BASE="f5f1ed8be1642e3ccae2cb99a09a681509e2b0a4"
YEARS=[2013,*range(2015,2027)]
OM_REG={"01","02","03","04","06"}
OM_DEP={"971","972","973","974","975","976","977","978"}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def serial(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def zipped(b):return len(gzip.compress(b,compresslevel=9,mtime=0))
def read(p):return json.loads(p.read_bytes())
def digest_geom(g):return sha(to_wkb(normalize(g),byte_order=1,output_dimension=2))
def segments(g):
    polygons=[g] if g.geom_type=="Polygon" else g.geoms
    for p in polygons:
        for ring in [p.exterior,*p.interiors]:
            coords=list(ring.coords)
            for a,b in zip(coords,coords[1:]):
                if a!=b:yield tuple(sorted((a,b)))
def sizes(raw):return {"bytes":len(raw),"gzip_bytes":zipped(raw)}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",required=True,type=Path);p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    require(not a.output.exists(),"Sortie existante")
    require(not a.output.resolve().is_relative_to(a.source.resolve()),"Sortie dans le corpus")
    require(subprocess.check_output(["git","rev-parse","HEAD"],cwd=a.source,text=True).strip()==BASE,"Commit source")
    require(not subprocess.check_output(["git","status","--porcelain"],cwd=a.source,text=True).strip(),"Corpus non propre")
    root=a.source/"docs/data";registry=read(root/"territoires/registre.json")
    require(len(registry["products"])==14 and len(registry["bindings"])==72,"Registre G14")
    paths=[]
    for y in YEARS:
        for level in ("departements","regions"):paths.append((y,level,root/"lieux-historique"/f"{level}-{y}.geojson"))
    for product in registry["products"]:
        paths.append((int(product["reference_date"][:4]),"commissions",root/"territoires"/product["file"]))
    pool={};normalized={};records=[];indexes={};inventory=[];by_year=collections.defaultdict(lambda:collections.defaultdict(list))
    for y,level,path in paths:
        raw=path.read_bytes();fc=json.loads(raw);rel=str(path.relative_to(root))
        require(fc["type"]=="FeatureCollection","Collection "+rel)
        index={k:v for k,v in fc.items() if k!="features"};index["features"]=[]
        keys=set()
        for f in fc["features"]:
            props=f["properties"];key=props["version_key"] if level=="commissions" else props["code"]
            require(key not in keys,"Clé dupliquée "+rel+" "+key);keys.add(key)
            geometry=f["geometry"];gb=serial(geometry);h=sha(gb);g=shape(geometry)
            require(g.geom_type in ("Polygon","MultiPolygon") and g.is_valid and not g.is_empty and not g.has_z,"Géométrie "+rel+" "+key)
            if h in pool:require(serial(pool[h])==gb,"Collision JSON")
            else:pool[h]=geometry
            n=digest_geom(g)
            if n in normalized:require(to_wkb(normalize(normalized[n]),byte_order=1,output_dimension=2)==to_wkb(normalize(g),byte_order=1,output_dimension=2),"Collision WKB")
            else:normalized[n]=g
            row={"year":y,"level":level,"key":key,"file":rel,"raw_hash":h,"normalized_hash":n,"geometry":g}
            records.append(row);by_year[y][level].append(row)
            index["features"].append({**{k:v for k,v in f.items() if k!="geometry"},"geometry_ref":h})
        restored={**index,"features":[{**{k:v for k,v in f.items() if k!="geometry_ref"},"geometry":pool[f["geometry_ref"]]} for f in index["features"]]}
        require(serial(restored)==serial(fc),"Reconstruction JSON "+rel)
        indexes[rel]=index
        inventory.append({"year":y,"level":level,"file":rel,"sha256":sha(raw),"features":len(keys),**sizes(raw)})
    require(len(paths)==40 and len(records)==1607,"Périmètre G14")
    # L'égalité topologique impose la même enveloppe. Comparaison exacte GEOS,
    # entre toutes les signatures normalisées distinctes de chaque enveloppe.
    bounds=collections.defaultdict(list)
    for n,g in normalized.items():bounds[g.bounds].append(n)
    topo={};comparisons=0
    for hashes in bounds.values():
        representatives=[]
        for n in sorted(hashes):
            for r in representatives:
                comparisons+=1
                if normalized[n].equals(normalized[r]):topo[n]=r;break
            else:
                representatives.append(n);topo[n]=n
    for r in records:r["topological_hash"]=topo[r["normalized_hash"]]
    groups={}
    for level in ("departements","regions","commissions","all"):
        rr=[r for r in records if level=="all" or r["level"]==level]
        groups[level]={"occurrences":len(rr),**{k:len({r[k] for r in rr}) for k in ("raw_hash","normalized_hash","topological_hash")}}
    temporal=[];details=[];tx=Transformer.from_crs(4326,2154,always_xy=True).transform
    for y1,y2 in zip(YEARS,YEARS[1:]):
        for level in ("departements","regions","commissions"):
            aa={r["key"]:r for r in by_year[y1][level]};bb={r["key"]:r for r in by_year[y2][level]}
            shared=sorted(set(aa)&set(bb));counts=collections.Counter()
            for k in shared:
                x,z=aa[k],bb[k]
                category=next((label for field,label in (("raw_hash","json_identique"),("normalized_hash","normalise_identique"),("topological_hash","topologie_egale")) if x[field]==z[field]),"different")
                counts[category]+=1
                metro=(k not in OM_DEP if level=="departements" else k not in OM_REG if level=="regions" else "outre-mer" not in k)
                if category=="different" and metro:
                    g,h=transform(tx,x["geometry"]),transform(tx,z["geometry"])
                    require(g.is_valid and h.is_valid,"Projection Lambert93 "+k)
                    u=g.union(h).area
                    d=g.symmetric_difference(h).area
                    details.append({"from":y1,"to":y2,"level":level,"key":k,"hausdorff_discret_m":g.boundary.hausdorff_distance(h.boundary),"symmetric_difference_m2":d,"symmetric_difference_relative":d/u})
            temporal.append({"from":y1,"to":y2,"level":level,"common_keys":len(shared),"removed":sorted(set(aa)-set(bb)),"added":sorted(set(bb)-set(aa)),"categories":dict(counts)})
    # Segments de coordonnées strictement identiques, sans découpage ni snapping.
    # Ce décompte est une borne descriptive, pas une estimation TopoJSON.
    boundary=[]
    for y in YEARS:
        sets={};counts={}
        for level,rr in by_year[y].items():
            c=collections.Counter(s for r in rr for s in segments(r["geometry"]))
            sets[level]=set(c);counts[level]={"occurrences":sum(c.values()),"distinct":len(c)}
        boundary.append({"year":y,"levels":counts,"cross_level_intersections":{f"{l}/{m}":len(sets[l]&sets[m]) for l,m in itertools.combinations(sorted(sets),2)},"distinct_all":len(set().union(*sets.values()))})
    source_sizes={k:sum(r[k] for r in inventory) for k in ("bytes","gzip_bytes")}
    store=serial(pool);idx=[serial(i) for i in indexes.values()]
    storage={"source_geojson":source_sizes,"exact_geometry_store":sizes(store),"annual_indexes":{k:sum(sizes(b)[k] for b in idx) for k in ("bytes","gzip_bytes")}}
    storage["store_plus_indexes"]={k:storage["exact_geometry_store"][k]+storage["annual_indexes"][k] for k in ("bytes","gzip_bytes")}
    report={"status":"DIAGNOSTIC_NON_PUBLIABLE","source_commit":BASE,"years":YEARS,"inventory":inventory,"groups":groups,"topological_comparisons":comparisons,"temporal":temporal,"metropolitan_difference_diagnostics":details,"boundary_segments":boundary,"storage":storage,"limits":["Comparaison entre éditions et états disponibles ; 2014 absent.","Clés COG/version pour comparaisons temporelles, pas d'inférence d'identité institutionnelle.","Hausdorff discret GEOS et différence surfacique en Lambert93, uniquement en métropole ; pas de seuil de fusion.","Segments égaux à coordonnées exactes, sans découpage des arcs, ne préjugent pas du gain TopoJSON.","Simulation de stockage JSON exact : un bloc unique de géométries + index par fichier ; gzip simulé, pas de mesure de réseau ni de coût de chargement initial.","Reconstruction sémantique JSON intégrale, pas reproduction de l'encodage original à l'octet.","La normalisation et l'égalité GEOS sont des diagnostics distincts du stockage JSON exact."]}
    a.output.mkdir(parents=True)
    (a.output/"rapport-g15-audit.json").write_bytes(serial(report)+b"\n")
    print("G15 synthese",json.dumps({"files":len(paths),"groups":groups,"storage":storage,"topological_comparisons":comparisons,"metropolitan_difference_pairs":len(details)},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
