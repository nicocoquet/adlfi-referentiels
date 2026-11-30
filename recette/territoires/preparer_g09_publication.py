#!/usr/bin/env python3
"""G09.4 : projection publique réversible de trois candidats 2016."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE="43feb73ce3cc0f3f9bcaa39ddfa372d95eeda04d"
QUAL="1a35929fd4a3e5095bb418a20a542e0f2e189363"
BRANCH="feat/territoires-g09-fonds-2016"
KEY="g09-cira-2016"
SHA={"departements":"87dfbe786b7748918a7ff6605d00065245c233a508b439d480bed57cee8b8d52",
     "regions":"30253db99519ae3be4232016b9c60db2d9b73040e4e8f7e8bbde3b3d3a85a21f",
     "cira":"accc95ed3867f2e6e2937903fa91d9173c9cb646b5dcde2036ba8a58032b3db2"}
PATHS={"departements":"docs/data/lieux-historique/departements-2016.geojson",
       "regions":"docs/data/lieux-historique/regions-2016.geojson",
       "cira":"docs/data/territoires/cira-metropole-reference-2016.geojson"}
BUDGET={"departements":2000000,"regions":1050000,"cira":1050000}
REG="docs/data/territoires/registre.json"
MAN="docs/data/manifest.json"

def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def serial(obj):return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def original(path):return subprocess.check_output(["git","show",BASE+":"+path],cwd=ROOT)
def replace_once(s,old,new):
    require(s.count(old)==1,"Ancre : "+old[:100])
    return s.replace(old,new,1)
def projection(level,raw):
    require(sha(raw)==SHA[level],"Empreinte "+level)
    fc=json.loads(raw);p=fc["provenance"]
    require(p.pop("status")=="CANDIDAT_NON_PUBLIABLE","Statut "+level)
    if level=="cira":
        require(p["schema"]=="adlfi.recette.territoires.g09.v1","Schéma")
        p["schema"]="adlfi.lieux.ressorts.geometries.v2"
    p["status"]="contours_cartographiques_de_reference"
    p["reconstruction_g09"]={"qualification_commit":QUAL,"candidate_sha256":SHA[level],"historical_boundary_certified":False}
    data=serial(fc);require(len(data)<BUDGET[level],"Budget "+level)
    return data
def make_registry(files):
    r=json.loads(original(REG))
    require(len(r["bindings"])==49 and len(r["products"])==10,"Registre de départ")
    raw=files[PATHS["cira"]]
    keys=sorted(f["properties"]["version_key"] for f in json.loads(raw)["features"])
    require(len(keys)==6 and set(keys)=={v["key"] for v in r["versions"] if v["territory_key"].startswith("cira-") and not v["territory_key"].endswith("-outre-mer")},"Six CIRA")
    r["products"].append({"key":KEY,"file":Path(PATHS["cira"]).name,"reference_date":"2016-01-01","edition":"2016-06-28","versions":keys,
        "sha256":sha(raw),"bytes":len(raw),"candidate_sha256":SHA["cira"]})
    for k in keys:
        r["bindings"].append({"version_key":k,"product_key":KEY,"reference_date":"2016-01-01","geometry_edition":"2016-06-28",
            "geometry_status":"contour_cartographique_de_reference","historical_boundary_certified":False})
    return r
def make_manifest(files):
    m=json.loads(original(MAN));e=m["modules"]["lieux"]["ressorts_archeologiques"]
    e["associations_geometriques"]=55
    e["millesimes_geometriques"]=sorted(set(e["millesimes_geometriques"]+[2016]))
    e["geometries"].append(PATHS["cira"].removeprefix("docs/"))
    e["reconstruction_2016"]={"qualification_commit":QUAL,"precision_coordonnees_degres":0.00001,"historical_boundary_certified":False,
        "composition_cira_cog":2015,"products":{k:{"file":p.removeprefix("docs/"),"sha256":sha(files[p]),"bytes":len(files[p]),"candidate_sha256":SHA[k]} for k,p in PATHS.items()}}
    return m
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--input",required=True,type=Path);p.add_argument("--ci",action="store_true");a=p.parse_args()
    require(not subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip(),"Arbre de travail non propre")
    branch=subprocess.check_output(["git","branch","--show-current"],cwd=ROOT,text=True).strip()
    require(branch==BRANCH or (a.ci and not branch),"Branche interdite")
    subprocess.run(["git","merge-base","--is-ancestor",BASE,"HEAD"],cwd=ROOT,check=True)
    files={}
    def change(path,fn):
        raw=(ROOT/path).read_bytes();require(raw==original(path),"Source modifiée "+path)
        files[path]=fn(raw.decode()).encode()
    for level,path in PATHS.items():
        dest=ROOT/path
        require(not dest.exists() if level=="cira" else dest.read_bytes()==original(path),"Fond public modifié "+path)
        src=a.input/(Path(path).stem+"-CANDIDAT.geojson")
        files[path]=projection(level,src.read_bytes())
    change(REG,lambda s:serial(make_registry(files)).decode())
    change(MAN,lambda s:json.dumps(make_manifest(files),ensure_ascii=False,indent=2)+"\n")
    change("docs/assets/lieux-multiechelon.js",lambda s:replace_once(s,"(y===2015?'?v=20261129-g08':'')","(y===2015?'?v=20261129-g08':y===2016?'?v=20261130-g09':'')"))
    def territoires(s):
        s=replace_once(s,"registre.json?v=20261129-g07","registre.json?v=20261130-g09")
        return replace_once(s,"if(year>=1995&&year<=2017)msg+=year===2015?","if(year===2016)msg+=' CIRA métropolitaines : contours 2016 issus des départements rattachés aux anciennes régions COG 2015 ; la nouvelle région Occitanie chevauche deux ressorts. ';\n     else if(year>=1995&&year<=2017)msg+=year===2015?")
    change("docs/assets/territoires.js",territoires)
    def cache(s):
        s=replace_once(s,"territoires.js?v=20261129-g08","territoires.js?v=20261130-g09")
        return replace_once(s,"lieux-multiechelon.js?v=20261129-g08","lieux-multiechelon.js?v=20261130-g09")
    change("docs/lieux/index.html",cache);change("tests/test_lieux_ui.py",cache)
    change("tests/test_lieux_publication_multiechelon.py",lambda s:replace_once(s,'(year, niveau)==(2015, "departements")','year in (2015, 2016) and niveau=="departements"'))
    def g06(s):
        s=replace_once(s,'self.assertEqual(len(p["bindings"]),49)','self.assertEqual(len(p["bindings"]),55)')
        return replace_once(s,"if year==2015:","if year in (2015,2016):")
    change("tests/test_territoires_publication.py",g06)
    def g07(s):
        s=replace_once(s,'len(r["bindings"])==49','len(r["bindings"])==55')
        s=replace_once(s,'len(r["products"])==10','len(r["products"])==11')
        s=replace_once(s,'for p in r["products"][3:]:','for p in r["products"][3:10]:')
        s=replace_once(s,'len(pairs)==49','len(pairs)==55')
        s=replace_once(s,'e["associations_geometriques"]==49','e["associations_geometriques"]==55')
        return replace_once(s,'49 associations, données institutionnelles conservées','35 géométries G07 conservées, 55 associations au total')
    change("recette/territoires/verifier_g07_publication.py",g07)
    def g08(s):
        s=replace_once(s,'require(m==before,"Manifeste hors reconstruction 2015")','e=m["modules"]["lieux"]["ressorts_archeologiques"]\n    e.pop("reconstruction_2016")\n    e["associations_geometriques"]=49\n    e["millesimes_geometriques"].remove(2016)\n    e["geometries"].remove("data/territoires/cira-metropole-reference-2016.geojson")\n    require(m==before,"Manifeste hors reconstructions 2015/2016")')
        s=replace_once(s,'["docs/data/territoires/registre.json","docs/data/lieux-historique/index.json"','["docs/data/lieux-historique/index.json"')
        return s
    change("recette/territoires/verifier_g08_publication.py",g08)
    def ci(s):
        s=replace_once(s,"python3 recette/territoires/verifier_g08_publication.py","python3 recette/territoires/verifier_g08_publication.py\n          python3 recette/territoires/verifier_g09_publication.py")
        s=replace_once(s,"y===2015||y===2026?6","y===2015||y===2016||y===2026?6")
        return replace_once(s,"python3 recette/territoires/test_g07_navigateur.py --public","python3 recette/territoires/test_g09_navigateur.py --site docs --captures \"$RUNNER_TEMP/captures-publication/g09\"\n          python3 recette/territoires/test_g07_navigateur.py --public")
    change(".github/workflows/territoires-publication.yml",ci)
    for path,raw in files.items():(ROOT/path).write_bytes(raw)
    print("G09.4 : 115 géométries préparées, 55 associations, 11 produits ; aucune version réglementaire modifiée.")
    print("Aucun commit ni push.")
if __name__=="__main__":main()
