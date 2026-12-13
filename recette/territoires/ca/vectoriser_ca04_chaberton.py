#!/usr/bin/env python3
"""CA04.5B : polygonisation expérimentale de deux tracés candidats.

Le polygone représente la lecture graphique du traité, pas une limite
juridique ni un masque à soustraire au fond actuel. Aucun snapping,
simplification, réparation ni raccord au fond IGN.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from pyproj import Transformer, datadir, network
from pyproj.transformer import TransformerGroup, AreaOfInterest
from shapely.geometry import LineString, MultiPoint, Polygon, mapping
from shapely.geometry.polygon import orient
from preparer_ca04_calage import ROOT, require, serial, fit
from controler_ca04_transformation import GRID, GRID_SHA, sha

DIR=Path(__file__).resolve().parent
GCP=DIR/"ca04-gcp-chaberton-CANDIDAT.json"
TRACE=DIR/"ca04-traces-chaberton-CANDIDAT.json"

def polygonize(lines):
    new,old=lines
    require(all(g.is_simple and g.is_valid and not g.is_empty for g in lines),"Lignes invalides")
    require(new.coords[0]==old.coords[0] and new.coords[-1]==old.coords[-1],"Raccords distincts")
    endpoints=MultiPoint([new.coords[0],new.coords[-1]])
    require(new.intersection(old).equals(endpoints),"Intersection autre que les deux raccords")
    p=Polygon(list(new.coords)+list(old.coords)[::-1][1:])
    require(p.is_valid and not p.is_empty and p.area>0 and not p.interiors,"Polygone invalide")
    require(p.boundary.equals(new.union(old)),"Bord différent des deux lignes")
    return orient(p,sign=1.0)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grid",type=Path,required=True)
    parser.add_argument("--calage",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    require(a.grid.name==GRID and sha(a.grid)==GRID_SHA and a.grid.stat().st_size==99782,"Grille IGN")
    gcp=json.loads(GCP.read_bytes())
    obs=json.loads(TRACE.read_bytes())
    report_a=json.loads(a.calage.read_bytes())
    require(report_a["status"]=="CALAGE_CHABERTON_CANDIDAT_REJOUE_NON_PUBLIABLE"
        and report_a["gcp_sha256"]==sha(GCP) and report_a["grid_sha256"]==GRID_SHA,"Rapport calage incompatible")
    s=gcp["sheets"][0]
    require(gcp["pdf_sha256"]==obs["pdf_sha256"]==report_a["pdf_sha256"] and
        s["raster_sha256"]==obs["raster_sha256"] and s["page_1based"]==obs["page_1based"]==27 and
        gcp["source_epsg"]==obs["source_epsg"]==27563,"Sources incompatibles")
    require([len(l["xy_rot"]) for l in obs["lines"]]==[93,74],"Nombre de sommets")
    f=fit(s["points"])
    require(f==report_a["sheets"][0]["affine"],"Affines divergentes")
    m=np.array(f["matrix_pixel_to_source_m"]);b=np.array(f["offset_source_m"])
    def native(pt):
        x,y=pt
        require(0<=x<3000 and 0<=y<2100,"Pixel hors raster")
        return tuple(m@np.array([y,3000-x])+b)
    native_lines=[LineString([native(p) for p in l["xy_rot"]]) for l in obs["lines"]]
    native_polygon=polygonize(native_lines)
    expected=obs["local_diagnostic"]
    require(abs(native_polygon.area-expected["area_ntf_m2"])<0.1 and
        abs(native_lines[0].length-expected["length_new_ntf_m"])<0.01 and
        abs(native_lines[1].length-expected["length_old_ntf_m"])<0.01,"Parité calcul local")
    network.set_network_enabled(False);datadir.append_data_dir(str(a.grid.resolve().parent))
    group=TransformerGroup(27563,2154,always_xy=True,area_of_interest=AreaOfInterest(6.65,44.88,6.85,45.03),allow_ballpark=False)
    candidates=[t for t in group.transformers if GRID in t.definition]
    require(group.best_available and len(candidates)==1 and candidates[0].accuracy==1,"Opération IGN")
    t=candidates[0]
    require(t.definition==report_a["operation"]["definition"],"Opération divergente")
    metric_lines=[LineString([t.transform(*pt,errcheck=True) for pt in l.coords]) for l in native_lines]
    metric_polygon=polygonize(metric_lines)
    wgs=Transformer.from_crs(2154,4326,always_xy=True,allow_ballpark=False)
    geo_lines=[LineString([wgs.transform(*pt,errcheck=True) for pt in l.coords]) for l in metric_lines]
    require(all(6.65<x<6.85 and 44.88<y<45.03 for l in geo_lines for x,y in l.coords),"Localisation")
    geo_polygon=polygonize(geo_lines)
    provenance={"status":"EXPERIMENTAL_NON_VALIDE_NON_PUBLIABLE",
        "historical_boundary_certified":False,"absolute_accuracy_certified":False,
        "pdf_sha256":obs["pdf_sha256"],"raster_sha256":obs["raster_sha256"],"gcp_sha256":sha(GCP),
        "traces_sha256":sha(TRACE),"calage_sha256":sha(a.calage),"grid_sha256":GRID_SHA,
        "source_epsg":27563,"metric_epsg":2154,"geojson_crs":"OGC:CRS84",
        "operation":t.definition,"operation_accuracy_m":t.accuracy,"operation_wgs84":wgs.definition,
        "limits":obs["limits"]}
    features=[{"type":"Feature","id":l["id"],"properties":{"status":provenance["status"],
        "interpretation":l["interpretation"]},"geometry":mapping(g)} for l,g in zip(obs["lines"],geo_lines)]
    features.append({"type":"Feature","id":"FRIT47-S04-POLYGONE-CANDIDAT","properties":{"status":provenance["status"],
        "interpretation":"polygone graphique du traité, non validé, non intégrable","area_lambert93_m2":metric_polygon.area},
        "geometry":mapping(geo_polygon)})
    raw=serial({"type":"FeatureCollection","provenance":provenance,"features":features})
    (a.output/"CA04_5B_traces_polygone_NON_VALIDE.geojson").write_bytes(raw)
    report={"schema":"adlfi.recette.ca04.polygone-chaberton.v1","status":provenance["status"],
        "provenance":provenance,"area_ntf_m2":native_polygon.area,"area_lambert93_m2":metric_polygon.area,
        "lengths_ntf_m":[l.length for l in native_lines],"lengths_lambert93_m":[l.length for l in metric_lines],
        "polygons_generated":1,"mask_integration_authorized":False,"border_equals_lines":True,
        "common_endpoints_manually_chosen":True,"product_sha256":hashlib.sha256(raw).hexdigest()}
    (a.output/"rapport_CA04_5B.json").write_bytes(serial(report))
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
