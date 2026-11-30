#!/usr/bin/env python3
"""G10.4 : projection publique réversible de trois candidats 2016."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE="a4771f116a56c43c8aedf331660c89fc52b0db02"
QUAL="9915d0799bf01210d7e3a80fe24973cadb0f243c"
BRANCH="feat/territoires-g10-fonds-2017"
KEY="g10-cira-2017"
SHA={"departements":"c78fb684376de1423754d31953f522b26ccf0dc30394ae544a553bd1b6ad8350",
     "regions":"385b3cd6c91eee9364da2f033cdd46a146884376c3a6243e7412dab00dcb6124",
     "cira":"043985c3f8954e7c06bc8da677a40ad392941519401ac28f72dfed00e2a765a1"}
PATHS={"departements":"docs/data/lieux-historique/departements-2017.geojson",
       "regions":"docs/data/lieux-historique/regions-2017.geojson",
       "cira":"docs/data/territoires/cira-metropole-reference-2017.geojson"}
BUDGET={"departements":3200000,"regions":1500000,"cira":1050000}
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
        require(p["schema"]=="adlfi.recette.territoires.g10.v1","Schéma")
        p["schema"]="adlfi.lieux.ressorts.geometries.v2"
    p["status"]="contours_cartographiques_de_reference"
    p["reconstruction_g10"]={"qualification_commit":QUAL,"candidate_sha256":SHA[level],"historical_boundary_certified":False}
    data=serial(fc);require(len(data)<BUDGET[level],"Budget "+level)
    return data
def make_registry(files):
    r=json.loads(original(REG))
    require(len(r["bindings"])==55 and len(r["products"])==11,"Registre de départ")
    raw=files[PATHS["cira"]]
    keys=sorted(f["properties"]["version_key"] for f in json.loads(raw)["features"])
    require(len(keys)==6 and set(keys)=={v["key"] for v in r["versions"] if v["territory_key"].startswith("cira-") and not v["territory_key"].endswith("-outre-mer")},"Six CIRA")
    r["products"].append({"key":KEY,"file":Path(PATHS["cira"]).name,"reference_date":"2017-01-01","edition":"2017-06-19","versions":keys,
        "sha256":sha(raw),"bytes":len(raw),"candidate_sha256":SHA["cira"]})
    for k in keys:
        r["bindings"].append({"version_key":k,"product_key":KEY,"reference_date":"2017-01-01","geometry_edition":"2017-06-19",
            "geometry_status":"contour_cartographique_de_reference","historical_boundary_certified":False})
    return r
def make_manifest(files):
    m=json.loads(original(MAN));e=m["modules"]["lieux"]["ressorts_archeologiques"]
    e["associations_geometriques"]=61
    e["millesimes_geometriques"]=sorted(set(e["millesimes_geometriques"]+[2017]))
    e["geometries"].append(PATHS["cira"].removeprefix("docs/"))
    e["reconstruction_2017"]={"qualification_commit":QUAL,"precision_coordonnees_degres_nouvelles_geometries":0.00001,"exception_mayotte":"geometries_publiques_conservees_integralement","historical_boundary_certified":False,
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
    change("docs/assets/lieux-multiechelon.js",lambda s:replace_once(s,"y===2016?'?v=20261130-g09':''","y===2016?'?v=20261130-g09':y===2017?'?v=20261130-g10':''"))
    def territoires(s):
        s=replace_once(s,"registre.json?v=20261130-g09","registre.json?v=20261130-g10")
        return replace_once(s,"else if(year>=1995&&year<=2017)msg+=year===2015?","else if(year===2017)msg+=' CIRA métropolitaines : composition au 1er janvier, contours de référence IGN de juin 2017, rattachés aux anciennes régions COG 2015. ';\n     else if(year>=1995&&year<=2017)msg+=year===2015?")
    change("docs/assets/territoires.js",territoires)
    def cache(s):
        s=replace_once(s,"territoires.js?v=20261130-g09","territoires.js?v=20261130-g10")
        return replace_once(s,"lieux-multiechelon.js?v=20261130-g09","lieux-multiechelon.js?v=20261130-g10")
    change("docs/lieux/index.html",cache);change("tests/test_lieux_ui.py",cache)
    def ponts(s):
        return replace_once(s,'self.assertTrue(path.is_file(),path.name)','self.assertTrue(path.is_file(),path.name)\n                if year==2017:\n                    self.assertLess(path.stat().st_size,3200000 if level=="departements" else 1500000,path.name)')
    change("tests/test_lieux_ponts_2017_2020.py",ponts)
    def g06(s):
        s=replace_once(s,'self.assertEqual(len(p["bindings"]),55)','self.assertEqual(len(p["bindings"]),61)')
        return replace_once(s,"if year in (2015,2016):","if year in (2015,2016,2017):")
    change("tests/test_territoires_publication.py",g06)
    def g07(s):
        s=replace_once(s,'len(r["bindings"])==55','len(r["bindings"])==61')
        s=replace_once(s,'len(r["products"])==11','len(r["products"])==12')
        s=replace_once(s,'len(pairs)==55','len(pairs)==61')
        s=replace_once(s,'e["associations_geometriques"]==55','e["associations_geometriques"]==61')
        return replace_once(s,'55 associations au total','61 associations au total')
    change("recette/territoires/verifier_g07_publication.py",g07)
    def g08(s):
        s=replace_once(s,'e.pop("reconstruction_2016")','e.pop("reconstruction_2016")\n    e.pop("reconstruction_2017")')
        s=replace_once(s,'e["millesimes_geometriques"].remove(2016)','e["millesimes_geometriques"].remove(2016)\n    e["millesimes_geometriques"].remove(2017)')
        return replace_once(s,'e["geometries"].remove("data/territoires/cira-metropole-reference-2016.geojson")','e["geometries"].remove("data/territoires/cira-metropole-reference-2016.geojson")\n    e["geometries"].remove("data/territoires/cira-metropole-reference-2017.geojson")')
    change("recette/territoires/verifier_g08_publication.py",g08)
    def g09(s):
        s=replace_once(s,'    require(r==make_registry(files),','    require(len(r["bindings"])==61 and len(r["products"])==12,"Effectifs G10")\n    require(all(b["product_key"]=="g10-cira-2017" and b["reference_date"]=="2017-01-01" for b in r["bindings"][55:]),"Nouvelles associations G10")\n    r["bindings"]=r["bindings"][:55];r["products"]=r["products"][:11]\n    require(r==make_registry(files),')
        s=replace_once(s,'    require(json.loads((ROOT/MAN).read_bytes())==make_manifest(files),"Manifeste")','    m=json.loads((ROOT/MAN).read_bytes());e=m["modules"]["lieux"]["ressorts_archeologiques"]\n    e.pop("reconstruction_2017");e["associations_geometriques"]=55\n    e["millesimes_geometriques"].remove(2017);e["geometries"].remove("data/territoires/cira-metropole-reference-2017.geojson")\n    require(m==make_manifest(files),"Manifeste G09")')
        return replace_once(s,'if year!=2016:','if year not in (2016,2017):')
    change("recette/territoires/verifier_g09_publication.py",g09)
    def nav05(s):
        s=replace_once(s,'assert page.locator("#territoires-list .is-reference").count()==7','assert page.locator("#territoires-list .is-reference").count()==1')
        return replace_once(s,'year(2017);ready(2017,7,0)','year(2017);ready(2017,7,6)')
    change("recette/territoires/g05/test_prototype_navigateur.py",nav05)
    change("recette/territoires/test_g07_navigateur.py",lambda s:replace_once(s,'year(2017);ready(2017,7,0)','year(2017);ready(2017,7,6)'))
    def nav09(s):
        s=replace_once(s,'year(2017);ready(2017,7,0)','year(2017);ready(2017,7,6)')
        return replace_once(s,'ready(2017,7,7)\n        assert rows.filter(has_text="CIRA Sud-Ouest").get_attribute("data-geometry-year")=="2015"','ready(2017,7,7)\n        assert rows.filter(has_text="CIRA Sud-Ouest").get_attribute("data-geometry-year")=="2017"')
    change("recette/territoires/test_g09_navigateur.py",nav09)
    def ci(s):
        s=replace_once(s,"python3 recette/territoires/verifier_g09_publication.py","python3 recette/territoires/verifier_g09_publication.py\n          python3 recette/territoires/verifier_g10_publication.py")
        s=replace_once(s,"y===2015||y===2016||y===2026?6","y===2015||y===2016||y===2017||y===2026?6")
        return replace_once(s,"python3 recette/territoires/test_g09_navigateur.py --site docs","python3 recette/territoires/test_g10_navigateur.py --site docs --captures \"$RUNNER_TEMP/captures-publication/g10\"\n          python3 recette/territoires/test_g09_navigateur.py --site docs")
    change(".github/workflows/territoires-publication.yml",ci)
    def ci09(s):
        s=replace_once(s,"[2015,2016,2026].includes(y)","[2015,2016,2017,2026].includes(y)")
        s=replace_once(s,"assert.equal(total,202);assert.equal(exact,53);","assert.equal(total,202);assert.equal(exact,59);")
        return replace_once(s,"G09 projection : 84 états, 53/202","G09 projection : 84 états, 59/202")
    change(".github/workflows/territoires-g09.yml",ci09)
    for path,raw in files.items():(ROOT/path).write_bytes(raw)
    print("G10.4 : 125 géométries, 61 associations, 12 produits ; Mayotte conservée, aucune version réglementaire modifiée.")
    print("Aucun commit ni push.")
if __name__=="__main__":main()
