#!/usr/bin/env python3
"""CA04.3A — préparation et contrôle d'un calage affine, sans vectorisation.

Le PDF et le raster restent hors dépôt et hors artefact. Les GCP doivent
être relevés sur le raster exact, identifié par SHA-256. Un test synthétique
ne constitue jamais une validation du calage historique.
"""
import argparse
import hashlib
import json
from pathlib import Path
import math
import fitz
import numpy as np
from pyproj import CRS, Transformer
from projeter_ca02_f05a import ROOT, require, serial

PAGE=11
DPI=300
CRS_SOURCE=27562
CRS_TARGET=2154

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def prepare(pdf, output):
    raw=pdf.read_bytes()
    with fitz.open(stream=raw,filetype="pdf") as doc:
        require(len(doc)==56,"Nombre de pages du volume 50")
        page=doc[PAGE-1]
        pix=page.get_pixmap(dpi=DPI,colorspace=fitz.csGRAY,alpha=False)
        raster=pix.tobytes("png")
        meta={"schema":"adlfi.recette.ca04.raster.v1","status":"RASTER_NON_GEORÉFÉRENCE",
              "pdf_sha256":sha(raw),"pdf_bytes":len(raw),"page_1based":PAGE,
              "dpi":DPI,"pdf_page_rotation":page.rotation,
              "page_rect_pt":list(page.rect),"width_px":pix.width,"height_px":pix.height,
              "raster_sha256":sha(raster),"renderer":fitz.VersionBind,
              "pixel_convention":"origine coin supérieur gauche ; coordonnées continues du raster non réorienté",
              "sheet":"FRIT47-M01","source_crs_candidate":CRS_SOURCE,
              "source_crs_status":"A_CONFIRMER_PAR_LECTURE_QUADRILLAGE",
              "source_url":"https://treaties.un.org/doc/Publication/UNTS/Volume%2050/v50.pdf"}
    output.mkdir(parents=True,exist_ok=False)
    (output/"planche.png").write_bytes(raster)
    (output/"raster.json").write_bytes(serial(meta))
    return meta

def fit(points):
    require(len(points)>=10,"Au moins six points de calage et quatre de contrôle")
    require(len({p["id"] for p in points})==len(points),"Identifiants dupliqués")
    require(all(p["role"] in ("fit","check") for p in points),"Rôle invalide")
    xy=np.array([[p["x_px"],p["y_px"]] for p in points],dtype=float)
    en=np.array([[p["easting_m"],p["northing_m"]] for p in points],dtype=float)
    require(np.isfinite(xy).all() and np.isfinite(en).all(),"Coordonnées non finies")
    require(len({tuple(x) for x in xy})==len(points) and len({tuple(x) for x in en})==len(points),"Points dupliqués")
    train=np.array([p["role"]=="fit" for p in points])
    require(train.sum()>=6 and (~train).sum()>=4,"Points indépendants insuffisants")
    center=xy[train].mean(axis=0)
    scale=xy[train].std(axis=0)
    require(np.all(scale>0),"Points alignés")
    design=np.column_stack(((xy-center)/scale,np.ones(len(xy))))
    coeff,_,rank,singular=np.linalg.lstsq(design[train],en[train],rcond=None)
    require(rank==3,"Calage affine de rang insuffisant")
    require(singular[0]/singular[-1]<100,"Calage mal conditionné")
    matrix=coeff[:2,:]/scale[:,None]
    offset=coeff[2,:]-center@matrix
    pred=xy@matrix+offset
    errors=pred-en
    distances=np.linalg.norm(errors,axis=1)
    result={"matrix_pixel_to_source_m":matrix.T.tolist(),"offset_source_m":offset.tolist(),
            "condition_number":float(singular[0]/singular[-1]),
            "determinant":float(np.linalg.det(matrix)),
            "singular_values_m_per_px":np.linalg.svd(matrix,compute_uv=False).tolist(),
            "point_residuals":[{"id":p["id"],"role":p["role"],"dx_m":float(err[0]),
                                "dy_m":float(err[1]),"distance_m":float(dist)}
                               for p,err,dist in zip(points,errors,distances)]}
    for name,mask in (("fit",train),("check",~train)):
        d=distances[mask]
        result[name]={"n":len(d),"rmse_m":float(np.sqrt(np.mean(d*d))),"max_m":float(d.max())}
    return result

