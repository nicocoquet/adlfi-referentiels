#!/usr/bin/env python3
"""CA04.5F : inventaire des candidats orographiques des extraits CA04.5E.

Conversion des géométries ponctuelles explicites, sans création de point
représentatif, sans appariement à la carte ancienne ni calage.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET
from pyproj import CRS, Transformer
from acquerir_ca04_clavieres_reperes import ROOT, feature_elements, feature_id, local

SOURCES={
    "piemonte_oro":{"target":"PT_QUO","expected_epsg":32632,
        "attribution":"Regione Piemonte — BDTRE, Orografia / PT_QUO",
        "service_license":"CC BY 4.0",
        "license_url":"https://creativecommons.org/licenses/by/4.0/",
        "metadata_url":"https://www.geoportale.piemonte.it/geonetwork/geonetwork/api/records/r_piemon:ed6c5f06-6394-4e03-a99f-bac3b11769b1",
        "dataset_metadata_url":"https://www.geoportale.piemonte.it/geonetwork/geonetwork/api/records/r_piemon:a065515f-90b1-4f93-aa0f-05087d40618f",
        "license_reserve":"Notice PT_QUO : conditions d'utilisation inconnues ; licence du service CC BY 4.0. Clarifier avant publication des données."},
    "ign":{"target":"detail_orographique","expected_epsg":4326,
        "attribution":"IGN — BD TOPO V3",
        "service_license":"Licence Ouverte 2.0",
        "license_url":"https://www.etalab.gouv.fr/licence-ouverte-open-licence/",
        "metadata_url":"https://www.data.gouv.fr/datasets/bd-topo-r",
        "license_reserve":"Attribution et date d'acquisition à conserver."}
}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def point(node,default_crs,version):
    # No centroid or representative point for non-point geometries.
    points=[]
    def walk(el,crs):
        crs=el.attrib.get("srsName",crs)
        if el.tag.startswith("{http://www.opengis.net/gml") and local(el.tag)=="Point":
            points.append((el,crs))
        for child in el:walk(child,crs)
    walk(node,default_crs)
    require(len(points)==1,"Géométrie ponctuelle unique non identifiée")
    p,crs=points[0]
    require(bool(crs),"CRS absent")
    coords=[x for x in p.iter() if local(x.tag) in ("pos","coordinates","coord")]
    require(len(coords)==1,"Encodage de coordonnées non unique")
    c=coords[0]
    kind=local(c.tag)
    if kind=="pos":
        values=[float(v) for v in (c.text or "").split()]
    elif kind=="coordinates":
        decimal=c.attrib.get("decimal",".")
        cs=c.attrib.get("cs",",")
        ts=c.attrib.get("ts"," ")
        tuples=(c.text or "").strip().split(ts)
        require(len(tuples)==1,"Plusieurs tuples dans le Point")
        values=[float(v.replace(decimal,".")) for v in tuples[0].split(cs)]
    else:
        values=[float(x.text) for x in c if local(x.tag) in ("X","Y","Z")]
    require(len(values) in (2,3) and all(math.isfinite(v) for v in values),"Coordonnées non finies ou dimension invalide")
    crs=CRS.from_user_input(crs)
    axes=[x.direction.lower() for x in crs.axis_info[:2]]
    if version=="1.0.0" or axes==["east","north"]:
        xy=values[:2]
    elif axes==["north","east"]:
        xy=values[1::-1]
    else:raise ValueError("Ordre des axes non pris en charge "+str(axes))
    return crs,xy,values

def scalar_attributes(node):
    # Conserver uniquement les valeurs scalaires du producteur, hors géométrie.
    result={}
    for x in node:
        if len(x)==0 and x.text and x.text.strip() and not x.tag.startswith("{http://www.opengis.net/gml"):
            key=local(x.tag)
            result.setdefault(key,[]).append(x.text.strip())
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    raw=(a.input/"rapport_CA04_5E.json").read_bytes()
    source=json.loads(raw)
    require(source["status"]=="EXTRAITS_ACQUIS_A_QUALIFIER","Acquisition incomplète")
    rows=[];excluded=[];summaries=[]
    for service_id,spec in SOURCES.items():
        service=next(s for s in source["services"] if s["service"]==service_id)
        layer=next(l for l in service["layers"] if l["target"]==spec["target"])
        require(layer["status"]=="EXTRAIT_A_CONTROLER","Couche incomplète")
        manifest=json.loads((a.input/(service_id+"_"+spec["target"]+"_ids.json")).read_bytes())
        seen=set();included=0;skipped=0
        for request in layer["requests"]:
            if request["status"]!="FEUILLE_NON_SATUREE":continue
            f=a.input/request["file"]
            require(f.parent==a.input,"Chemin inattendu")
            data=f.read_bytes()
            require(sha(data)==request["response"]["sha256"],"Empreinte GML")
            nodes=feature_elements(ET.fromstring(data))
            require(len(nodes)==request["feature_count"],"Nombre d'objets")
            for node in nodes:
                fid=feature_id(node)
                canonical=ET.canonicalize(ET.tostring(node,encoding="unicode"),strip_text=True)
                require(sha(canonical.encode("utf-8"))==manifest[fid],"Objet divergent du manifeste")
                if fid in seen:continue
                seen.add(fid)
                attributes=scalar_attributes(node)
                try:
                    crs,xy,original=point(node,layer["default_crs"],service["version"])
                    require(crs.to_epsg()==spec["expected_epsg"],"CRS inattendu")
                    xmin,ymin,xmax,ymax=layer["bbox_xy"]
                    require(xmin<=xy[0]<=xmax and ymin<=xy[1]<=ymax,"Point hors fenêtre de requête")
                    lonlat=Transformer.from_crs(crs,4326,always_xy=True,allow_ballpark=False).transform(*xy,errcheck=True)
                    lm=Transformer.from_crs(crs,2154,always_xy=True,allow_ballpark=False).transform(*xy,errcheck=True)
                    require(all(math.isfinite(v) for v in (*lonlat,*lm)),"Transformation non finie")
                    require(6.70<lonlat[0]<6.79 and 44.90<lonlat[1]<44.98,"Localisation incompatible")
                    rows.append({"source":service_id,"id":fid,"typename":layer["typename"],
                        "gml_sha256":request["response"]["sha256"],"object_sha256":manifest[fid],
                        "source_epsg":crs.to_epsg(),"source_coordinates_original":original,
                        "source_xy":xy,"lonlat":lonlat,"lambert93_xy":lm,
                        "attributes":attributes,"historical_homology":"NON_ETABLIE"})
                    included+=1
                except ValueError as exc:
                    excluded.append({"source":service_id,"id":fid,"reason":str(exc),"attributes":attributes})
                    skipped+=1
        require(seen==set(manifest) and len(seen)==layer["feature_count"],"Parité du manifeste")
        summaries.append({"source":service_id,"feature_count":len(seen),"point_count":included,"excluded_count":skipped})
    rows.sort(key=lambda x:(x["source"],x["id"]))
    excluded.sort(key=lambda x:(x["source"],x["id"]))
    report={"schema":"adlfi.recette.ca04.clavieres.orographie.v1",
        "status":"INVENTAIRE_CANDIDAT_NON_VALIDE_NON_PUBLIABLE",
        "acquisition_report_sha256":sha(raw),"acquired_at_utc":source["acquired_at_utc"],
        "sources":SOURCES,"summaries":summaries,"points":rows,"excluded":excluded,
        "qualified_gcps":0,"georeferencing":None,"masks_generated":0,
        "limits":["Sources vivantes, nouvel extrait à comparer aux effectifs précédents.",
            "Seuls points explicites, pas de centroïdes ni de rapprochement automatique entre producteurs.",
            "Attributs scalaires conservés sans interprétation de leur sémantique ou unité.",
            "Coordonnées contemporaines : aucun point homologue historique validé.",
            "Inventaire de recette, pas de diffusion dans docs/."]}
    (a.output/"inventaire_CA04_5F.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"summaries":summaries,
        "points":[{"source":x["source"],"id":x["id"],"lonlat":x["lonlat"],"attributes":x["attributes"]} for x in rows],
        "excluded":excluded},ensure_ascii=False,allow_nan=False),flush=True)

if __name__=="__main__":
    main()
