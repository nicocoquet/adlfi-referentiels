#!/usr/bin/env python3
"""G11.4 : projection publique réversible de trois candidats 2020."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE="b0040f9fc1b1da4e9999070cc595dd0dfe3c4063"
QUAL="5b5b8dbf29063d0766a5ecd8ca2468a6cc372cfc"
BRANCH="feat/territoires-g11-fonds-2020"
KEY="g11-ctra-2020"
SHA={"departements":"50e78e8d5fa05ff80d5b300df238b6c20cb4be0a6ffd84942cda4f598e34928a",
     "regions":"b88a5832d3fcecacaacdb77add3e10feef399f52b4d6fe3ebe3c55631f760514",
     "ctra":"1d9e72357de8965629d057d92efadf48157f716843cf5d1a52a1324cf2e57696"}
PATHS={"departements":"docs/data/lieux-historique/departements-2020.geojson",
       "regions":"docs/data/lieux-historique/regions-2020.geojson",
       "ctra":"docs/data/territoires/ctra-metropole-reference-2020.geojson"}
BUDGET={"departements":3200000,"regions":1500000,"ctra":1050000}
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
    if level=="ctra":
        require(p["schema"]=="adlfi.recette.territoires.g11.v1","Schéma")
        p["schema"]="adlfi.lieux.ressorts.geometries.v2"
    p["status"]="contours_cartographiques_de_reference"
    p["reconstruction_g11"]={"qualification_commit":QUAL,"candidate_sha256":SHA[level],"historical_boundary_certified":False}
    data=serial(fc);require(len(data)<BUDGET[level],"Budget "+level)
    return data
def make_registry(files):
    r=json.loads(original(REG))
    require(len(r["bindings"])==61 and len(r["products"])==12,"Registre de départ")
    raw=files[PATHS["ctra"]]
    keys=sorted(f["properties"]["version_key"] for f in json.loads(raw)["features"])
    require(len(keys)==5 and set(keys)=={v["key"] for v in r["versions"] if v["territory_key"].startswith("ctra-") and not v["territory_key"].endswith("-outre-mer")},"Cinq CTRA")
    r["products"].append({"key":KEY,"file":Path(PATHS["ctra"]).name,"reference_date":"2020-01-01","edition":"2020-11-20","edition_precision":"day","versions":keys,
        "sha256":sha(raw),"bytes":len(raw),"candidate_sha256":SHA["ctra"]})
    for k in keys:
        r["bindings"].append({"version_key":k,"product_key":KEY,"reference_date":"2020-01-01","geometry_edition":"2020-11-20","geometry_edition_precision":"day",
            "geometry_status":"contour_cartographique_de_reference","historical_boundary_certified":False})
    return r
def make_manifest(files):
    m=json.loads(original(MAN));e=m["modules"]["lieux"]["ressorts_archeologiques"]
    e["associations_geometriques"]=66
    e["millesimes_geometriques"]=sorted(set(e["millesimes_geometriques"]+[2020]))
    e["geometries"].append(PATHS["ctra"].removeprefix("docs/"))
    e["reconstruction_2020"]={"qualification_commit":QUAL,"precision_coordonnees_degres_nouvelles_geometries":0.00001,"historical_boundary_certified":False,
        "composition_ctra_cog":2020,"products":{k:{"file":p.removeprefix("docs/"),"sha256":sha(files[p]),"bytes":len(files[p]),"candidate_sha256":SHA[k]} for k,p in PATHS.items()}}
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
        require(not dest.exists() if level=="ctra" else dest.read_bytes()==original(path),"Fond public modifié "+path)
        src=a.input/(Path(path).stem+"-CANDIDAT.geojson")
        files[path]=projection(level,src.read_bytes())
    change(REG,lambda s:serial(make_registry(files)).decode())
    change(MAN,lambda s:json.dumps(make_manifest(files),ensure_ascii=False,indent=2)+"\n")
    change("docs/assets/lieux-multiechelon.js",lambda s:replace_once(s,"y===2017?'?v=20261130-g10':''","y===2017?'?v=20261130-g10':y===2020?'?v=20261130-g11':''"))
    change("docs/assets/territoires.js",lambda s:replace_once(s,"registre.json?v=20261130-g10","registre.json?v=20261130-g11"))
    def cache(s):
        s=replace_once(s,"territoires.js?v=20261130-g10","territoires.js?v=20261130-g11")
        return replace_once(s,"lieux-multiechelon.js?v=20261130-g10","lieux-multiechelon.js?v=20261130-g11")
    change("docs/lieux/index.html",cache);change("tests/test_lieux_ui.py",cache)
    change("tests/test_lieux_ponts_2017_2020.py",lambda s:replace_once(s,"if year==2017:","if year in YEARS:"))
    def g06(s):
        s=replace_once(s,'self.assertEqual(len(p["bindings"]),61)','self.assertEqual(len(p["bindings"]),66)')
        return replace_once(s,"if year in (2015,2016,2017):","if year in (2015,2016,2017,2020):")
    change("tests/test_territoires_publication.py",g06)
    def g07(s):
        s=replace_once(s,'len(r["bindings"])==61','len(r["bindings"])==66')
        s=replace_once(s,'len(r["products"])==12','len(r["products"])==13')
        s=replace_once(s,'len(pairs)==61','len(pairs)==66')
        s=replace_once(s,'e["associations_geometriques"]==61','e["associations_geometriques"]==66')
        return replace_once(s,'61 associations au total','66 associations au total')
    change("recette/territoires/verifier_g07_publication.py",g07)
    def strip2020(s):
        s=replace_once(s,'e.pop("reconstruction_2017")','e.pop("reconstruction_2020")\n    e["millesimes_geometriques"].remove(2020)\n    e["geometries"].remove("data/territoires/ctra-metropole-reference-2020.geojson")\n    e.pop("reconstruction_2017")')
        return s
    change("recette/territoires/verifier_g08_publication.py",strip2020)
    def g09(s):
        s=replace_once(s,'    require(len(r["bindings"])==61 and len(r["products"])==12,"Effectifs G10")','    require(len(r["bindings"])==66 and len(r["products"])==13,"Effectifs G11")\n    require(all(b["product_key"]=="g11-ctra-2020" and b["reference_date"]=="2020-01-01" for b in r["bindings"][61:]),"Nouvelles associations G11")\n    r["bindings"]=r["bindings"][:61];r["products"]=r["products"][:12]\n    require(len(r["bindings"])==61 and len(r["products"])==12,"Effectifs G10")')
        s=strip2020(s)
        return replace_once(s,'if year not in (2016,2017):','if year not in (2016,2017,2020):')
    change("recette/territoires/verifier_g09_publication.py",g09)
    def g10(s):
        s=replace_once(s,'    require(r==make_registry(files),','    require(len(r["bindings"])==66 and len(r["products"])==13,"Effectifs G11")\n    require(all(b["product_key"]=="g11-ctra-2020" and b["reference_date"]=="2020-01-01" for b in r["bindings"][61:]),"Nouvelles associations G11")\n    r["bindings"]=r["bindings"][:61];r["products"]=r["products"][:12]\n    require(r==make_registry(files),')
        s=replace_once(s,'    require(json.loads((ROOT/MAN).read_bytes())==make_manifest(files),"Manifeste")','    m=json.loads((ROOT/MAN).read_bytes());e=m["modules"]["lieux"]["ressorts_archeologiques"]\n    e.pop("reconstruction_2020");e["associations_geometriques"]=61\n    e["millesimes_geometriques"].remove(2020);e["geometries"].remove("data/territoires/ctra-metropole-reference-2020.geojson")\n    require(m==make_manifest(files),"Manifeste G10")')
        return replace_once(s,'if year!=2017:','if year not in (2017,2020):')
    change("recette/territoires/verifier_g10_publication.py",g10)
    def nav07(s):
        return replace_once(s,'        assert rows.locator(".is-reference").count()==6\n        assert all(r.get_attribute("data-geometry-year")=="2026" for r in rows.all())\n        page.locator("#reference").uncheck();ready(2020,6,0)\n        assert page.locator("#territoires-map-pane canvas").count()==0','        assert rows.locator(".is-reference").count()==1\n        assert rows.filter(has_text="CTRA Outre-mer").get_attribute("data-geometry-year")=="2026"\n        assert all(r.get_attribute("data-geometry-year")=="2020" and r.get_attribute("data-product")=="g11-ctra-2020" for r in rows.all() if "Outre-mer" not in r.inner_text())\n        page.locator("#reference").uncheck();ready(2020,6,5)\n        assert page.locator("#territoires-map-pane canvas").count()==1')
    change("recette/territoires/test_g07_navigateur.py",nav07)
    def ci(s):
        s=replace_once(s,"python3 recette/territoires/verifier_g10_publication.py","python3 recette/territoires/verifier_g10_publication.py\n          python3 recette/territoires/verifier_g11_publication.py")
        s=replace_once(s,"[2018,2019,2021,2022,2023,2024,2025].includes(y)","[2018,2019,2020,2021,2022,2023,2024,2025].includes(y)")
        return replace_once(s,"python3 recette/territoires/test_g10_navigateur.py --site docs","python3 recette/territoires/test_g11_navigateur.py --site docs --captures \"$RUNNER_TEMP/captures-publication/g11\"\n          python3 recette/territoires/test_g10_navigateur.py --site docs")
    change(".github/workflows/territoires-publication.yml",ci)
    def historical_projection(s):
        s=replace_once(s,"[2018,2019,2021,2022,2023,2024,2025].includes(y)","[2018,2019,2020,2021,2022,2023,2024,2025].includes(y)")
        s=replace_once(s,"assert.equal(total,202);assert.equal(exact,59);","assert.equal(total,202);assert.equal(exact,64);")
        return replace_once(s,"59/202 concordances de millésime","64/202 concordances de millésime") if s.count("59/202 concordances de millésime")==1 else s.replace("projection : 84 états, 59/202","projection : 84 états, 64/202")
    change(".github/workflows/territoires-g09.yml",historical_projection)
    change(".github/workflows/territoires-g10.yml",historical_projection)
    for path,raw in files.items():(ROOT/path).write_bytes(raw)
    print("G11.4 : 124 géométries, 66 associations, 13 produits ; série métropolitaine 2015–2026 complète, aucune version réglementaire modifiée.")
    print("Aucun commit ni push.")
if __name__=="__main__":main()