def synthetic():
    # Coordinates are deliberately artificial, not measurements on the 1947 sheet.
    positions=[(0,0),(100,0),(200,0),(0,100),(100,100),(200,100),
               (0,200),(200,200),(50,50),(150,150)]
    ps=[{"id":str(i),"role":"fit" if i<6 else "check","x_px":x,"y_px":y,
         "easting_m":900000+2*x+0.1*y,"northing_m":100000+0.05*x-2*y}
        for i,(x,y) in enumerate(positions)]
    result=fit(ps)
    require(result["check"]["max_m"]<1e-7,"Échec test synthétique exact")
    # Perturb one independent point: it must not influence the fitted transform.
    ps[-1]["easting_m"]+=10
    other=fit(ps)
    require(other["matrix_pixel_to_source_m"]==result["matrix_pixel_to_source_m"]
            and other["offset_source_m"]==result["offset_source_m"],"Fuite du contrôle vers calage")
    require(abs(other["check"]["max_m"]-10)<1e-7,"Résidu indépendant incorrect")
    return {"status":"TEST_SYNTHETIQUE_REUSSI","exact":result,"perturbed_check":other}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--gcp",type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir()
    report={"schema":"adlfi.recette.ca04.calage.v1","status":"PREPARATION_NON_PUBLIABLE",
            "historical_boundary_certified":False,"synthetic_test":synthetic()}
    try:
        meta=prepare(a.pdf,a.output/"private_raster")
        report["raster"]=meta
        report["crs"]={"candidate":CRS.from_epsg(CRS_SOURCE).to_wkt(),
                       "destination":CRS.from_epsg(CRS_TARGET).to_wkt()}
        if a.gcp:
            data=json.loads(a.gcp.read_bytes())
            require(data["raster_sha256"]==meta["raster_sha256"] and data["pdf_sha256"]==meta["pdf_sha256"],"GCP sur raster différent")
            require(data["source_epsg"]==CRS_SOURCE and data["page_1based"]==PAGE,"CRS/page")
            require(data["grid_labels_verified"] is True,"Lecture des coordonnées non qualifiée")
            points=data["points"]
            require(all(0<=p["x_px"]<meta["width_px"] and 0<=p["y_px"]<meta["height_px"] for p in points),"GCP hors raster")
            require(all(p["easting_m"]%1000==0 and p["northing_m"]%1000==0 for p in points),"GCP hors quadrillage kilométrique")
            report["gcp_sha256"]=sha(a.gcp.read_bytes())
            report["affine"]=fit(points)
            transform=Transformer.from_crs(CRS_SOURCE,4326,always_xy=True)
            lonlat=[transform.transform(p["easting_m"],p["northing_m"]) for p in points]
            report["geographic_check"]={"bounds":[min(x for x,y in lonlat),min(y for x,y in lonlat),
                                                     max(x for x,y in lonlat),max(y for x,y in lonlat)],
                                        "operation":transform.description,"accuracy_m":transform.accuracy,
                                        "pipeline":transform.definition}
            require(all(6.6<x<7.2 and 45.4<y<45.9 for x,y in lonlat),"Localisation incompatible avec secteur pilote")
            report["status"]="CALAGE_CALCULE_A_QUALIFIER_NON_PUBLIABLE"
        else:
            report["status"]="RASTER_PREPARE_GCP_NON_RELEVES"
        print(json.dumps({"status":report["status"],"raster":meta,
                          "synthetic_test":report["synthetic_test"]["status"],
                          "affine":report.get("affine")},ensure_ascii=False),flush=True)
    finally:
        (a.output/"rapport_CA04_3A.json").write_bytes(serial(report))

if __name__=="__main__":
    main()
