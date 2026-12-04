#!/usr/bin/env python3
"""CA04.5E : acquisition de candidats topographiques indépendants des limites.

Requêtes bornées, réponse brute conservée dans la recette, inventaire et
empreintes. Aucune homologie ni géoréférence déduite automatiquement.
"""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pyproj import CRS, Transformer

ROOT=Path(__file__).resolve().parents[3]
# Fenêtre de prospection, non emprise de la carte.
BBOX=(6.71,44.91,6.78,44.97)
SERVICES=[
    ("piemonte_oro","https://geoservices.csi.it/ms/wfs/taims/rp-01/taimswfs/bdtre_oro","1.0.0",32632,["PT_QUO"]),
    ("piemonte_idro","https://geoservices.csi.it/ms/wfs/taims/rp-01/taimswfs/bdtre_idro","1.0.0",32632,["ND_IDR"]),
    ("piemonte_imm","https://geoservices.csi.it/ms/wfs/taims/rp-01/taimswfs/bdtre_imm","1.0.0",32632,["EDIFC"]),
    ("ign","https://data.geopf.fr/wfs/ows","2.0.0",2154,["detail_orographique","noeud_hydrographique","batiment"]),
]
LIMIT=10000
MAX_BYTES=50_000_000

def local(tag):
    return tag.rsplit("}",1)[-1]

def fetch(base,params):
    url=base+"?"+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"User-Agent":"AdlFI-CA04.5E/1.0"})
    try:
        response=urllib.request.urlopen(req,timeout=60)
    except urllib.error.HTTPError as exc:
        body=exc.read(16384).decode("utf-8",errors="replace")
        raise ValueError(f"HTTP {exc.code} ; URL {url} ; réponse {body}") from exc
    with response:
        raw=response.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES: raise ValueError("Réponse trop volumineuse")
        info={"request_url":url,"response_url":response.geturl(),
              "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
              "content_type":response.headers.get("Content-Type"),
              "last_modified":response.headers.get("Last-Modified"),
              "etag":response.headers.get("ETag")}
    return raw,info

def types(root):
    if local(root.tag)!="WFS_Capabilities":raise ValueError("GetCapabilities non conforme")
    result={}
    for f in root.iter():
        if local(f.tag)=="FeatureType":
            name=next((x.text for x in f if local(x.tag)=="Name"),None)
            if name:
                default=[x.text.strip() for x in f if local(x.tag) in ("SRS","DefaultSRS","DefaultCRS") and x.text]
                others=[x.text.strip() for x in f if local(x.tag) in ("OtherSRS","OtherCRS") and x.text]
                result[name]={"default":default,"other":others}
    return result

