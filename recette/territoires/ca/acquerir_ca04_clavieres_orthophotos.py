#!/usr/bin/env python3
"""CA04.5G : extraits orthophotographiques IGN pour contrôler les homologies.

Aucune superposition à la carte ancienne et aucun GCP construit.
Les images sont des extraits de recette sous Licence Ouverte 2.0.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image, ImageStat
from pyproj import Transformer
from acquerir_ca04_clavieres_reperes import ROOT, fetch, local

BASE="https://data.geopf.fr/wms-r/wms"
LAYERS=("ORTHOIMAGERY.ORTHOPHOTOS.1950-1965","ORTHOIMAGERY.ORTHOPHOTOS.1965-1980")
# Fenêtre de prospection resserrée autour du village et du Fort du Bœuf,
# indépendante du calage non réalisé de la carte 1967.
BBOX_WGS84=(6.737,44.926,6.765,44.949)
CRS="EPSG:2154"
PIXEL_M=2

def require(ok,msg):
    if not ok:raise ValueError(msg)

def text_children(node,tag):
    return [x.text.strip() for x in node if local(x.tag)==tag and x.text]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--detail",action="store_true",help="Fenêtre du village sélectionnée sur les extraits 2 m")
    a=parser.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    acquired=datetime.now(timezone.utc).isoformat()
    raw,info=fetch(BASE,{"SERVICE":"WMS","REQUEST":"GetCapabilities","VERSION":"1.3.0"})
    root=ET.fromstring(raw)
    require(local(root.tag)=="WMS_Capabilities" and root.attrib.get("version")=="1.3.0","Capabilities WMS")
    layers={}
    def walk(node,inherited):
        available=set(inherited)|set(text_children(node,"CRS"))
        if local(node.tag)=="Layer":
            names=text_children(node,"Name")
            if names:
                require(len(names)==1,"Nom de couche ambigu")
                if names[0] in LAYERS:
                    require(names[0] not in layers,"Couche non unique")
                    layers[names[0]]={"crs":sorted(available),"title":text_children(node,"Title")}
        for child in node:walk(child,available)
    walk(root,set())
    require(set(layers)==set(LAYERS),"Couche(s) historique(s) absente(s)")
    require(all(CRS in x["crs"] for x in layers.values()),"Lambert-93 non annoncé")
    getmap=next((x for x in root.iter() if local(x.tag)=="GetMap"),None)
    require(getmap is not None,"GetMap absent")
    formats=text_children(getmap,"Format")
    fmt=next((x for x in ("image/png","image/jpeg") if x in formats),None)
    require(fmt is not None,"Format raster absent")
    t=Transformer.from_crs(4326,2154,always_xy=True)
    bounds=t.transform_bounds(*BBOX_WGS84,densify_pts=21)
    pixel_m=0.5 if a.detail else PIXEL_M
    if a.detail:
        # Crop [300,420,750,800] de l'extrait 2 m CA04.5G vérifié.
        # Coordonnées des bords de pixels, et non de leurs centres.
        xmin,ymin,xmax,ymax=995230,6433234,996130,6433994
    else:
        xmin,ymin=[math.floor(x/pixel_m)*pixel_m for x in bounds[:2]]
        xmax,ymax=[math.ceil(x/pixel_m)*pixel_m for x in bounds[2:]]
    width=int((xmax-xmin)/pixel_m);height=int((ymax-ymin)/pixel_m)
    require(width*pixel_m==xmax-xmin and height*pixel_m==ymax-ymin,"Emprise non entière en pixels")
    require(0<width<=2048 and 0<height<=2048,"Dimensions de prospection")
    report={"schema":"adlfi.recette.ca04.clavieres.orthophotos.v1",
        "status":"ACQUISITION_CANDIDATE_NON_PUBLIABLE","acquired_at_utc":acquired,
        "capabilities":info,"source":"IGN — BD ORTHO Historique",
        "source_metadata":"https://www.data.gouv.fr/datasets/bd-ortho-r-historique",
        "license":"Licence Ouverte 2.0","source_crs":CRS,
        "bbox_wgs84_prospection":BBOX_WGS84,"bbox_lambert93":[xmin,ymin,xmax,ymax],
        "pixel_size_m":pixel_m,"dimensions":[width,height],"images":[],
        "detail":a.detail,
        "qualified_gcps":0,"georeferencing":None,"masks_generated":0,
        "limits":["Emprise choisie pour prospection, non géoréférence de la carte de 1967.",
                  "Résolution de rendu, non résolution native ni exactitude absolue.",
                  "La couverture locale, notamment côté italien, doit être inspectée.",
                  "Les dates exactes des clichés doivent être recherchées dans les graphes de mosaïquage.",
                  "Aucune homologie ni frontière déduite automatiquement."]}
    failed=False
    for layer in LAYERS:
        rec={"layer":layer,"title":layers[layer]["title"]}
        report["images"].append(rec)
        try:
            params={"SERVICE":"WMS","VERSION":"1.3.0","REQUEST":"GetMap","LAYERS":layer,
                    "STYLES":"","CRS":CRS,"BBOX":",".join(map(str,(xmin,ymin,xmax,ymax))),
                    "WIDTH":str(width),"HEIGHT":str(height),"FORMAT":fmt,"TRANSPARENT":"TRUE"}
            data,provenance=fetch(BASE,params)
            with Image.open(BytesIO(data)) as im:
                require(im.size==(width,height),"Dimensions divergentes")
                require(im.format in ("PNG","JPEG"),"Format d'image inattendu")
                rgba=im.convert("RGBA")
                extrema=ImageStat.Stat(rgba.convert("L")).extrema[0]
                rec.update({"response":provenance,"mode":im.mode,"format":im.format,
                            "gray_extrema":extrema,"alpha_extrema":rgba.getchannel("A").getextrema(),
                            "nonzero_alpha_fraction":1-rgba.getchannel("A").histogram()[0]/(width*height)})
            stem=layer.rsplit(".",1)[-1]
            ext=".png" if fmt=="image/png" else ".jpg"
            (a.output/(stem+ext)).write_bytes(data)
            # World file: centre du pixel supérieur gauche, axe Y négatif.
            (a.output/(stem+(".pgw" if ext==".png" else ".jgw"))).write_text(
                f"{pixel_m}\n0\n0\n{-pixel_m}\n{xmin+pixel_m/2}\n{ymax-pixel_m/2}\n")
            (a.output/(stem+".prj")).write_text(t.target_crs.to_wkt(),encoding="utf-8")
            rec.update({"filename":stem+ext,"status":"IMAGE_A_INSPECTER",
                        "coverage_qualified":False})
        except Exception as exc:
            rec.update({"status":"ECHEC","error":str(exc)})
            failed=True
    report["status"]="ACQUISITION_PARTIELLE_A_REVOIR" if failed else "IMAGES_ACQUISES_A_INSPECTER"
    (a.output/"rapport_CA04_5G.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False),flush=True)
    if failed:raise SystemExit(1)

if __name__=="__main__":
    main()
