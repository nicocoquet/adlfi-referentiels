#!/usr/bin/env python3
"""G14.4 : préparer la publication 2013 à partir des candidats qualifiés.
Projection réversible ; aucun commit ni push. Les fonds antérieurs sont conservés.
"""
import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE="6e5707feecafa8ac33492576e77af3d7617a6061"
QUAL="7e7343f69a42c61fb0d448d46b608646e225796e"
BRANCH="feat/territoires-g14-pilote-2013"
KEY="g14-cira-2013"
REG="docs/data/territoires/registre.json"
MAN="docs/data/manifest.json"
INDEX="docs/data/lieux-historique/index-geofla-anciens.json"
PATHS={"departements":"docs/data/lieux-historique/departements-2013.geojson",
       "regions":"docs/data/lieux-historique/regions-2013.geojson",
       "cira":"docs/data/territoires/cira-metropole-reference-2013.geojson"}
SHA={"departements":"7d508c3654bdffe3b9791a451d65a608a899fdc2b2582c0510b940eecb071cc1",
     "regions":"d66e452851500c39114da8ef4a3276895408b7ebeb2d8c8c2773ee38a0b3c185",
     "cira":"4cb8813a41b4561c7b6fafd596d5dee5e19d371b59bce5d6cdd2ac0f7e2e4753"}
BUDGET={"departements":1_000_000,"regions":500_000,"cira":350_000}
COUNTS={"departements":96,"regions":22,"cira":6}
UI=["docs/assets/lieux-multiechelon.js","docs/assets/territoires.js","docs/lieux/index.html"]
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def serial(obj):return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def original(path):return subprocess.check_output(["git","show",BASE+":"+path],cwd=ROOT)
def replace(s,old,new):
    require(s.count(old)==1,"Ancre : "+old[:100]);return s.replace(old,new,1)
def projection(level,raw):
    require(sha(raw)==SHA[level],"Empreinte "+level)
    fc=json.loads(raw);p=fc["provenance"]
    require(p.pop("status")=="CANDIDAT_NON_PUBLIABLE","Statut")
    if level=="cira":
        require(p["schema"]=="adlfi.recette.territoires.g14.cira.v1","Schéma")
        p["schema"]="adlfi.lieux.ressorts.geometries.v2"
    p["status"]="contours_cartographiques_de_reference"
    p["reconstruction_g14"]={"qualification_commit":QUAL,"candidate_sha256":SHA[level],"historical_boundary_certified":False}
    data=serial(fc);require(len(data)<=BUDGET[level],"Budget "+level);return data
def make_registry(files):
    r=json.loads(original(REG))
    require(len(r["bindings"])==66 and len(r["products"])==13,"Registre de départ")
    raw=files[PATHS["cira"]]
    keys=sorted(f["properties"]["version_key"] for f in json.loads(raw)["features"])
    require(len(keys)==6 and set(keys)=={v["key"] for v in r["versions"] if v["territory_key"].startswith("cira-") and not v["territory_key"].endswith("outre-mer")},"Six CIRA")
    r["products"].append({"key":KEY,"file":Path(PATHS["cira"]).name,"reference_date":"2013-01-01","edition":"2013-11-13","edition_precision":"day","versions":keys,"sha256":sha(raw),"bytes":len(raw),"candidate_sha256":SHA["cira"]})
    for k in keys:r["bindings"].append({"version_key":k,"product_key":KEY,"reference_date":"2013-01-01","geometry_edition":"2013-11-13","geometry_edition_precision":"day","geometry_status":"contour_cartographique_de_reference","historical_boundary_certified":False})
    return r
def make_manifest(files):
    m=json.loads(original(MAN));e=m["modules"]["lieux"]["ressorts_archeologiques"]
    e["associations_geometriques"]=72
    e["millesimes_geometriques"]=sorted(set(e["millesimes_geometriques"]+[2013]))
    e["geometries"].append(PATHS["cira"].removeprefix("docs/"))
    e["reconstruction_2013"]={"qualification_commit":QUAL,"precision_coordonnees_degres_nouvelles_geometries":0.00001,"historical_boundary_certified":False,"composition_cira_cog":2013,"perimetre":"France métropolitaine exclusivement","index_administratif":{"file":INDEX.removeprefix("docs/"),"sha256":sha(files[INDEX]),"bytes":len(files[INDEX]),"entries":118},"products":{k:{"file":p.removeprefix("docs/"),"sha256":sha(files[p]),"bytes":len(files[p]),"candidate_sha256":SHA[k]} for k,p in PATHS.items()}}
    return m
