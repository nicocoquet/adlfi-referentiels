#!/usr/bin/env python3
"""Assembler et contrôler une copie G07 du site, sans écrire dans docs/."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from shapely import union_all
from shapely.geometry import shape
from generer_g07_ctra_annuelles import BLOBS, REGISTRY_BLOB, EXPECTED
from generer_g01_ctra_metropole import ROOT, read_pinned, require

EXPECTED_SHA = {
    2018:"152933b333987e05540e0cb98e14d0d55c712e53747b96b15cd9a004fa23a12f",
    2019:"f4f64107ae9c072eb31c6f3704309986f98bf1a2021058c1da173cb8afd98e84",
    2021:"f93a8c2b9df4ea6e12e1c8535c4d4b32de9604a66d171dba6193501b19281cfc",
    2022:"262ffb3ecb698c7c9c8904c567695846b867f8a4c371ae9ff3b328766c366c54",
    2023:"927f504d2ff391bf8e009503ba405fd7ef7c3a1e96e0e2e6843e57728732f2dd",
    2024:"48a8661f77b1491a54ba54c701f1bb386575986baf8c54f3e24f76b73fb740b1",
    2025:"e3348c102c0c90abaef1a82018c36308860b6e410965e0edc983ec25113accca",
}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def replace_once(text, old, new):
    require(text.count(old) == 1, "Ancre JS absente ou ambiguë : "+old[:100])
    return text.replace(old, new, 1)

def assemble(products_dir, site):
    require(not site.exists() and not site.is_relative_to((ROOT/"docs").resolve()), "Destination interdite")
    registry, _ = read_pinned(ROOT/"docs/data/territoires/registre.json", REGISTRY_BLOB)
    old_bindings = registry["bindings"]
    defaults = {b["version_key"]:b for b in old_bindings}
    require(len(defaults)==14 and all(v["geometry"]==defaults[v["key"]] for v in registry["versions"]), "Bindings historiques")
    proposal = json.loads((products_dir/"bindings-g07-CANDIDATS.json").read_text())
    require(proposal["status"]=="NON_PUBLIABLE" and proposal["registry_git_blob"]==REGISTRY_BLOB, "Registre candidat")
    products = proposal["products"]
    bindings = proposal["bindings"]
    require(len(products)==7 and len(bindings)==35, "Effectifs")
    pairs = {(b["version_key"],b["reference_date"]) for b in bindings}
    versions = {v["key"]:v for v in registry["versions"]}
    metro = {v["key"] for v in versions.values() if v["territory_key"] in EXPECTED}
    require(pairs=={(k,f"{y}-01-01") for y in BLOBS for k in metro}, "Paires attendues")
    require(not pairs.intersection((b["version_key"],b["reference_date"]) for b in old_bindings), "Collision")
    for p in products:
        y = int(p["reference_date"][:4])
        name = f"ctra-metropole-{y}-CANDIDAT.geojson"
        path = products_dir/name
        require(p["file"]==name and p["key"]==f"g07-ctra-{y}" and p["reference_date"]==f"{y}-01-01" and p["edition"]==str(y) and p["edition_precision"]=="year","Produit")
        require(sha(path)==EXPECTED_SHA[y]==p["sha256"] and path.stat().st_size==p["bytes"], f"Empreinte {y}")
        fc = json.loads(path.read_text())
        require(fc["provenance"]["source_git_blob"]==BLOBS[y] and fc["provenance"]["status"]=="NON_PUBLIABLE","Provenance")
        source,_ = read_pinned(ROOT/f"docs/data/lieux-historique/regions-{y}.geojson", BLOBS[y])
        regions = {f["properties"]["code"]:shape(f["geometry"]) for f in source["features"]}
        require(len(fc["features"])==5 and {f["id"] for f in fc["features"]}==metro==set(p["versions"]), "Versions du produit")
        for f in fc["features"]:
            v=versions[f["id"]]; q=f["properties"]
            ident,codes=EXPECTED[v["territory_key"]]
            g=shape(f["geometry"])
            # Comparaison indépendante du générateur : égalité topologique exacte.
            require(g.is_valid and g.equals(union_all([regions[c] for c in sorted(codes)])), f"Union indépendante {y}/{f['id']}")
            require(q["authority_id"]==ident and q["version_key"]==f["id"] and set(q["members_cog"])==codes and q["geometry_reference_date"]==p["reference_date"] and q["historical_boundary_certified"] is False, "Propriétés")
        for b in [b for b in bindings if b["product_key"]==p["key"]]:
            require(b["reference_date"]==p["reference_date"] and b["geometry_edition"]==str(y) and b["geometry_edition_precision"]=="year" and b["historical_boundary_certified"] is False and b["geometry_status"]=="contour_cartographique_de_reference", "Binding")
        require({b["version_key"] for b in bindings if b["product_key"]==p["key"]}==metro,"Bindings du produit")
    require({p["key"] for p in products}=={f"g07-ctra-{y}" for y in BLOBS},"Clés de produits")
    shutil.copytree(ROOT/"docs",site)
    d=site/"data/territoires"
    for p in products:
        shutil.copy2(products_dir/p["file"],d/p["file"])
    registry["schema"]="adlfi.lieux.ressorts.v2"
    registry["status"]="RECETTE_G07_NON_PUBLIABLE"
    registry["bindings"]=old_bindings+bindings
    registry["products"]+=products
    registry["display_policy"]["annual_geometry_policy"]="exact_reference_date_else_original_default"
    (d/"registre.json").write_text(json.dumps(registry,ensure_ascii=False,indent=2)+"\n")
    js=site/"assets/territoires.js"
    content=js.read_text()
    content=replace_once(content,
        " const bindings=new Map(registry.bindings.map(b=>[b.version_key,b]));",
        """ const bindings=new Map();
 for(const b of registry.bindings){
   if(!bindings.has(b.version_key))bindings.set(b.version_key,new Map());
   const byDate=bindings.get(b.version_key);
   if(byDate.has(b.reference_date))throw Error('Millésime dupliqué '+b.version_key);
   byDate.set(b.reference_date,b);
 }""")
    content=replace_once(content,
        """   const t=ts.get(v.territory_key),b=bindings.get(v.key);
   if(!t||!b)throw Error('Ressort non résolu '+v.key);""",
        """   const t=ts.get(v.territory_key),byDate=bindings.get(v.key);
   const fallback=byDate?.get(v.geometry?.reference_date);
   if(!t||!fallback||fallback.product_key!==v.geometry.product_key)throw Error('Ressort non résolu '+v.key);
   const b=byDate.get(date)||fallback;""")
    content=replace_once(content,
        "     const features=new Map(fcs.flatMap(fc=>fc.features.map(f=>[String(f.id??f.properties.version_key),f])));",
        """     const features=new Map();
     fcs.forEach((fc,i)=>{
       const byVersion=new Map();
       for(const f of fc.features){
         const key=String(f.id??f.properties.version_key);
         if(byVersion.has(key))throw Error('Géométrie dupliquée '+key);
         byVersion.set(key,f);
       }
       features.set(products[i],byVersion);
     });""")
    content=replace_once(content,
        "       const f=features.get(r.v.key);if(!f)throw Error('Géométrie absente '+r.v.key);",
        "       const f=features.get(r.b.product_key)?.get(r.v.key);if(!f)throw Error('Géométrie absente '+r.v.key);")
    content=replace_once(content,
        "btn.dataset.version=r.v.key;",
        "btn.dataset.version=r.v.key;btn.dataset.geometryYear=r.b.reference_date.slice(0,4);btn.dataset.product=r.b.product_key;")
    js.write_text(content)
    html=site/"lieux/index.html"
    content=html.read_text()
    content=replace_once(content,'<h1>Lieux</h1>','<h1>Lieux</h1><p role="note">RECETTE G07 — contours candidats non publiables</p>')
    html.write_text(content)
    print("G07 assemblage OK : 35 empreintes de géométries contrôlées dans 7 fichiers, 35 unions vérifiées, 49 bindings, 13 autorités, 14 versions")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--products",type=Path,required=True)
    p.add_argument("--site",type=Path,required=True)
    a=p.parse_args()
    assemble(a.products.resolve(),a.site.resolve())