def select(names,target,service):
    # Ne pas sélectionner une couche administrative ou un produit homonyme.
    pool=[x for x in names if x.split(":")[-1].casefold()==target.casefold() or
          x.split(":")[-1].casefold().endswith("_"+target.casefold())]
    if service=="ign":
        pool=[x for x in pool if x=="BDTOPO_V3:"+target]
    if len(pool)!=1:raise ValueError("Couche non unique : "+target+" "+str(pool))
    return pool[0]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    if a.output.exists() or a.output.resolve().is_relative_to(ROOT/"docs"):
        raise ValueError("Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca04.clavieres.references.v1",
        "status":"ACQUISITION_CANDIDATE_NON_VALIDE_NON_PUBLIABLE",
        "acquired_at_utc":datetime.now(timezone.utc).isoformat(),"bbox_wgs84_lonlat":BBOX,
        "services":[],"qualified_gcps":0,"georeferencing":None,"masks_generated":0,
        "limits":["Sources vivantes : empreintes de l'acquisition, pas de garantie de réacquisition à l'octet.",
            "La fenêtre est une zone de prospection, pas une géoréférence de la carte.",
            "Aucune limite administrative demandée.",
            "Un objet contemporain ne prouve pas l'homologie historique.",
            "Les réponses brutes restent hors dépôt ; contrôler les conditions de réutilisation avant diffusion."]}
    failed=False
    for service,base,version,epsg,targets in SERVICES:
        record={"service":service,"endpoint":base,"requested_version":version,"layers":[]}
        report["services"].append(record)
        try:
            raw,info=fetch(base,{"service":"WFS","version":version,"request":"GetCapabilities"})
            root=ET.fromstring(raw)
            names=types(root)
            actual=root.attrib.get("version")
            if actual not in ("1.0.0","1.1.0","2.0.0"):raise ValueError("Version WFS non reconnue")
            record.update({"capabilities":info,"version":actual,"available_types":names})
            (a.output/(service+"_capabilities.xml")).write_bytes(raw)
            for target in targets:
                entry={"target":target}
                record["layers"].append(entry)
                try:
                    name=select(names,target,service)
                    entry.update({"typename":name,"advertised_crs":names[name]})
                    defaults=names[name]["default"]
                    if len(defaults)!=1:raise ValueError("CRS par défaut non unique "+str(defaults))
                    crs=defaults[0]
                    target_crs=CRS.from_user_input(crs)
                    bounds=Transformer.from_crs(4326,target_crs,always_xy=True).transform_bounds(*BBOX,densify_pts=21)
                    axes=[x.direction.lower() for x in target_crs.axis_info[:2]]
                    if actual=="1.0.0" or axes==["east","north"]:
                        ordered=bounds
                    elif axes==["north","east"]:
                        ordered=(bounds[1],bounds[0],bounds[3],bounds[2])
                    else:
                        raise ValueError("Ordre des axes non traité "+str(axes))
                    bbox=",".join(str(round(x,8)) for x in ordered)
                    entry.update({"bbox":bbox,"bbox_xy":bounds,"axis_directions":axes,
                                  "default_crs":crs,"request_mode":"default_crs_four_value_bbox"})
                    params={"service":"WFS","version":actual,"request":"GetFeature","bbox":bbox}
                    if actual=="2.0.0":
                        params.update({"typeNames":name,"count":str(LIMIT)})
                    else:
                        params.update({"typeName":name,"maxFeatures":str(LIMIT)})
                    raw,info=fetch(base,params)
                    doc=ET.fromstring(raw)
                    if local(doc.tag)!="FeatureCollection":raise ValueError("Réponse non FeatureCollection : "+raw[:16384].decode("utf-8",errors="replace"))
                    members=[x for x in doc.iter() if local(x.tag) in ("featureMember","member")
                        and x.tag.startswith(("{http://www.opengis.net/gml","{http://www.opengis.net/wfs"))]
                    n=len(members)
                    if not n:
                        n=sum(len(x) for x in doc.iter() if local(x.tag)=="featureMembers")
                    if n>=LIMIT:raise ValueError("Limite atteinte ; extrait potentiellement tronqué")
                    matched=doc.attrib.get("numberMatched")
                    if matched and matched.isdigit() and int(matched)!=n:
                        raise ValueError("Nombre de réponses différent de numberMatched")
                    srs=sorted({x.attrib["srsName"] for x in doc.iter() if "srsName" in x.attrib})
                    entry.update({"typename":name,"response":info,"feature_count":n,
                        "numberMatched":matched,"declared_srs":srs,"requested_srs":None,
                        "status":"EXTRAIT_A_CONTROLER"})
                    (a.output/(service+"_"+target+".gml")).write_bytes(raw)
                except Exception as exc:
                    entry["error"]=str(exc);failed=True
        except Exception as exc:
            record["error"]=str(exc);failed=True
    report["status"]="ACQUISITION_PARTIELLE_A_REVOIR" if failed else "EXTRAITS_ACQUIS_A_QUALIFIER"
    (a.output/"rapport_CA04_5E.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"services":[{"service":x["service"],
        "error":x.get("error"),"layers":x["layers"]} for x in report["services"]]},ensure_ascii=False),flush=True)
    if failed:raise SystemExit(1)

if __name__=="__main__":
    main()
