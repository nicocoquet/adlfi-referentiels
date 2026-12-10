#!/usr/bin/env python3
"""CA04.4B : diagnostic de raccord en Lambert III, sans assemblage."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
from shapely.geometry import Polygon, LineString
from preparer_ca04_calage import ROOT, require, serial, fit

DIR=Path(__file__).resolve().parent
GCP=DIR/"ca04-gcp-mont-cenis-CANDIDAT.json"
OBS=DIR/"ca04-raccords-mont-cenis-CANDIDAT.json"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--calages",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    gcp=json.loads(GCP.read_bytes())
    obs=json.loads(OBS.read_bytes())
    verified=json.loads(a.calages.read_bytes())
    require(verified["status"]=="TROIS_CALAGES_CANDIDATS_REJOUES_NON_PUBLIABLES","Calages non rejoués")
    require(verified["gcp_sha256"]==hashlib.sha256(GCP.read_bytes()).hexdigest(),"GCP différents")
    require(verified["pdf_sha256"]==obs["pdf_sha256"]==gcp["pdf_sha256"] and obs["source_epsg"]==gcp["source_epsg"]==27563,"Sources")
    matrices={}
    for s in gcp["sheets"]:
        page=s["page_1based"]
        f=fit(s["points"])
        prior=next(x for x in verified["sheets"] if x["page_1based"]==page)
        require(f==prior["affine"] and s["raster_sha256"]==prior["raster_sha256"],"Calage divergent")
        matrices[page]=(np.array(f["matrix_pixel_to_source_m"]),np.array(f["offset_source_m"]))
    def coords(page,pts):
        m,b=matrices[page]
        require(all(0<=x<3000 and 0<=y<2100 for x,y in pts),"Pixel hors raster")
        return [tuple(m@np.array([y,3000-x])+b) for x,y in pts]
    polys={x["page"]:Polygon(coords(x["page"],x["xy_rot"])) for x in obs["footprints"]}
    require(set(polys)=={13,15,17} and all(g.is_valid and g.area>0 for g in polys.values()),"Emprises")
    overlap={}
    for i,j in itertools.combinations(sorted(polys),2):
        k=f"{i}-{j}"
        area=polys[i].intersection(polys[j]).area/1e6
        require(abs(area-obs["local_results"]["footprint_overlap_km2"][k])<1e-6,"Parité surface")
        overlap[k]={"area_km2":area,"distance_m":polys[i].distance(polys[j])}
    measurements={}
    for s in obs["segments"]:
        l,k=[LineString(coords(p,pts)) for p,pts in zip(s["pages"],s["xy_rot"])]
        require(l.is_simple and k.is_simple and l.is_valid and k.is_valid,"Ligne")
        axis={"easting":0,"northing":1}[s["axis"]]
        lo=max(l.bounds[axis],k.bounds[axis])
        hi=min(l.bounds[axis+2],k.bounds[axis+2])
        require(hi>lo,"Plage commune absente")
        measures=[]
        for fraction in (0.2,0.5,0.8):
            v=lo+fraction*(hi-lo)
            tr=LineString([(v,300000),(v,350000)]) if axis==0 else LineString([(940000,v),(990000,v)])
            x,y=l.intersection(tr),k.intersection(tr)
            require(x.geom_type==y.geom_type=="Point" and not x.is_empty and not y.is_empty,"Intersections non uniques")
            measures.append({"fraction":fraction,"axis_coordinate_m":v,"distance_m":x.distance(y)})
        require(all(abs(x["distance_m"]-y)<0.02 for x,y in zip(measures,obs["local_results"]["transects_m"][s["id"]])),"Parité transects")
        measurements[s["id"]]={"axis":s["axis"],"pages":s["pages"],"common_range_m":[lo,hi],"transects":measures}
    report={"schema":"adlfi.recette.ca04.raccords.v1","status":"DIAGNOSTIC_NON_VALIDE_NON_PUBLIABLE",
            "source_epsg":27563,"historical_boundary_certified":False,"absolute_accuracy_certified":False,
            "gcp_sha256":hashlib.sha256(GCP.read_bytes()).hexdigest(),"observations_sha256":hashlib.sha256(OBS.read_bytes()).hexdigest(),
            "calages_report_sha256":hashlib.sha256(a.calages.read_bytes()).hexdigest(),
            "footprints":{str(p):{"area_km2":g.area/1e6,"bounds":g.bounds} for p,g in polys.items()},
            "overlap":overlap,"measurements":measurements,"limits":obs["limits"],
            "assemblage_effectue":False,"masques_produits":0}
    (a.output/"rapport_CA04_4B.json").write_bytes(serial(report))
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
