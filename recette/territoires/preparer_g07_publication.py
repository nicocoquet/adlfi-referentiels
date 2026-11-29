#!/usr/bin/env python3
"""Préparer la publication G07 sur la branche de recette, sans commit ni push."""
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from assembler_g07_recette import assemble, EXPECTED_SHA, replace_once
from generer_g07_ctra_annuelles import ROOT, require

BRANCH="feat/territoires-g07-ctra-annuelles"
BASE="f79d1c17410d1215c7e19d73e73dea3ab741be94"

def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()

def serial(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def main():
    require(git("branch","--show-current")==BRANCH,"Se placer sur "+BRANCH)
    require(not git("status","--porcelain"),"Arbre de travail non propre")
    subprocess.run(["git","merge-base","--is-ancestor",BASE,"HEAD"],cwd=ROOT,check=True)
    with tempfile.TemporaryDirectory(prefix="adlfi-g07-") as tmp:
        tmp=Path(tmp); products=tmp/"products"; site=tmp/"site"
        import sys
        subprocess.run([sys.executable,str(ROOT/"recette/territoires/generer_g07_ctra_annuelles.py"),"--output",str(products)],cwd=ROOT,check=True)
        assemble(products,site)
        files={}
        def add(rel,data):
            require(rel not in files,"Fichier dupliqué")
            files[rel]=data.encode() if isinstance(data,str) else data
        d=site/"data/territoires"
        r=json.loads((d/"registre.json").read_text())
        r["status"]="ressorts_reglementaires_documentes"
        for p in r["products"]:
            if not p["key"].startswith("g07-ctra-"):continue
            y=int(p["reference_date"][:4])
            raw=(products/p["file"]).read_bytes()
            require(hashlib.sha256(raw).hexdigest()==EXPECTED_SHA[y],"Empreinte candidate")
            fc=json.loads(raw)
            require(fc["provenance"]["status"]=="NON_PUBLIABLE","Statut candidat")
            fc["provenance"]["status"]="contours_cartographiques_de_reference"
            fc["provenance"]["schema"]="adlfi.lieux.ressorts.geometries.v2"
            fc["provenance"]["source_recette"]={"sha256":EXPECTED_SHA[y],"commit":BASE}
            p["candidate_sha256"]=p.pop("sha256")
            p["candidate_bytes"]=p.pop("bytes")
            p["file"]=f"ctra-metropole-reference-{y}.geojson"
            public=serial(fc)
            p["sha256"]=hashlib.sha256(public).hexdigest()
            p["bytes"]=len(public)
            add("docs/data/territoires/"+p["file"],public)
        add("docs/data/territoires/registre.json",json.dumps(r,ensure_ascii=False,indent=2)+"\n")
        js=(site/"assets/territoires.js").read_text()
        js=replace_once(js,"options.root+'registre.json'","options.root+'registre.json?v=20261129-g07'")
        add("docs/assets/territoires.js",js)
        html=(ROOT/"docs/lieux/index.html").read_text()
        html=replace_once(html,"territoires.js?v=20261128-165","territoires.js?v=20261129-g07")
        # La convention de repli des ressorts est distincte de celle des fonds administratifs.
        html=replace_once(html,"sans les présenter comme historiques.</span></label>","sans les présenter comme historiques. Pour les ressorts CIRA / CTRA, utiliser à défaut le repère de référence initial.</span></label>")
        add("docs/lieux/index.html",html)
        manifest=json.loads((ROOT/"docs/data/manifest.json").read_text())
        entry=manifest["modules"]["lieux"]["ressorts_archeologiques"]
        entry["data_schema"]=r["schema"]
        entry["millesimes_geometriques"]=sorted({int(b["reference_date"][:4]) for b in r["bindings"]})
        entry["associations_geometriques"]=49
        entry["geometries"]=["data/territoires/"+p["file"] for p in r["products"]]
        entry["reserve"]="transition 2017 ; contours de référence non homologués ; millésime exact si disponible, sinon repère initial ; pas de compétence opérationnelle inférée"
        add("docs/data/manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
        # Préserver les assertions G06 ; seules les attentes concernant le schéma évoluent.
        path="tests/test_territoires_publication.py"
        t=(ROOT/path).read_text()
        t=replace_once(t,'"adlfi.lieux.ressorts.v1"','"adlfi.lieux.ressorts.v2"')
        t=replace_once(t,'self.assertEqual(p["bindings"],self.qual["bindings"])','self.assertEqual(p["bindings"][:14],self.qual["bindings"])\n        self.assertEqual(len(p["bindings"]),49)')
        add(path,t)
        path="tests/test_lieux_ui.py"
        add(path,replace_once((ROOT/path).read_text(),"territoires.js?v=20261128-165","territoires.js?v=20261129-g07"))
        path="recette/territoires/test_g07_navigateur.py"
        t=(ROOT/path).read_text()
        t=replace_once(t,'parser.add_argument("--captures",type=Path,required=True)','parser.add_argument("--captures",type=Path,required=True)\n    parser.add_argument("--public",action="store_true")')
        t=replace_once(t,'assert not any("-CANDIDAT.geojson" in r for r in requests)','assert not any(any(r.endswith(f"/ctra-metropole-reference-{y}.geojson") or r.endswith(f"/ctra-metropole-{y}-CANDIDAT.geojson") for y in YEARS) for r in requests)')
        t=replace_once(t,'assert any(r.endswith(f"/ctra-metropole-{y}-CANDIDAT.geojson") for r in requests)','filename=f"ctra-metropole-reference-{y}.geojson" if a.public else f"ctra-metropole-{y}-CANDIDAT.geojson"\n            assert any(r.endswith("/"+filename) for r in requests)')
        add(path,t)
        # Rejouer la recette candidate sur son instantané immuable, pas sur le nouveau registre.
        path=".github/workflows/territoires-g07.yml"
        t=(ROOT/path).read_text()
        anchor="      - uses: actions/checkout@v4\n"
        require(t.count(anchor)==2,"Deux checkouts G07 attendus")
        add(path,t.replace(anchor,anchor+"        with:\n          ref: '"+BASE+"'\n"))
        path=".github/workflows/territoires-publication.yml"
        t=(ROOT/path).read_text()
        t=replace_once(t,"y===2015||y===2026?6:0","y===2015||y===2026?6:[2018,2019,2021,2022,2023,2024,2025].includes(y)?5:0")
        t=replace_once(t,'python3 -m unittest discover -s tests -p test_territoires_publication.py -v','python3 -m unittest discover -s tests -p test_territoires_publication.py -v\n          python3 recette/territoires/verifier_g07_publication.py')
        t=replace_once(t,'python3 recette/territoires/g05/test_prototype_navigateur.py --site docs','python3 recette/territoires/test_g07_navigateur.py --public --site docs --captures "$RUNNER_TEMP/captures-publication/annuelles"\n          python3 recette/territoires/g05/test_prototype_navigateur.py --site docs')
        add(path,t)
        require(len(files)==16,f"Nombre de fichiers préparés : {len(files)}")
        for rel,data in files.items():
            dest=ROOT/rel
            if rel.endswith(".geojson"):require(not dest.exists(),"Produit déjà présent")
        for rel,data in files.items():
            (ROOT/rel).write_bytes(data)
        print("G07.4 : 7 produits publics préparés, 49 associations, 13 autorités, 14 versions.")
        print("Aucun commit ni push. Vérifier git diff et lancer les tests de publication.")

if __name__=="__main__":
    main()
