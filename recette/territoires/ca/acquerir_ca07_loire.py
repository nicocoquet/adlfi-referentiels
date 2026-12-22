#!/usr/bin/env python3
"""CA07.4A — acquisition de sources de prospection pour la Loire-Inférieure.

Ne reconstruit pas le cours de 1942 et ne produit aucun masque. Les emprises
sont des fenêtres de recherche, non une délimitation historique.
"""
import argparse
from datetime import datetime, timezone
from io import BytesIO
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image, ImageStat
from pyproj import CRS, Transformer
from acquerir_ca04_clavieres_reperes import (
    ROOT, fetch, local, types, select, acquire_layer,
)

WMS="https://data.geopf.fr/wms-r/wms"
WFS="https://data.geopf.fr/wfs/ows"
LAYERS=("ORTHOIMAGERY.ORTHOPHOTOS.1950-1965","ORTHOIMAGERY.ORTHOPHOTOS.1965-1980")
WINDOWS={
    "embouchure":(-2.37,47.19,-2.14,47.34),
    "estuaire-aval":(-2.17,47.22,-1.94,47.37),
    "cordemais":(-1.97,47.21,-1.74,47.36),
    "indre":(-1.77,47.16,-1.54,47.31),
    "nantes":(-1.57,47.15,-1.34,47.30),
    "mauves":(-1.37,47.19,-1.14,47.34),
    "ancenis":(-1.17,47.28,-0.94,47.43),
    "montrelais-fresne":(-0.97,47.33,-0.74,47.48),
}
GENERAL=(-2.37,47.15,-0.74,47.48)
PIXEL=10

def require(ok,msg):
    if not ok:raise ValueError(msg)

