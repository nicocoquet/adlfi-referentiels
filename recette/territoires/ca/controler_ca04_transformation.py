#!/usr/bin/env python3
"""CA04.3B : audit de la transformation NTF -> RGF93 et contrôles indicatifs.

Aucune modification de frontière. Les comparateurs topographiques ne
constituent pas des points de contrôle géodésiques homologués.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pyproj
from pyproj import Transformer, Geod, datadir, network
from pyproj.transformer import TransformerGroup, AreaOfInterest
from shapely.geometry import LineString, Point
from preparer_ca04_calage import fit, ROOT, require, serial

GRID="fr_ign_gr3df97a.tif"
GRID_SHA="63a13d7a38f9e0fc1edcbff8fc2248cc4e1a80a8df5fe3b43a0c11a6393c5544"
DIR=Path(__file__).resolve().parent
GCP=DIR/"ca04-gcp-sainte-foy-CANDIDAT.json"
OBS=DIR/"ca04-controles-sainte-foy-CANDIDAT.json"

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grid",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir()
    report={"schema":"adlfi.recette.ca04.transformation.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"absolute_accuracy_certified":False}
    try:
        gcp=json.loads(GCP.read_bytes())
        obs=json.loads(OBS.read_bytes())
        require(gcp["raster_sha256"]==obs["raster_sha256"] and gcp["source_epsg"]==27562,"Sources incompatibles")
        require(a.grid.name==GRID and a.grid.is_file() and a.grid.stat().st_size>0,"Grille IGN absente")
        require(sha(a.grid)==GRID_SHA and a.grid.stat().st_size==99782,"Empreinte grille IGN divergente")
        network.set_network_enabled(False)
        datadir.append_data_dir(str(a.grid.resolve().parent))
        area=AreaOfInterest(6.84,45.62,7.01,45.72)
        group=TransformerGroup(27562,2154,always_xy=True,area_of_interest=area,allow_ballpark=False)
        candidates=[t for t in group.transformers if GRID in t.definition]
        require(group.best_available and len(candidates)==1,"Opération IGN explicite indisponible ou ambiguë")
        t=candidates[0]
        require(0<=t.accuracy<=2,"Précision déclarée inattendue")
        report["grid"]={"file":GRID,"sha256":sha(a.grid),"bytes":a.grid.stat().st_size,
                        "url":"https://cdn.proj.org/"+GRID,"status":"EMPREINTE_EPINGLEE"}
        report["operation"]={"description":t.description,"definition":t.definition,"accuracy_m":t.accuracy,
                             "pyproj":pyproj.__version__,"proj":pyproj.proj_version_str}
        f=fit(gcp["points"])
        M=np.array(f["matrix_pixel_to_source_m"]);b=np.array(f["offset_source_m"])
        def en(p):
            x,y=p
            return tuple(M@np.array([y,3000-x])+b)
        require(f["check"]["max_m"]<25,"Résidu quadrillage inattendu")
        # No recalibration using the external observations.
        geographic=Transformer.from_crs(2154,4171,always_xy=True,allow_ballpark=False)
        geod=Geod(ellps="GRS80")
        outputs=[]
        for row in obs["observations"]:
            native=en(row["xy_rot"])
            lm=t.transform(*native,errcheck=True)
            lonlat=geographic.transform(*lm,errcheck=True)
            require(all(math.isfinite(x) for x in (*lm,*lonlat)),"Transformation non finie")
            require(6.8<lonlat[0]<7.05 and 45.6<lonlat[1]<45.8,"Localisation")
            delta=geod.inv(*lonlat,*row["reference_lonlat"])[2]
            outputs.append({"id":row["id"],"ntf_m":native,"lambert93_m":lm,
                            "rgf93_lonlat":lonlat,"reference_lonlat":row["reference_lonlat"],
                            "distance_indicative_m":delta,"comparison":row["comparison"]})
        line=obs["local_line"]
        summit=next(x for x in obs["observations"] if x["id"]==line["summit_observation"])
        native_dist=Point(en(summit["xy_rot"])).distance(LineString([en(p) for p in line["xy_rot"]]))
        modern_dist=Point(t.transform(*en(summit["xy_rot"]),errcheck=True)).distance(
            LineString([t.transform(*en(p),errcheck=True) for p in line["xy_rot"]]))
        # Compare round-trip only; this checks implementation, not historical accuracy.
        errors=[]
        for p in gcp["points"]:
            e,n=p["easting_m"],p["northing_m"]
            xy=t.transform(e,n,errcheck=True)
            back=t.transform(*xy,direction=pyproj.enums.TransformDirection.INVERSE,errcheck=True)
            errors.append(math.hypot(back[0]-e,back[1]-n))
        require(max(errors)<0.05,"Retour inverse incohérent")
        report.update({"gcp_sha256":sha(GCP),"observations_sha256":sha(OBS),"affine_check":f["check"],
                       "external_observations":outputs,"roundtrip_max_m":max(errors),
                       "local_line":{"distance_ntf_m":native_dist,"distance_lambert93_m":modern_dist,
                                     "legal_offset_m":line["legal_offset_m"],
                                     "status":"DIAGNOSTIC_DE_LECTURE_NON_VALIDE"},
                       "limits":obs["limits"]+["Précision déclarée de l'opération PROJ distincte de l'exactitude de la carte.",
                           "Les coordonnées WGS84 des comparateurs sont confrontées à RGF93 à titre indicatif.",
                           "Pas de seuil d'acceptation géodésique ni de géométrie frontalière produite."]})
        report["status"]="TRANSFORMATION_GRID_CONTROLEE_NON_PUBLIABLE"
        print(json.dumps(report,ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA04_3B.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
