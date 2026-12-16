#!/usr/bin/env python3
"""G14 : vérifier la projection publique et la conservation des témoins antérieurs."""
import json
from verifier_organismes_independant import manifest_territoires_equal, verify_personnes
import subprocess
from preparer_g14_publication import ROOT,BASE,QUAL,PATHS,SHA,BUDGET,COUNTS,REG,MAN,INDEX,UI,KEY,projection,make_registry,make_manifest,require,serial,sha,original

def main():
    files={}
    for level,path in PATHS.items():
        raw=(ROOT/path).read_bytes();files[path]=raw
        require(len(raw)<=BUDGET[level],"Budget "+level)
        fc=json.loads(raw);p=fc["provenance"]
        require(p.pop("status")=="contours_cartographiques_de_reference","Statut")
        require(p.pop("reconstruction_g14")=={"qualification_commit":QUAL,"candidate_sha256":SHA[level],"historical_boundary_certified":False},"Provenance")
        p["status"]="CANDIDAT_NON_PUBLIABLE"
        if level=="cira":
            require(p["schema"]=="adlfi.lieux.ressorts.geometries.v2","Schéma")
            p["schema"]="adlfi.recette.territoires.g14.cira.v1"
        candidate=serial(fc)
        require(sha(candidate)==SHA[level] and projection(level,candidate)==raw,"Parité intégrale "+level)
        require(len(fc["features"])==COUNTS[level],"Effectifs "+level)
    files[INDEX]=(ROOT/INDEX).read_bytes()
    idx=json.loads(files[INDEX])
    require(idx["schema"]=="adlfi.lieux.admin.index_geofla_anciens.v1" and idx["annees"]==[2013] and idx["nouvelles_correspondances_pactols"]==0 and len(idx["entries"])==118,"Index")
    expected={}
    for level in ("regions","departements"):
        for f in json.loads(files[PATHS[level]])["features"]:
            p=f["properties"]
            require(p["annee"]==2013 and p["pactols_valide"] is False,"État COG")
            expected[(p["niveau"],p["code"])]=p["nom"]
    actual={}
    for e in idx["entries"]:
        require(e["kind"]=="admin" and e["year"]==2013 and e["champs"] and e["code"].lower() in e["champs"],"Entrée")
        k=(e["level"],e["code"]);require(k not in actual,"Entrée dupliquée");actual[k]=e["label"]
    require(actual==expected,"Index et géométries")
    r=json.loads((ROOT/REG).read_bytes())
    require(r==make_registry(files),"Registre")
    require(len({(b["version_key"],b["reference_date"]) for b in r["bindings"]})==72,"Associations uniques")
    require(manifest_territoires_equal(json.loads((ROOT/MAN).read_bytes()),make_manifest(files)),"Manifeste")
    # Tous les anciens fichiers publics sont conservés à l'octet,
    # sauf registre, manifeste et trois fichiers d'interface explicitement modifiés.
    changed=set(subprocess.check_output(["git","diff","--name-only",BASE,"--","docs"],cwd=ROOT,text=True).splitlines())
    allowed={REG,MAN,INDEX,*UI,*PATHS.values(),"docs/data/organismes.json"}  # Export qualifié contrôlé ci-dessus.
    allowed.update(verify_personnes())  # Huit fichiers CA09, chacun contrôlé par son empreinte.
    # G16.2 : autorisation limitée à la livraison qualifiée, jamais à un préfixe ouvert.
    # Les 28 fichiers sont de plus vérifiés intégralement par la CI G16.
    dist="docs/data/territoires-diffusion/"
    if any(p.startswith(dist) for p in changed):
        proof=json.loads((ROOT/"recette/territoires/g16/rapport-g16-1-synthese.json").read_bytes())["report"]
        raw=(ROOT/(dist+"manifest.json")).read_bytes()
        require(sha(raw)==proof["manifest_sha256"],"Manifeste G16 non qualifié")
        manifest=json.loads(raw)
        resources=manifest["resources"]
        expected={dist+"manifest.json",*(dist+p for p in resources)}
        require(len(expected)==proof["distribution"]["files"]==28,"Périmètre G16")
        require({p for p in changed if p.startswith(dist)}==expected,"Dépôt G16 incomplet ou surnuméraire")
        for p,m in resources.items():
            raw=(ROOT/(dist+p)).read_bytes()
            require(sha(raw)==m["sha256"] and len(raw)==m["bytes"],"Ressource G16 "+p)
        allowed.update(expected)
    # G16.3b : seules les trois ressources client qualifiées sont ajoutées.
    client_assets={"docs/assets/topojson-client-3.1.0.min.js":"topojson-client.min.js","docs/assets/topojson-client-3.1.0.LICENSE":"LICENSE"}
    reader="docs/assets/territoires-diffusion.js"
    if reader in changed:
        vendor=json.loads((ROOT/"recette/territoires/g16/rapport-g16-3-synthese.json").read_bytes())["vendor"]
        for p,k in client_assets.items():
            require(sha((ROOT/p).read_bytes())==vendor[k],"Client G16 "+p)
        require((ROOT/reader).read_bytes()==(ROOT/"recette/territoires/g16/territoires-diffusion.js").read_bytes(),"Lecteur G16")
        allowed.update({reader,*client_assets})
    # Organismes 1.67B1 : correction indépendante de la version affichée.
    # Seuls les deux blobs qualifiés sont admis, pas un préfixe générique.
    organismes_ui={
        "docs/assets/organismes.js":"896a69cc804f1e52080487065b675931e96807da",
        "docs/organismes/index.html":"7138e6f05c6c6ca649c822c4aa826a3335d3d679",
    }
    # Livraison 1.68 : trois ressources exactement qualifiées par la recette privée.
    version_organismes=json.loads((ROOT/MAN).read_bytes())["modules"]["organismes"]["version_maitre"]
    if version_organismes in ("1.68","1.69"):
        organismes_ui = {
            "docs/assets/organismes.js":"cbeb781ebbf08565c99d9b1c253612bd94697fe6",
            "docs/organismes/index.html":"508fb0d1dd0c7b03116441af764cbd2afff5a441",
            "docs/schemas/organismes.schema.json":"b18b465a39ef2618acf4211cf75551f8cecba599",
        }
        require(set(organismes_ui)<=changed,"Livraison Garance incomplète")
        # 56B2 : paire de blobs qualifiée pour la seule bascule des liens.
        # La version Garance initiale demeure autorisée ; aucune combinaison
        # partielle des deux versions de l'interface n'est admise.
        js_blob=subprocess.check_output(["git","hash-object","docs/assets/organismes.js"],cwd=ROOT,text=True).strip()
        html_blob=subprocess.check_output(["git","hash-object","docs/organismes/index.html"],cwd=ROOT,text=True).strip()
        if (js_blob,html_blob)==("bc6ba6170ee220bd8729caf950d090059a4de779","30ccdea53e0684065608ca75059b05a4ed78f407"):
            organismes_ui["docs/assets/organismes.js"]=js_blob
            organismes_ui["docs/organismes/index.html"]=html_blob
        if version_organismes=="1.69":
            # HIST07 : résolution de la version via le manifeste concordant.
            organismes_ui["docs/assets/organismes.js"]="189161396efb4cf6775acdcebe96d44dba5a8153"
            organismes_ui["docs/organismes/index.html"]="e34f0866dc4548bf0f49c8484084fa28084fb9bd"
    if changed.intersection(organismes_ui):
        require(set(organismes_ui)<=changed,"Livraison interface Organismes incomplète")
        for path,blob in organismes_ui.items():
            actual=subprocess.check_output(["git","hash-object",path],cwd=ROOT,text=True).strip()
            require(actual==blob,"Interface Organismes non qualifiée : "+path)
        allowed.update(organismes_ui)
    # REG1991.55 : bêta scientifique, visa éditorial local ; autorisation
    # de la livraison exacte, sans ouvrir de préfixe générique.
    beta="docs/territoires/"
    beta_manifest=beta+"manifest-beta.json"
    home="docs/index.html"
    beta_changed={p for p in changed if p.startswith(beta)}
    if beta_changed:
        beta_blob=subprocess.check_output(["git","hash-object",beta_manifest],cwd=ROOT,text=True).strip()
        require(beta_blob in {"d0b2701eb71b1da01cc3809846d61f47ffe11322","1d88229c67621429f23ab9958c93e97177adfb94","d7908a19d281e5bb1f6e9b194c8640bb2de877f0"},"Manifeste REG1991.55/56B non qualifié")
        migration=beta_blob=="d7908a19d281e5bb1f6e9b194c8640bb2de877f0"
        if migration:
            for path,blob in {
                "docs/lieux/index.html":"a05c048d5802e77efc1f90e4ad2ed597d60fbb2a",
                "docs/assets/lieux-multiechelon.js":"e8fefbea839b09298b4243723a05e7e82fbc31f4",
                "docs/assets/territoires.js":"3a53daad6a2a5712cc4aae7042bd93042683b730",
                "docs/assets/organismes.js":organismes_ui["docs/assets/organismes.js"] if version_organismes=="1.69" else "bc6ba6170ee220bd8729caf950d090059a4de779",
                "docs/organismes/index.html":organismes_ui["docs/organismes/index.html"] if version_organismes=="1.69" else "30ccdea53e0684065608ca75059b05a4ed78f407",
            }.items():
                require(subprocess.check_output(["git","hash-object",path],cwd=ROOT,text=True).strip()==blob,"Interface REG1991.56B3 non qualifiée : "+path)
        bm=json.loads((ROOT/beta_manifest).read_bytes())
        require(bm["schema"]=="adlfi.territoires.beta.diffusion.v0.1" and bm["status"]=="beta_scientifique" and bm["scientific_validation"] is False and bm["migration_cira_ctra"]==("activee" if migration else "non_activee"),"Qualification REG1991.55")
        expected={beta_manifest,*(beta+p for p in bm["files"])}
        require(len(expected)==23 and beta_changed==expected,"Périmètre REG1991.55 incomplet ou surnuméraire")
        require({p.relative_to(ROOT).as_posix() for p in (ROOT/beta).rglob("*") if p.is_file()}==expected,"Ressources REG1991.55 surnuméraires ou absentes")
        for p,m in bm["files"].items():
            raw=(ROOT/(beta+p)).read_bytes()
            require(sha(raw)==m["sha256"] and len(raw)==m["bytes"],"Ressource REG1991.55 "+p)
        require(home in changed and subprocess.check_output(["git","hash-object",home],cwd=ROOT,text=True).strip()=="b3f3128936f041651ce207705582f352915e68c0","Accueil REG1991.55 non qualifié")
        allowed.update(expected|{home})
    require(changed<=allowed,"Autres fichiers publics modifiés : "+str(sorted(changed-allowed)))
    for path in UI:require(("20261130-g16" if path.endswith("index.html") and reader in changed else "20261130-g14") in (ROOT/path).read_text(),"Cache "+path)
    print("G14 publication OK : 124 géométries, 118 entrées administratives, 72 associations, 14 produits ; parité exacte et fonds antérieurs inchangés.")
if __name__=="__main__":main()