def text_children(node,tag):
    return [x.text.strip() for x in node if local(x.tag)==tag and x.text]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca07.loire.acquisition.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "acquired_at_utc":datetime.now(timezone.utc).isoformat(),
            "observations":["CA-S33-P-01","CA-S33-P-03"],
            "windows_wgs84":WINDOWS,"general_bbox":GENERAL,"images":[],"hydrographie":{},
            "local_dates_certified":False,"historical_boundary_certified":False,"masks_generated":0,
            "limits":["Fenêtres de prospection choisies manuellement; couverture effective à contrôler.",
                "BD ORTHO Historique: années de prise de vue locales à documenter; périodes nominales distinctes.",
                f"Résolution de rendu {PIXEL} m, ni résolution native ni précision historique.",
                "BD TOPO contemporaine: distinguer Loire, bras secondaires, canaux et axes fictifs de représentation.",
                "Tracé de 1942 et choix de l'axe du cours d'eau non établis.",
                "Reconstituer la Loire-Inférieure avant les mouvements Freigné et Fresne; identifier les îles et l'estuaire sans attribution automatique.",
                "Aucun prolongement artificiel, aucun découpage, aucune correction appliquée."]}
    failed=False
    try:
        raw,info=fetch(WMS,{"SERVICE":"WMS","REQUEST":"GetCapabilities","VERSION":"1.3.0"})
        (a.output/"wms_capabilities.xml").write_bytes(raw)
        root=ET.fromstring(raw)
        require(local(root.tag)=="WMS_Capabilities" and root.attrib.get("version")=="1.3.0","Capabilities WMS")
        available={}
        def walk(node,inherited):
            crs=set(inherited)|set(text_children(node,"CRS"))
            if local(node.tag)=="Layer":
                for n in text_children(node,"Name"):
                    if n in LAYERS:
                        require(n not in available,"Couche non unique")
                        available[n]={"crs":sorted(crs),"title":text_children(node,"Title")}
            for child in node:walk(child,crs)
        walk(root,set())
        require(set(available)==set(LAYERS) and all("EPSG:2154" in v["crs"] for v in available.values()),"Couches/CRS historiques")
        getmap=next(x for x in root.iter() if local(x.tag)=="GetMap")
        formats=text_children(getmap,"Format")
        fmt=next((x for x in ("image/png","image/jpeg") if x in formats),None)
        require(fmt,"Format raster absent")
        report["wms_capabilities"]=info
        report["wms_layers"]=available
        t=Transformer.from_crs(4326,2154,always_xy=True)
        for window,bbox in WINDOWS.items():
            b=t.transform_bounds(*bbox,densify_pts=21)
            x0,y0=[math.floor(v/PIXEL)*PIXEL for v in b[:2]]
            x1,y1=[math.ceil(v/PIXEL)*PIXEL for v in b[2:]]
            width,height=(x1-x0)//PIXEL,(y1-y0)//PIXEL
            require(0<width<=2048 and 0<height<=2048,"Dimensions "+window)
            for layer in LAYERS:
                item={"window":window,"layer":layer,"bbox_lambert93":[x0,y0,x1,y1],
                      "pixel_m":PIXEL,"dimensions":[width,height]}
                report["images"].append(item)
                try:
                    data,meta=fetch(WMS,{"SERVICE":"WMS","VERSION":"1.3.0","REQUEST":"GetMap","LAYERS":layer,
                        "STYLES":"","CRS":"EPSG:2154","BBOX":",".join(map(str,(x0,y0,x1,y1))),
                        "WIDTH":str(width),"HEIGHT":str(height),"FORMAT":fmt,"TRANSPARENT":"TRUE"})
                    with Image.open(BytesIO(data)) as im:
                        require(im.size==(width,height) and im.format in ("PNG","JPEG"),"Raster non conforme")
                        rgba=im.convert("RGBA")
                        item["gray_extrema"]=ImageStat.Stat(rgba.convert("L")).extrema[0]
                        item["nonzero_alpha_fraction"]=1-rgba.getchannel("A").histogram()[0]/(width*height)
                        require(item["nonzero_alpha_fraction"]>0 and item["gray_extrema"][0]!=item["gray_extrema"][1],
                                "Raster vide ou uniforme")
                    stem=window+"-"+layer.rsplit(".",1)[-1]
                    ext=".png" if fmt=="image/png" else ".jpg"
                    (a.output/(stem+ext)).write_bytes(data)
                    (a.output/(stem+(".pgw" if ext==".png" else ".jgw"))).write_text(
                        f"{PIXEL}\n0\n0\n{-PIXEL}\n{x0+PIXEL/2}\n{y1-PIXEL/2}\n")
                    (a.output/(stem+".prj")).write_text(t.target_crs.to_wkt(),encoding="utf-8")
                    item.update({"file":stem+ext,"response":meta,"status":"IMAGE_A_INSPECTER"})
                except Exception as exc:
                    item.update({"status":"ECHEC","error":str(exc)});failed=True
    except Exception as exc:
        report["wms_error"]=str(exc);failed=True
    try:
        raw,info=fetch(WFS,{"service":"WFS","version":"2.0.0","request":"GetCapabilities"})
        (a.output/"wfs_capabilities.xml").write_bytes(raw)
        root=ET.fromstring(raw)
        require(root.attrib.get("version")=="2.0.0","Version WFS")
        available=types(root)
        hydro=report["hydrographie"]
        hydro["capabilities"]=info
        hydro["layers"]=[]
        # Couche BDTOPO_V3 explicite, pas de sélection d'une couche homonyme.
        for target in ("troncon_hydrographique","cours_d_eau"):
            item={"target":target}
            hydro["layers"].append(item)
            try:
                name=select(available,target,"ign")
            except ValueError as exc:
                item.update({"status":"COUCHE_NON_IDENTIFIEE","error":str(exc)})
                continue
            defaults=available[name]["default"]
            require(len(defaults)==1,"CRS WFS non unique")
            crs=CRS.from_user_input(defaults[0])
            axes=[x.direction.lower() for x in crs.axis_info[:2]]
            item.update({"typename":name,"advertised_crs":available[name],"tiles":[]})
            for window,bbox in WINDOWS.items():
                xy=Transformer.from_crs(4326,crs,always_xy=True).transform_bounds(*bbox,densify_pts=21)
                tile={"window":window,"bbox_xy":xy}
                item["tiles"].append(tile)
                acquire_layer(WFS,"2.0.0",name,xy,axes,10000,a.output,window+"-"+target,tile)
            # Une même entité peut traverser plusieurs fenêtres. Le total de
            # réponses n'est pas le nombre d'objets distincts.
            unique={}
            for window in WINDOWS:
                ids=json.loads((a.output/(window+"-"+target+"_ids.json")).read_bytes())
                for fid,fp in ids.items():
                    require(fid not in unique or unique[fid]==fp,"Divergence entre fenêtres "+fid)
                    unique[fid]=fp
            item["feature_count"]=len(unique)
            item["tile_feature_count"]=sum(t["feature_count"] for t in item["tiles"])
            (a.output/(target+"_ids.json")).write_text(json.dumps(unique,sort_keys=True,indent=2)+"\n",encoding="utf-8")
        require(any(x.get("feature_count",0)>0 for x in hydro["layers"]),"Aucune donnée hydrographique")
    except Exception as exc:
        report["hydrographie"]["error"]=str(exc);failed=True
    report["status"]="ACQUISITION_PARTIELLE_A_REVOIR" if failed else "SOURCES_ACQUISES_A_INSPECTER"
    (a.output/"rapport_CA07_4A.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False),flush=True)
    if failed:raise SystemExit(1)

if __name__=="__main__":
    main()
