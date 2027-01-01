#!/usr/bin/env python3
"""CA04.4C : comparer une portion lisible du trait méridional sur les rasters.

Diagnostic local en NTF Lambert III. Ne recale aucune feuille, ne construit
aucune ligne de raccord ni masque. La fenêtre est choisie après inspection
des images ; les résultats ne constituent pas une validation externe.
"""
import argparse
import hashlib
import json
from pathlib import Path
import cv2
import fitz
import numpy as np
from preparer_ca04_calage import ROOT, require, serial, fit

DIR=Path(__file__).resolve().parent
GCP=DIR/"ca04-gcp-mont-cenis-CANDIDAT.json"
OBS=DIR/"ca04-raccords-mont-cenis-CANDIDAT.json"
NORTHINGS=[330210,330220,330230,330240,330250,330260]
EXPECTED=[7.0,19.5,13.3,13.0,9.2,8.3]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def sample(im,m,b,northing,threshold):
    east=np.arange(962770,962901,dtype=float)
    north=np.arange(northing-3,northing+4,dtype=float)
    x,y=np.meshgrid(east,north)
    px=np.linalg.inv(m)@np.stack([x.ravel()-b[0],y.ravel()-b[1]])
    gray=cv2.remap(im,(px[0].reshape(x.shape)-.5).astype("float32"),
        (px[1].reshape(x.shape)-.5).astype("float32"),cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,borderValue=255).mean(axis=0)
    idx=np.flatnonzero(gray<threshold)
    runs=[rr for rr in np.split(idx,np.where(np.diff(idx)>1)[0]+1) if len(rr)]
    require(bool(runs),"Aucun trait détecté")
    ordered=sorted(runs,key=len,reverse=True)
    require(len(ordered[0])>=20 and (len(ordered)==1 or len(ordered[0])>len(ordered[1])),
            "Trait sombre dominant ambigu")
    rr=ordered[0]
    require(rr[0]>0 and rr[-1]<len(east)-1,"Trait tronqué par la fenêtre")
    center=float(np.average(east[rr],weights=255-gray[rr]))
    return {"center_e_m":center,"interval_e_m":[float(east[rr[0]]),float(east[rr[-1]])],
            "samples_count":len(rr),"other_runs_count":len(ordered)-1}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True,type=Path)
    p.add_argument("--calages",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    gcp=json.loads(GCP.read_bytes())
    obs=json.loads(OBS.read_bytes())
    cal=json.loads(a.calages.read_bytes())
    require(cal["status"]=="TROIS_CALAGES_CANDIDATS_REJOUES_NON_PUBLIABLES"
        and cal["gcp_sha256"]==sha(GCP),"Calages incompatibles")
    require(sha(a.pdf)==cal["pdf_sha256"]==obs["pdf_sha256"]==gcp["pdf_sha256"],"PDF")
    require(gcp["source_epsg"]==27563,"CRS")
    im_data={}
    with fitz.open(a.pdf) as pdf:
        for page in (13,17):
            s=next(s for s in gcp["sheets"] if s["page_1based"]==page)
            f=fit(s["points"])
            prior=next(s for s in cal["sheets"] if s["page_1based"]==page)
            require(f==prior["affine"],"Affines divergentes")
            pix=pdf[page-1].get_pixmap(dpi=300,colorspace=fitz.csGRAY,alpha=False)
            require(hashlib.sha256(pix.tobytes("png")).hexdigest()==s["raster_sha256"],"Raster divergent")
            require((pix.width,pix.height)==(2100,3000),"Dimensions")
            im=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width).copy()
            im_data[page]=(im,np.array(f["matrix_pixel_to_source_m"]),np.array(f["offset_source_m"]))
    rows=[]
    for n,expected in zip(NORTHINGS,EXPECTED):
        thresholds={}
        for threshold in (80,100,120):
            values={str(page):sample(*im_data[page],n,threshold) for page in (13,17)}
            distance=abs(values["13"]["center_e_m"]-values["17"]["center_e_m"])
            thresholds[str(threshold)]={"observations":values,"distance_m":distance}
        value=thresholds["100"]["distance_m"]
        # Rounded local reference, not a threshold of historical accuracy.
        require(abs(value-expected)<0.2,"Écart au diagnostic local")
        rows.append({"northing_m":n,"thresholds":thresholds,"distance_m":value})
    report={"schema":"adlfi.recette.ca04.raccord-sud-detail.v1",
        "status":"DIAGNOSTIC_LOCAL_NON_VALIDE_NON_PUBLIABLE","historical_boundary_certified":False,
        "absolute_accuracy_certified":False,"source_epsg":27563,"pdf_sha256":sha(a.pdf),
        "gcp_sha256":sha(GCP),"prior_observations_sha256":sha(OBS),"calages_sha256":sha(a.calages),
        "versions":{"opencv":cv2.__version__,"numpy":np.__version__,"pymupdf":fitz.VersionBind},
        "window":{"east_m":[962770,962900],"northings_m":NORTHINGS,"step_m":1,
            "averaging_north_m":[-3,3],"primary_threshold_gray":100,"sensitivity_thresholds":[80,120]},
        "rows":rows,"prior_south_new_m":obs["local_results"]["transects_m"]["south-new"],
        "limits":["Fenêtre choisie après lecture, sur portion lisible du trait épais ; pas de contrôle aveugle.",
            "Échantillonnage à 1 m par interpolation bilinéaire ; résolution native d'environ 6 m/px.",
            "Le centre du plus large segment sombre est une approximation de l'axe du trait, pas une borne.",
            "L'écart précédent sur le virage dépend du relevé et de l'orientation des transects ; non annulé.",
            "Ancienne frontière au col de Cléry toujours non résolue ; pas de contrôle de tout le raccord.",
            "Annexe II vol.49 p.57 décrit la nouvelle frontière, non le passage précis de l'ancienne au col."],
        "assemblage_effectue":False,"masques_produits":0}
    (a.output/"rapport_CA04_4C.json").write_bytes(serial(report))
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
