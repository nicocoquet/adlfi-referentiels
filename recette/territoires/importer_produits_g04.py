#!/usr/bin/env python3
"""Importer les six géométries de recette G04 dans le dépôt, sans publier ni committer."""
import argparse, hashlib, json, zipfile
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
BRANCH="feat/territoires-lot01-autorites-candidates"
ARCHIVE_SHA="60ecfe00aac7f71d5f1263e2f107644c2a666f86aee1eb4e8e8a9a1a4d49eb77"
def require(ok,msg):
    if not ok: raise SystemExit("ECHEC : "+msg)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    a=parser.parse_args()
    require(subprocess.check_output(["git","-C",str(ROOT),"branch","--show-current"],text=True).strip()==BRANCH,"branche de recette requise")
    require(hashlib.sha256(a.archive.read_bytes()).hexdigest()==ARCHIVE_SHA,"archive G04 non concordante")
    report=json.loads((HERE/"rapport-g04-audit-compatibilite.json").read_text(encoding="utf-8"))
    hashes=dict(report["backup"]["geometry_files"])
    require(len(hashes)==6,"six produits géométriques attendus")
    products={}
    with zipfile.ZipFile(a.archive) as z:
        for name,sha in hashes.items():
            raw=z.read(name)
            require(hashlib.sha256(raw).hexdigest()==sha,"empreinte "+name)
            require(json.loads(raw)["type"]=="FeatureCollection","GeoJSON "+name)
            products[name]=raw
    dst=HERE/"produits-g04"
    require(not dst.exists(),"dossier produits-g04 déjà présent")
    for name,raw in products.items():
        p=dst/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(raw)
    for name,sha in hashes.items():
        require(hashlib.sha256((dst/name).read_bytes()).hexdigest()==sha,"relecture "+name)
    print("G06 : six produits géométriques importés à l’octet ; aucun fichier docs/ modifié.")
    print("Aucun commit ni push automatique. Vérifier git status avant ajout ciblé.")
if __name__=="__main__":
    main()
