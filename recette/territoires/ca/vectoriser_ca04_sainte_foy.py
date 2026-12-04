#!/usr/bin/env python3
"""CA04.3C : transformer les trois lignes ouvertes, sans produire de masque.

L'interruption au col est conservée. Aucun snapping, buffer, polygonize,
réparation ou fermeture automatique. GeoJSON WGS84 dérivé de Lambert-93.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from pyproj import Transformer, datadir, network
from pyproj.transformer import TransformerGroup, AreaOfInterest
from shapely.geometry import LineString, Point, mapping, shape
from preparer_ca04_calage import ROOT, require, serial, fit
from controler_ca04_transformation import GRID, GRID_SHA, GCP, sha

TRACE=Path(__file__).with_name("ca04-traces-sainte-foy-CANDIDAT.json")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--grid",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(a.grid.name==GRID and sha(a.grid)==GRID_SHA and a.grid.stat().st_size==99782,"Grille IGN")
    a.output.mkdir(parents=True)
    data=json.loads(TRACE.read_bytes());gcp=json.loads(GCP.read_bytes())
    for k in ("pdf_sha256","raster_sha256","page_1based"):
        require(data[k]==gcp[k],"Sources incompatibles "+k)
    require(gcp["source_epsg"]==27562 and data["dimensions_rotated"]==[3000,2100],"CRS/raster")
    require([len(x["xy_rot"]) for x in data["lines"]]==[73,26,24],"Effectifs")
    f=fit(gcp["points"]);require(f["check"]["max_m"]<25,"Résidu")
    m=np.array(f["matrix_pixel_to_source_m"]);b=np.array(f["offset_source_m"])
    network.set_network_enabled(False);datadir.append_data_dir(str(a.grid.resolve().parent))
    group=TransformerGroup(27562,2154,always_xy=True,area_of_interest=AreaOfInterest(6.84,45.62,7.01,45.72),allow_ballpark=False)
    candidates=[t for t in group.transformers if GRID in t.definition]
    require(group.best_available and len(candidates)==1,"Opération IGN")
    t=candidates[0];require(t.accuracy==1,"Précision déclarée")
    wgs=Transformer.from_crs(2154,4326,always_xy=True,allow_ballpark=False)
    def native(p):
        x,y=p;require(0<=x<3000 and 0<=y<2100,"Pixel hors raster")
        return tuple(m@np.array([y,3000-x])+b)
    provenance={"status":"NON_VALIDE_NON_PUBLIABLE","historical_boundary_certified":False,
                "source_trace_sha256":sha(TRACE),"gcp_sha256":sha(GCP),"grid_sha256":GRID_SHA,
                "pdf_sha256":data["pdf_sha256"],"raster_sha256":data["raster_sha256"],
                "source_crs":27562,"metric_crs":2154,"geojson_crs":"OGC:CRS84",
                "operation_ntf_rgf93":t.definition,"operation_accuracy_m":t.accuracy,
                "operation_rgf93_wgs84":wgs.definition,"operation_rgf93_wgs84_accuracy_m":wgs.accuracy,
                "limitations":data["limits"]}
    features=[];geoms=[];native_geoms=[];metrics=[]
    for row in data["lines"]:
        ng=LineString([native(p) for p in row["xy_rot"]]);require(ng.is_simple and ng.is_valid,"Ligne NTF")
        g=LineString([t.transform(*pt,errcheck=True) for pt in ng.coords])
        require(g.is_simple and g.is_valid and not g.is_empty,"Ligne Lambert93")
        geo=LineString([wgs.transform(*pt,errcheck=True) for pt in g.coords])
        require(geo.is_simple and geo.is_valid and all(6.8<x<7.05 and 45.6<y<45.8 for x,y in geo.coords),"Ligne géographique")
        geoms.append(g);native_geoms.append(ng)
        metrics.append({"id":row["id"],"vertices":len(row["xy_rot"]),"length_ntf_m":ng.length,"length_lambert93_m":g.length})
        features.append({"type":"Feature","id":row["id"],"properties":{"interpretation":row["interpretation"],
            "geometry_status":"RELEVE_MANUEL_CANDIDAT_NON_VALIDE","historical_boundary_certified":False},
            "geometry":mapping(geo)})
    new,nw,se=geoms
    require(new.coords[0]==nw.coords[0] and new.coords[-1]==se.coords[-1],"Raccords candidats")
    require(new.intersection(nw).equals(Point(new.coords[0])) and
            new.intersection(se).equals(Point(new.coords[-1])) and nw.disjoint(se),"Intersections imprévues")
    require(data["gap"]["from"]==data["lines"][1]["xy_rot"][-1] and data["gap"]["to"]==data["lines"][2]["xy_rot"][0],"Interruption")
    gap=Point(nw.coords[-1]).distance(Point(se.coords[0]));require(gap>0,"Interruption effacée")
    summit=Point(t.transform(*native([1109,978]),errcheck=True))
    report={"schema":"adlfi.recette.ca04.traces.v1","status":"LIGNES_OUVERTES_CANDIDATES_NON_PUBLIABLES",
            "provenance":provenance,"metrics":metrics,"gap_lambert93_m":gap,
            "gap_ntf_m":Point(native_geoms[1].coords[-1]).distance(Point(native_geoms[2].coords[0])),
            "belvedere_distance_full_line_lambert93_m":summit.distance(new),"legal_offset_m":120,
            "common_endpoints_manually_chosen":True,"polygons_generated":0}
    raw=serial({"type":"FeatureCollection","provenance":provenance,"features":features})
    require(all(shape(x["geometry"]).geom_type=="LineString" for x in json.loads(raw)["features"]),"Lignes exclusivement")
    (a.output/"CA04_3C_traces_ouvertes_NON_VALIDE.geojson").write_bytes(raw)
    report["product_sha256"]=hashlib.sha256(raw).hexdigest()
    (a.output/"rapport_CA04_3C.json").write_bytes(serial(report))
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
