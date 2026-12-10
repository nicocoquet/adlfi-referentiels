#!/usr/bin/env python3
"""CA04.5H : rechercher les métadonnées locales des graphes de mosaïquage IGN.

Une absence de couche ou de polygone local est consignée comme non-résolution
documentaire. Les dates départementales restent distinctes des dates locales.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import xml.etree.ElementTree as ET
from pyproj import CRS, Transformer
from shapely.geometry import Polygon, box
from shapely.ops import transform, unary_union
from acquerir_ca04_clavieres_reperes import ROOT, fetch, local, types, feature_elements, feature_id

BASE="https://data.geopf.fr/wfs/ows"
PERIODS=("1950-1965","1965-1980")
DETAIL_BBOX=(995230,6433234,996130,6433994)
GENERAL_BBOX=(994630,6432176,996960,6434834)
DEPARTMENT_REFERENCES={
    "1950-1965":{"department":"05","year":1948,"document":"BD ORTHO Historique v1.0, octobre 2021, annexe C p.16","url":"https://data.geopf.fr/annexes/ressources/documentation/DC_BDORTHOHisto_1-0.pdf#page=16"},
    "1965-1980":{"department":"05","year":1971,"document":"Tableau des dates de prises de vue des photographies aériennes historiques 1965-1980, p.1","url":"https://data.geopf.fr/annexes/ressources/fiches/photographies-aeriennes-1965-1980/dates_des_prises_de_vues_aeriennes-1965-1980.pdf"}
}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def attributes(node):
    out={}
    for x in node:
        if len(x)==0 and x.text and x.text.strip() and not x.tag.startswith("{http://www.opengis.net/gml"):
            out.setdefault(local(x.tag),[]).append(x.text.strip())
    return out

def coverage(node,default_crs):
    # GML 3.2 Polygon / MultiSurface, anneaux linéaires posList.
    ns={"g":"http://www.opengis.net/gml/3.2"}
    declared={CRS.from_user_input(el.attrib["srsName"]).to_string()
              for el in node.iter() if "srsName" in el.attrib}
    require(len(declared)<=1,"CRS mixtes dans l'objet")
    crs=CRS.from_user_input(next(iter(declared),default_crs))
    axes=[a.direction.lower() for a in crs.axis_info[:2]]
    require(axes in (["east","north"],["north","east"]),"Axes non pris en charge")
    def ring(el):
        require(el is not None,"Anneau absent")
        coords=el.findall(".//g:posList",ns)
        require(len(coords)==1,"Encodage d'anneau non pris en charge")
        c=coords[0]
        require(c.attrib.get("srsDimension","2")=="2","Dimension non prise en charge")
        values=list(map(float,c.text.split()))
        require(len(values)>=8 and len(values)%2==0,"Anneau invalide")
        pts=list(zip(values[::2],values[1::2]))
        if axes==["north","east"]:pts=[(y,x) for x,y in pts]
        require(pts[0]==pts[-1],"Anneau non fermé")
        return pts
    polys=[Polygon(ring(p.find("g:exterior",ns)),
                  [ring(x) for x in p.findall("g:interior",ns)])
           for p in node.findall(".//g:Polygon",ns)]
    require(polys and all(p.is_valid and not p.is_empty for p in polys),"Polygones absents ou invalides")
    g=unary_union(polys)
    require(g.is_valid and not g.is_empty,"Union invalide")
    l93=transform(Transformer.from_crs(crs,2154,always_xy=True,allow_ballpark=False).transform,g)
    require(l93.is_valid and not l93.is_empty,"Projection invalide")
    result={"polygon_count":len(polys),"source_crs":crs.to_string(),"windows":{}}
    for key,bounds in (("general",GENERAL_BBOX),("detail",DETAIL_BBOX)):
        w=box(*bounds)
        area=l93.intersection(w).area
        result["windows"][key]={"window_area_m2":w.area,"intersection_m2":area,
                                "fraction":area/w.area,"covers":bool(l93.covers(w))}
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca04.clavieres.mosaiquage.v1",
        "status":"DIAGNOSTIC_DOCUMENTAIRE_NON_VALIDE",
        "acquired_at_utc":datetime.now(timezone.utc).isoformat(),
        "source":"IGN — BD ORTHO Historique / graphes de mosaïquage",
        "license":"Licence Ouverte 2.0","department_references":DEPARTMENT_REFERENCES,
        "general_bbox_lambert93":GENERAL_BBOX,"detail_bbox_lambert93":DETAIL_BBOX,
        "local_dates_certified":False,"qualified_gcps":0,"periods":[],
        "limits":["Les attributs sont transcrits sans interprétation automatique des dates.",
            "Intersection par BBOX puis géométrie Polygon GML si prise en charge. La couverture ne prouve pas l'attribution du cliché.",
            "Absence de graphe ou de réponse ne réfute pas les images effectivement acquises.",
            "Aucune date locale déduite des seules dates départementales."]}
    failed=False
    try:
        raw,info=fetch(BASE,{"SERVICE":"WFS","VERSION":"2.0.0","REQUEST":"GetCapabilities"})
        root=ET.fromstring(raw)
        require(root.attrib.get("version")=="2.0.0","Version WFS")
        available=types(root)
        report["capabilities"]=info
        report["available_ortho_graphs"]=[k for k in available if "ortho" in k.casefold() and "graphe" in k.casefold()]
        for period in PERIODS:
            rec={"period":period,"department_year":DEPARTMENT_REFERENCES[period]["year"],"local_date":None}
            report["periods"].append(rec)
            matches=[k for k in report["available_ortho_graphs"] if period in k]
            rec["candidate_layers"]=matches
            if not matches:
                rec["status"]="COUCHE_ABSENTE"
                continue
            rec["status"]="COUCHES_A_COMPARER" if len(matches)>1 else "COUCHE_UNIQUE_A_INTERPRETER"
            rec["layers"]=[]
            for index,name in enumerate(sorted(matches)):
                detail={"typename":name,"advertised_crs":available[name]}
                rec["layers"].append(detail)
                try:
                    defaults=available[name]["default"]
                    require(len(defaults)==1,"CRS par défaut non unique")
                    target=CRS.from_user_input(defaults[0])
                    xy=Transformer.from_crs(2154,target,always_xy=True).transform_bounds(*GENERAL_BBOX,densify_pts=21)
                    axes=[x.direction.lower() for x in target.axis_info[:2]]
                    if axes==["north","east"]:
                        ordered=(xy[1],xy[0],xy[3],xy[2])
                    elif axes==["east","north"]:
                        ordered=xy
                    else:raise ValueError("Ordre des axes non traité")
                    bbox=",".join(str(round(x,8)) for x in ordered)
                    data,meta=fetch(BASE,{"service":"WFS","version":"2.0.0","request":"GetFeature",
                        "typeNames":name,"bbox":bbox,"count":"1000"})
                    doc=ET.fromstring(data)
                    nodes=feature_elements(doc)
                    n=len(nodes)
                    matched=doc.attrib.get("numberMatched")
                    require(n<1000 and not doc.attrib.get("next") and (not matched or not matched.isdigit() or int(matched)==n),"Réponse potentiellement tronquée")
                    rows=[]
                    for node in nodes:
                        row={"id":feature_id(node),"attributes":attributes(node)}
                        try:
                            row["coverage"]=coverage(node,defaults[0])
                        except Exception as exc:
                            row["coverage_error"]=str(exc)
                        rows.append(row)
                    require(len({x["id"] for x in rows})==n,"Identifiants dupliqués")
                    fn="graphe_"+period+"_"+str(index)+".gml"
                    (a.output/fn).write_bytes(data)
                    detail.update({"response":meta,"file":fn,"feature_count":n,"numberMatched":matched,
                        "declared_srs":sorted({x.attrib["srsName"] for x in doc.iter() if "srsName" in x.attrib}),
                        "features":rows,"status":"ATTRIBUTS_A_INTERPRETER" if n else "AUCUN_OBJET_LOCAL"})
                except Exception as exc:
                    detail.update({"status":"ERREUR_ACQUISITION","error":str(exc)})
                    failed=True
    except Exception as exc:
        report["error"]=str(exc)
        failed=True
    report["status"]="ACQUISITION_PARTIELLE_A_REVOIR" if failed else "DIAGNOSTIC_DOCUMENTAIRE_EFFECTUE"
    (a.output/"rapport_CA04_5H_dates.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False),flush=True)
    if failed:raise SystemExit(1)

if __name__=="__main__":
    main()
