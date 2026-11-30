#!/usr/bin/env python3
"""G15.3 : contrôler les restitutions TopoJSON et simuler leurs transferts."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
from shapely import normalize, to_wkb
from shapely.geometry import shape
from prototyper_g15_blocs import corpus, annual, metrics, size, read, require, serial

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",type=Path,required=True);p.add_argument("--prototype",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(not a.output.exists(),"Sortie existante")
    registry,paths,originals,*_=corpus(a.source/"docs/data")
    years=annual(registry)
    variants={"geojson":metrics({p:size(b) for p,b in originals.items()},{p:[p] for p in paths},years)}
    baseline=Path(__file__).with_name("rapport-g15-blocs-synthese.json")
    variants["same_usage"]=read(baseline)["summary"]["same_usage"]
    for variant in ("collection","millesime","global"):
        root=a.prototype/variant;manifest=read(root/"manifest.json");mapping=manifest["mapping"]
        require(set(mapping)==set(paths) and manifest["occurrenceCount"]==1607,"Périmètre")
        counts=collections.Counter()
        for rel in paths:
            original=json.loads(originals[rel]);decoded=read(root/"decoded"/rel)
            require({k:v for k,v in original.items() if k!="features"}=={k:v for k,v in decoded.items() if k!="features"},"Métadonnées "+rel)
            require(len(original["features"])==len(decoded["features"]),"Effectifs "+rel)
            for x,y in zip(original["features"],decoded["features"]):
                require({k:v for k,v in x.items() if k!="geometry"}=={k:v for k,v in y.items() if k!="geometry"},"Propriétés "+rel)
                g,h=shape(x["geometry"]),shape(y["geometry"])
                require(g.geom_type==h.geom_type and g.is_valid and h.is_valid and not g.is_empty and not h.is_empty,"Type/validité "+rel)
                require(g.equals(h),"Égalité topologique "+rel+" "+str(x.get("id",x["properties"].get("code"))))
                counts["equal_topology"]+=1
                if x["geometry"]==y["geometry"]:counts["identical_json_coordinates"]+=1
                if to_wkb(normalize(g),byte_order=1,output_dimension=2)==to_wkb(normalize(h),byte_order=1,output_dimension=2):counts["equal_normalized_wkb"]+=1
        require(counts["equal_topology"]==1607,"1607 géométries")
        files=sorted({m["file"] for m in mapping.values()})
        resources={name:size((root/name).read_bytes()) for name in [*files,"manifest.json"]}
        # Le manifeste est chargé une fois, le reste à la demande. Les fichiers
        # décodés ne sont que des témoins de recette, jamais comptés en diffusion.
        deps={rel:["manifest.json",mapping[rel]["file"]] for rel in paths}
        variants[variant]={**metrics(resources,deps,years),"topology":{"files":len(files),"arcs":manifest["arcCount"],"arc_coordinate_occurrences":manifest["coordinateCount"],"validation":dict(counts),"quantization":False}}
    report={"status":"PROTOTYPE_NON_PUBLIABLE","source_commit":"f5f1ed8be1642e3ccae2cb99a09a681509e2b0a4","variants":variants,"limits":["TopoJSON non quantifié, aucune simplification supplémentaire ; égalité topologique GEOS vérifiée sur chaque géométrie décodée, propriétés et provenance exactes.","Égalité JSON des coordonnées et WKB normalisé mesurées séparément : ordre des anneaux et points de départ peuvent changer.","Variante millesime : départements/régions/commissions métropolitaines dans un même fichier par année ; produit ultramarin partagé séparément.","Variante globale : borne de stockage et de transfert, pas une proposition de chargement initial.","Volumes gzip simulés, cache parfait et mêmes scénarios G15.2 ; manifeste inclus, bibliothèque cliente et autres ressources communes non comptées. Pas de temps navigateur ni réseau réel."]}
    a.output.write_bytes(serial(report)+b"\n")
    print("G15 topo",json.dumps({k:{"storage":v["storage"],"cold_medians":v["cold_medians"],"cold_maxima":v["cold_maxima"],"topology":v.get("topology"),"journeys":{n:{k:x[k] for k in ("requests","bytes","gzip_bytes")} for n,x in v["journeys"].items()}} for k,v in variants.items()},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
