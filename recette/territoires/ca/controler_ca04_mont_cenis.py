#!/usr/bin/env python3
"""CA04.4A : rejouer trois calages affines indépendants du Mont-Cenis.

Les GCP sont des mesures candidates du quadrillage imprimé. Aucun raccord,
mosaïquage, polygone ou masque de souveraineté n'est construit.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import fitz
import numpy as np
from pyproj import CRS, Transformer, datadir, network
from pyproj.transformer import AreaOfInterest, TransformerGroup
from preparer_ca04_calage import ROOT, require, serial, fit
from controler_ca04_transformation import GRID, GRID_SHA, sha

INPUT=Path(__file__).with_name("ca04-gcp-mont-cenis-CANDIDAT.json")
EXPECTED={13:(9.5058,16.0926,23.6041),15:(3.0452,12.1463,17.2803),
          17:(6.8471,14.5724,25.8808)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True,type=Path)
    p.add_argument("--grid",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca04.calages-mont-cenis.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"absolute_accuracy_certified":False,"sheets":[]}
    try:
        gcp=json.loads(INPUT.read_bytes())
        require(sha(a.pdf)==gcp["pdf_sha256"] and a.pdf.stat().st_size==10436579,"PDF")
        require(a.grid.name==GRID and sha(a.grid)==GRID_SHA and a.grid.stat().st_size==99782,"Grille IGN")
        require(gcp["source_epsg"]==27563 and gcp["dpi"]==300 and gcp["dimensions"]==[2100,3000],"Référentiel/raster")
        require([s["page_1based"] for s in gcp["sheets"]]==[13,15,17],"Pagination")
        network.set_network_enabled(False);datadir.append_data_dir(str(a.grid.resolve().parent))
        group=TransformerGroup(27563,2154,always_xy=True,
            area_of_interest=AreaOfInterest(6.78,45.05,7.25,45.35),allow_ballpark=False)
        candidates=[t for t in group.transformers if GRID in t.definition]
        require(group.best_available and len(candidates)==1,"Opération IGN explicite")
        transform=candidates[0];require(transform.accuracy==1,"Précision déclarée")
        geo=Transformer.from_crs(2154,4171,always_xy=True,allow_ballpark=False)
        report.update({"source_epsg":27563,"destination_epsg":2154,"pdf_sha256":gcp["pdf_sha256"],
            "grid_sha256":GRID_SHA,"gcp_sha256":sha(INPUT),"renderer":fitz.VersionBind,
            "source_wkt":CRS.from_epsg(27563).to_wkt(),
            "operation":{"definition":transform.definition,"description":transform.description,
                "accuracy_m":transform.accuracy},
            "limits":gcp["limits"]+["Tolérance 0,02 m sur la parité avec le calcul local ; pas seuil de précision historique.",
                "Points de contrôle réservés à l'ajustement affine, non indépendants du procédé de relevé.",
                "Le contrôle de localisation en RGF93 n'est pas une validation externe."]})
        with fitz.open(a.pdf) as pdf:
            require(len(pdf)==56,"56 pages")
            for sheet in gcp["sheets"]:
                page_no=sheet["page_1based"];page=pdf[page_no-1]
                pix=page.get_pixmap(dpi=300,colorspace=fitz.csGRAY,alpha=False)
                raw=pix.tobytes("png")
                require([pix.width,pix.height]==[2100,3000] and page.rotation==0,"Dimensions/rotation")
                require(hashlib.sha256(raw).hexdigest()==sheet["raster_sha256"],"Empreinte raster "+str(page_no))
                points=sheet["points"]
                require(len(points)==12 and sum(q["role"]=="fit" for q in points)==6,"Six points fit et six check")
                require(all(0<=q["x_px"]<pix.width and 0<=q["y_px"]<pix.height and
                            q["easting_m"]%1000==0 and q["northing_m"]%1000==0 for q in points),"GCP")
                f=fit(points)
                expected=EXPECTED[page_no]
                got=(f["fit"]["rmse_m"],f["check"]["rmse_m"],f["check"]["max_m"])
                require(all(abs(x-y)<0.02 for x,y in zip(got,expected)),"Parité calcul local")
                m=np.array(f["matrix_pixel_to_source_m"]);b=np.array(f["offset_source_m"])
                transformed=[]
                for q in points:
                    en=m@np.array([q["x_px"],q["y_px"]])+b
                    lm=transform.transform(*en,errcheck=True);lonlat=geo.transform(*lm,errcheck=True)
                    require(all(math.isfinite(x) for x in (*lm,*lonlat)),"Coordonnées non finies")
                    require(6.7<lonlat[0]<7.3 and 45.0<lonlat[1]<45.4,"Localisation incompatible")
                    transformed.append({"id":q["id"],"role":q["role"],"lambert93_m":lm,"rgf93_lonlat":lonlat})
                report["sheets"].append({"sheet":sheet["sheet"],"page_1based":page_no,
                    "raster_sha256":sheet["raster_sha256"],"affine":f,"transformed":transformed})
        report["status"]="TROIS_CALAGES_CANDIDATS_REJOUES_NON_PUBLIABLES"
        print(json.dumps({"status":report["status"],"sheets":[{"sheet":s["sheet"],"page":s["page_1based"],
            "fit":s["affine"]["fit"],"check":s["affine"]["check"]} for s in report["sheets"]]},ensure_ascii=False),flush=True)
    except Exception as exc:
        report["error"]=str(exc);raise
    finally:
        (a.output/"rapport_CA04_4A.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