def main():
    from assembler_g14_recette import assemble
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--input",required=True,type=Path);p.add_argument("--ci",action="store_true");a=p.parse_args()
    require(not subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip(),"Arbre de travail non propre")
    branch=subprocess.check_output(["git","branch","--show-current"],cwd=ROOT,text=True).strip()
    require(branch==BRANCH or (a.ci and not branch),"Branche interdite")
    subprocess.run(["git","merge-base","--is-ancestor",BASE,"HEAD"],cwd=ROOT,check=True)
    for path in [REG,MAN,*UI]:require((ROOT/path).read_bytes()==original(path),"Source modifiée "+path)
    files={}
    for level,path in PATHS.items():
        require(not (ROOT/path).exists(),"Fond déjà présent "+path)
        files[path]=projection(level,(a.input/(Path(path).stem+"-CANDIDAT.geojson")).read_bytes())
    require(not (ROOT/INDEX).exists(),"Index déjà présent")
    with tempfile.TemporaryDirectory() as td:
        site=Path(td)/"site"
        assemble(a.input,site)
        files[INDEX]=(site/INDEX.removeprefix("docs/")).read_bytes()
        for path in UI:
            s=(site/path.removeprefix("docs/")).read_text()
            if "g14-recette" in s:s=s.replace("g14-recette","20261130-g14")
            if path=="docs/assets/lieux-multiechelon.js":
                s=replace(s,"loadJSON(ROOT+'lieux-historique/index-geofla-anciens.json')","loadJSON(ROOT+'lieux-historique/index-geofla-anciens.json?v=20261130-g14')")
                s=replace(s,"(y===2015?'?v=20261129-g08'","(y===2013?'?v=20261130-g14':y===2015?'?v=20261129-g08'")
            files[path]=s.encode()
    files[REG]=serial(make_registry(files))
    files[MAN]=(json.dumps(make_manifest(files),ensure_ascii=False,indent=2)+"\n").encode()
    def change(path,fn):
        raw=(ROOT/path).read_bytes()
        require(raw==original(path),"Source modifiée "+path)
        files[path]=fn(raw.decode()).encode()
    change("tests/test_lieux_ui.py",lambda s:s.replace("20261130-g11","20261130-g14"))
    change("tests/test_territoires_publication.py",lambda s:replace(s,'self.assertEqual(len(p["bindings"]),66)','self.assertEqual(len(p["bindings"]),72)'))
    def g07(s):
        for old,new in (('len(r["bindings"])==66','len(r["bindings"])==72'),('len(r["products"])==13','len(r["products"])==14'),('len(pairs)==66','len(pairs)==72'),('e["associations_geometriques"]==66','e["associations_geometriques"]==72'),('66 associations au total','72 associations au total')):
            s=replace(s,old,new)
        return s
    change("recette/territoires/verifier_g07_publication.py",g07)
    def strip_manifest(s):
        return replace(s,'    e.pop("reconstruction_2020")','    e.pop("reconstruction_2013")\n    e["millesimes_geometriques"].remove(2013)\n    e["geometries"].remove("data/territoires/cira-metropole-reference-2013.geojson")\n    e.pop("reconstruction_2020")')
    change("recette/territoires/verifier_g08_publication.py",strip_manifest)
    def strip_registry(s):
        return replace(s,'    require(len(r["bindings"])==66 and len(r["products"])==13,"Effectifs G11")','    require(len(r["bindings"])==72 and len(r["products"])==14,"Effectifs G14")\n    require(all(b["product_key"]=="g14-cira-2013" and b["reference_date"]=="2013-01-01" for b in r["bindings"][66:]),"Nouvelles associations G14")\n    r["bindings"]=r["bindings"][:66];r["products"]=r["products"][:13]\n    require(len(r["bindings"])==66 and len(r["products"])==13,"Effectifs G11")')
    for n in ("09","10"):
        change(f"recette/territoires/verifier_g{n}_publication.py",lambda s:strip_manifest(strip_registry(s)))
    def g11(s):
        s=replace(s,'    require(r==make_registry(files),','    require(len(r["bindings"])==72 and len(r["products"])==14,"Effectifs G14")\n    require(all(b["product_key"]=="g14-cira-2013" and b["reference_date"]=="2013-01-01" for b in r["bindings"][66:]),"Nouvelles associations G14")\n    r["bindings"]=r["bindings"][:66];r["products"]=r["products"][:13]\n    require(r==make_registry(files),')
        return replace(s,'    require(json.loads((ROOT/MAN).read_bytes())==make_manifest(files),"Manifeste")','    m=json.loads((ROOT/MAN).read_bytes());e=m["modules"]["lieux"]["ressorts_archeologiques"]\n    e.pop("reconstruction_2013");e["associations_geometriques"]=66\n    e["millesimes_geometriques"].remove(2013);e["geometries"].remove("data/territoires/cira-metropole-reference-2013.geojson")\n    require(m==make_manifest(files),"Manifeste G11")')
    change("recette/territoires/verifier_g11_publication.py",g11)
    def historical(s,n):
        s=replace(s,'[2015,2016,2017,2026].includes(y)','[2013,2015,2016,2017,2026].includes(y)')
        s=replace(s,'assert.equal(total,202);assert.equal(exact,64);','assert.equal(total,202);assert.equal(exact,70);')
        return replace(s,f'G{n} projection : 84 états, 64/202',f'G{n} projection : 84 états, 70/202')
    for n in ("09","10","11"):change(f".github/workflows/territoires-g{n}.yml",lambda s:historical(s,n))
    def ci(s):
        s=replace(s,"python3 recette/territoires/verifier_g11_publication.py","python3 recette/territoires/verifier_g11_publication.py\n          python3 recette/territoires/verifier_g14_publication.py")
        s=replace(s,"y===2015||y===2016||y===2017||y===2026?6","y===2013||y===2015||y===2016||y===2017||y===2026?6")
        return replace(s,"python3 recette/territoires/test_g11_navigateur.py --site docs","python3 recette/territoires/test_g14_navigateur.py --site docs --captures \"$RUNNER_TEMP/captures-publication/g14\"\n          python3 recette/territoires/test_g11_navigateur.py --site docs")
    change(".github/workflows/territoires-publication.yml",ci)
    for path,raw in files.items():(ROOT/path).write_bytes(raw)
    print("G14.4 : 124 géométries, 118 entrées administratives, 72 associations, 14 produits ; aucune version réglementaire modifiée.")
    print("Aucun commit ni push.")
if __name__=="__main__":main()
