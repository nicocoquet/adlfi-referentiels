#!/usr/bin/env python3
"""CA04.5D : acquisition contrôlée de la carte annexée à l'accord de 1967.

Aucun géoréférencement. Le PDF et le PNG restent hors dépôt et hors artefact.
L'empreinte du premier téléchargement est à épingler après vérification.
"""
import argparse
import hashlib
import json
from pathlib import Path
import fitz

ROOT=Path(__file__).resolve().parents[3]
REGISTRY=Path(__file__).with_name("ca04-clavieres-acquisition-CANDIDAT.json")
DPI=300

def require(ok,message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    registry_raw=REGISTRY.read_bytes()
    source=json.loads(registry_raw)["source"]
    raw=a.pdf.read_bytes()
    if source["pdf_sha256"] is not None:
        require(sha(raw)==source["pdf_sha256"],"PDF divergent")
    with fitz.open(stream=raw,filetype="pdf") as doc:
        require(len(doc)==source["expected_pdf_pages"]==386,"Pagination du volume")
        page=doc[source["map_page_1based"]-1]
        pix=page.get_pixmap(dpi=DPI,colorspace=fitz.csGRAY,alpha=False)
        raster=pix.tobytes("png")
        require(pix.width>1000 and pix.height>1000,"Rendu inattendu")
        if source["raster_sha256"] is not None:
            require(sha(raster)==source["raster_sha256"],"Raster divergent")
        images=[]
        for i in page.get_image_info(hashes=True,xrefs=True):
            images.append({"xref":i["xref"],"width_px":i["width"],"height_px":i["height"],
                "bbox_pt":list(i["bbox"]),"transform":list(i["transform"]),
                "digest_md5_decoded":i["digest"].hex()})
        report={"schema":"adlfi.recette.ca04.clavieres-raster.v1",
            "status":"RASTER_PREPARE_NON_GEORÉFÉRENCE_NON_PUBLIABLE",
            "source_url":source["pdf_url"],"source_registry_sha256":sha(registry_raw),
            "pdf_bytes":len(raw),"pdf_sha256":sha(raw),"pdf_pages":len(doc),
            "page_1based":source["map_page_1based"],"page_rect_pt":list(page.rect),
            "page_rotation":page.rotation,"dpi":DPI,"renderer":fitz.VersionBind,
            "raster_dimensions":[pix.width,pix.height],"raster_sha256":sha(raster),
            "embedded_images":images,"source_crs":None,"georeferencing":None,
            "historical_boundary_certified":False,"masks_generated":0,
            "pixel_convention":"coordonnées continues depuis le coin supérieur gauche du raster non réorienté",
            "limits":["Première acquisition : empreinte à figer si non renseignée dans le registre.",
                "Le rendu à 300 dpi ne garantit pas la résolution native du fac-similé.",
                "Aucun point homologue relevé ni transformation calculée.",
                "La carte doit être contrôlée indépendamment de la frontière IGN."]}
    a.output.mkdir(parents=True)
    (a.output/"private_raster").mkdir()
    (a.output/"private_raster"/"clavieres.png").write_bytes(raster)
    (a.output/"rapport_CA04_5D.json").write_text(json.dumps(report,ensure_ascii=False,
        sort_keys=True,separators=(",",":"),allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
