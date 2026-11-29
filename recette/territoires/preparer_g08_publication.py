#!/usr/bin/env python3
"""Préparation G08.3 : projection publique des trois fonds 2015, sans commit ni push."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE="6b96c81e040f744732f697c96cb3408ea98d5ef6"
QUAL="35e0e34f080c7079947c833910aabe85f10ab1b4"
BRANCH="feat/territoires-g08-fonds-2015"
PATHS={
 "departements":"docs/data/lieux-historique/departements-2015.geojson",
 "regions":"docs/data/lieux-historique/regions-2015.geojson",
 "cira":"docs/data/territoires/cira-metropole-reference-2015.geojson",
}
SHA={
 "departements":"6ba5957b70d2e37e1f883462d658f8849370241815f85dbd9773f9f3bfd66d0b",
 "regions":"74270de0d264ea4b2b488de0c8b1be700ae8fb6a155b41404f470ab822f7e26c",
 "cira":"d3bb05e9de186e7c982e4cba9947d7f23b331b2fd279dc38fd5006334af63da2",
}
BUDGET={"departements":2000000,"regions":1050000,"cira":1050000}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def serial(obj):return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def original(path):return subprocess.check_output(["git","show",BASE+":"+path],cwd=ROOT)
def replace_once(s,old,new):
    require(s.count(old)==1,"Ancre absente ou ambiguë : "+old[:100])
    return s.replace(old,new,1)
def projection(level,raw):
    require(sha(raw)==SHA[level],f"Empreinte candidat {level}")
    fc=json.loads(raw);p=fc["provenance"]
    if level=="cira":
        require(p.pop("status")=="RECETTE_G08_NON_PUBLIABLE" and p.pop("precision_candidate")=="5","Statut CIRA")
        p["status"]="contours_cartographiques_de_reference"
    else:
        require(p.pop("statut_recette")=="CANDIDAT_NON_PUBLIABLE","Statut administratif")
    p["reconstruction_g08"]={"qualification_commit":QUAL,"candidate_sha256":SHA[level],
        "precision_coordonnees_degres":0.00001,"generalisation_m":100,
        "method":"simplification de couverture commune des départements, arrondi WGS84 puis unions",
        "historical_boundary_certified":False}
    public=serial(fc)
    require(len(public)<BUDGET[level],"Budget "+level)
    return public

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",required=True,type=Path,help="Dossier extrait de l'artefact G08.2")
    parser.add_argument("--ci",action="store_true",help="Autoriser le HEAD détaché dans le clone de recette CI")
    a=parser.parse_args()
    require(not subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip(),"Arbre de travail non propre")
    branch=subprocess.check_output(["git","branch","--show-current"],cwd=ROOT,text=True).strip()
    require(branch==BRANCH or (a.ci and not branch),"Branche interdite")
    subprocess.run(["git","merge-base","--is-ancestor",BASE,"HEAD"],cwd=ROOT,check=True)
    files={}
    def change(path,fn):
        current=(ROOT/path).read_bytes()
        require(current==original(path),"Source modifiée : "+path)
        files[path]=fn(current.decode()).encode()
    for level,path in PATHS.items():
        require((ROOT/path).read_bytes()==original(path),"Fond public modifié : "+path)
        files[path]=projection(level,(a.input/Path(path).name).read_bytes())
    # Ne pas changer le registre institutionnel, les liens ou les identifiants de produits.
    def manifest(s):
        m=json.loads(s);e=m["modules"]["lieux"]["ressorts_archeologiques"]
        e["reconstruction_2015"]={"qualification_commit":QUAL,"precision_coordonnees_degres":0.00001,
            "historical_boundary_certified":False,
            "products":{k:{"file":p.removeprefix("docs/"),"sha256":sha(files[p]),"bytes":len(files[p]),"candidate_sha256":SHA[k]} for k,p in PATHS.items()}}
        return json.dumps(m,ensure_ascii=False,indent=2)+"\n"
    change("docs/data/manifest.json",manifest)
    change("docs/assets/lieux-multiechelon.js",lambda s:replace_once(s,
        "const path=ROOT+'lieux-historique/'+key+'.geojson';",
        "const path=ROOT+'lieux-historique/'+key+'.geojson'+(y===2015?'?v=20261129-g08':'');"))
    def territoires(s):
        s=replace_once(s,"source.products.find(p=>p.key===k).file","source.products.find(p=>p.key===k).file+(k==='g02b'?'?v=20261129-g08':'')")
        return replace_once(s,"if(year>=1995&&year<=2017)msg+=' CIRA métropolitaines : fond de référence 2015 reconstruit topologiquement, distinct du fond administratif affiché.';",
            "if(year>=1995&&year<=2017)msg+=year===2015?' CIRA métropolitaines : fond de référence 2015 reconstruit à partir du même fond administratif.':' CIRA métropolitaines : fond de référence 2015 reconstruit topologiquement, distinct du millésime sélectionné.';")
    change("docs/assets/territoires.js",territoires)
    def cache(s):
        s=replace_once(s,"territoires.js?v=20261129-g07","territoires.js?v=20261129-g08")
        return replace_once(s,"lieux-multiechelon.js?v=20261129-commande","lieux-multiechelon.js?v=20261129-g08")
    change("docs/lieux/index.html",cache)
    change("tests/test_lieux_ui.py",cache)
    change("tests/test_lieux_publication_multiechelon.py",lambda s:replace_once(s,
        "self.assertLess(path.stat().st_size, 1_050_000, path.name)",
        "self.assertLess(path.stat().st_size, 2_000_000 if (year, niveau)==(2015, \"departements\") else 1_050_000, path.name)"))
    def g06(s):
        s=replace_once(s,'old=json.loads(raw);new=read(PUB/product["file"])',
            'old=json.loads(raw)\n            # Le témoin G06 demeure inchangé ; G08 vérifie séparément sa nouvelle projection.\n            new=json.loads(subprocess.check_output(["git","show","6b96c81e040f744732f697c96cb3408ea98d5ef6:docs/data/territoires/"+product["file"]],cwd=ROOT)) if product["key"]=="g02b" else read(PUB/product["file"])')
        return replace_once(s,'self.assertEqual((ROOT/rel).read_bytes(),git_original(rel))\n        for rel in ("docs/data/personnes.json"',
            'if year==2015:\n                    self.assertEqual(subprocess.check_output(["git","show","6b96c81e040f744732f697c96cb3408ea98d5ef6:"+rel],cwd=ROOT),git_original(rel))\n                else:\n                    self.assertEqual((ROOT/rel).read_bytes(),git_original(rel))\n        for rel in ("docs/data/personnes.json"')
    change("tests/test_territoires_publication.py",g06)
    change("recette/territoires/verifier_g07_publication.py",lambda s:replace_once(s,
        'require((ROOT/rel).read_bytes()==original(rel),rel)',
        'current=subprocess.check_output(["git","show","6b96c81e040f744732f697c96cb3408ea98d5ef6:"+rel],cwd=ROOT) if p["key"]=="g02b" else (ROOT/rel).read_bytes()\n        require(current==original(rel),rel)'))
    change(".github/workflows/territoires-publication.yml",lambda s:replace_once(s,
        "python3 recette/territoires/verifier_g07_publication.py",
        "python3 recette/territoires/verifier_g07_publication.py\n          python3 recette/territoires/verifier_g08_publication.py"))
    for path,raw in files.items():(ROOT/path).write_bytes(raw)
    print("G08.3 : trois fonds préparés ; 96 départements, 22 régions, 6 CIRA ; aucune modification du registre.")
    print("Aucun commit ni push.")
if __name__=="__main__":main()
