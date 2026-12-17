#!/usr/bin/env python3
"""G14 : vérifier la projection publique et la conservation des témoins antérieurs."""
import json
from verifier_organismes_independant import manifest_territoires_equal, verify_personnes, verify_jasper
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
    jasper = verify_jasper()
    allowed.update(jasper)  # Seulement les blobs qualifiés, pas de préfixe ouvert.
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
            organismes_ui["docs/organismes/index.html"]=jasper.get("docs/organismes/index.html", "e34f0866dc4548bf0f49c8484084fa28084fb9bd")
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
        qualified_beta = {"d0b2701eb71b1da01cc3809846d61f47ffe11322","1d88229c67621429f23ab9958c93e97177adfb94","d7908a19d281e5bb1f6e9b194c8640bb2de877f0"}
        if jasper:
            qualified_beta.add(jasper[beta_manifest])
        require(beta_blob in qualified_beta,"Manifeste REG1991.55/56B/JASPER non qualifié")
        migration=beta_blob in {"d7908a19d281e5bb1f6e9b194c8640bb2de877f0", jasper.get(beta_manifest)}
        if migration:
            for path,blob in {
                "docs/lieux/index.html":jasper.get("docs/lieux/index.html", "a05c048d5802e77efc1f90e4ad2ed597d60fbb2a"),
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
        require(home in changed and subprocess.check_output(["git","hash-object",home],cwd=ROOT,text=True).strip()==jasper.get(home, "b3f3128936f041651ce207705582f352915e68c0"),"Accueil REG1991.55 non qualifié")
        allowed.update(expected|{home})
    # MEDIA01 : qualification des fichiers binaires exacts de la livraison
    # b72bb251, ainsi que des deux logos canoniques ajoutés précédemment.
    # Aucun préfixe générique n'est autorisé ; le manifeste et les catalogues
    # Personnes ont déjà été contrôlés par verify_personnes().
    logos_media01={
        "docs/assets/organismes/ORG-0534.jpg":"cacd0385a30b2e1329e20b1d531d34e1f4785606",
        "docs/assets/organismes/SER-0118.jpg":"e12448891ab4214e9c2d2d5ca5573562c3008dcd",
    }
    portraits_media01={
        "docs/assets/personnes/PER-000034.jpg":"a180519027564c6a62b5a3ba5f086ade22297d45",
        "docs/assets/personnes/PER-000045.jpg":"ec57c70a81aaab3ad803c8ea03563168206f7461",
        "docs/assets/personnes/PER-000092.jpg":"3e2811e993319e2921bd07a22a1fc8cb3c76196c",
        "docs/assets/personnes/PER-000104.jpg":"a285fb3b7a34798f1df47fdb971082f62787a137",
        "docs/assets/personnes/PER-000143.jpg":"715d267b39c003dff221be8c91d0f19914d1a4ab",
        "docs/assets/personnes/PER-000149.jpg":"9bcd715f5b57d2c40dbb3ccdca81eb58fb819e14",
        "docs/assets/personnes/PER-000154.jpg":"491ad14397e0473693d363ea45dd6ae9773dcc8e",
        "docs/assets/personnes/PER-000200.jpg":"2032bea652f5363a5ad304f0da4d343883bb2910",
        "docs/assets/personnes/PER-000216.jpg":"f179a9a94ee405c00378cf24c208930864c2a03c",
        "docs/assets/personnes/PER-000238.jpg":"ac1793bde6380fd9454188b176bb30c7a340eee2",
        "docs/assets/personnes/PER-000248.jpg":"dbc563ff430d0ded45bc9be24b8041b4f6ca81d4",
        "docs/assets/personnes/PER-000262.jpg":"582956fb91d23078a83178ac306646742d1c7fe3",
        "docs/assets/personnes/PER-000273.jpg":"a95ec3d26a09b45aea6a68eb70360a42d038ebb5",
        "docs/assets/personnes/PER-000276.jpg":"338b1f6644e4a623d260115e394b724b434496aa",
        "docs/assets/personnes/PER-000314.jpg":"4a5f3032697d56fd6566017bd094cf3680044456",
        "docs/assets/personnes/PER-000318.jpg":"489503526600f761b94a1c2b2ccf8429cb35af76",
        "docs/assets/personnes/PER-000341.jpg":"d35cbd28bff3c5ba7e5bbfa26428b98e6f553da5",
        "docs/assets/personnes/PER-000392.jpg":"91894f3ef8ebe34d3a02edfa56ffc42ee0904ba7",
        "docs/assets/personnes/PER-000394.jpg":"5b112fac1c60467af56cdcaa3a15d67e55fc4a48",
        "docs/assets/personnes/PER-000447.jpg":"3cca403a276f9f34a5f83b84d085a72f38d17309",
        "docs/assets/personnes/PER-000452.jpg":"0a92cb353bcfc81e65405ac758c2dd8a1c03c42f",
        "docs/assets/personnes/PER-000501.jpg":"96187d5f1c7bc2d416eaea8fb0be6c78f9a55b29",
        "docs/assets/personnes/PER-000516.jpg":"1300252252b4a5c9cc6b1aa474012b78c8efe607",
        "docs/assets/personnes/PER-000567.jpg":"df59ebd1d7e30926c5fb5582063ac408f01c7707",
        "docs/assets/personnes/PER-000579.jpg":"5e34bad2351c2b4c6ee04bc1a30c79bbd8d525f8",
        "docs/assets/personnes/PER-000654.jpg":"bb5000dcb9534e04677e4280fbed427f92d404a0",
        "docs/assets/personnes/PER-000658.jpg":"860523bb7ce0e6f7ebfa7f12e84c36cba28edaca",
        "docs/assets/personnes/PER-000750.jpg":"6f4caff40495850bee373754c0acd287813bd0cf",
        "docs/assets/personnes/PER-000753.jpg":"103adb7d1c9421e2801f9004830bec5709c6a4c1",
        "docs/assets/personnes/PER-000760.jpg":"1aa497d1b7a2dcebd19b0f56e246260e32724162",
        "docs/assets/personnes/PER-000861.jpg":"6be80962f05954d4a570f85b206df04a2352d839",
        "docs/assets/personnes/PER-000899.jpg":"00421be78d45563784b2f85e088cf0f55cd09484",
        "docs/assets/personnes/PER-000932.jpg":"68d9fcdb9d9a536b68486890e82294b20598079d",
        "docs/assets/personnes/PER-000957.jpg":"4fcc6fea9b0577eb62ce38d1a40733c93c6083dd",
        "docs/assets/personnes/PER-000969.jpg":"34e99d2eb1b3da0f738a45499dc9f1cec63da7b6",
        "docs/assets/personnes/PER-000971.jpg":"0b6690614a1b73e5347de15c7b78aa6f94f47968",
        "docs/assets/personnes/PER-001001.jpg":"9aecdfc96455243587b56c1c97b45b5c30134222",
        "docs/assets/personnes/PER-001002.jpg":"ba995c8ad480c971b86e12dbac8e98a211f272b4",
        "docs/assets/personnes/PER-001025.jpg":"629c620acc610a0a889bd3db8ebf95ebc9cdbc50",
        "docs/assets/personnes/PER-001051.jpg":"2e9e686334cf48e7b8022e7263582cdcd311c510",
        "docs/assets/personnes/PER-001054.jpg":"4e0473dc837672b4c826bac3a2a04e3b26138412",
        "docs/assets/personnes/PER-001064.jpg":"be723d535cb43785b641e144f93ad824d3f29b2a",
        "docs/assets/personnes/PER-001078.jpg":"82e81c8dd52399d0e7d6a39a99bcef245df267c3",
        "docs/assets/personnes/PER-001087.jpg":"52994785e8a30f46a62c4f7e2e4a03aa87eacfec",
        "docs/assets/personnes/PER-001194.jpg":"edca653954549b953f65e4ffa824ffa5c1b5e7de",
        "docs/assets/personnes/PER-001201.jpg":"da60d6bc32747650c4fa8e7c9c6de4e6150ab317",
        "docs/assets/personnes/PER-001229.jpg":"4a5f9917e2075587c6b64bc96fb7e067e37ab9f8",
        "docs/assets/personnes/PER-001231.jpg":"9bf92dfd02832e919e2a317c8f61d315ac1b2d69",
        "docs/assets/personnes/PER-001238.jpg":"4c698993dfc50f1a443f1dc4f5818d8268fe0952",
        "docs/assets/personnes/PER-001353.jpg":"638336057bf0905d76d825e14ed57747e4483eca",
        "docs/assets/personnes/PER-001362.jpg":"78658fff2ddd9b469d143beda2be11cd7c41baef",
        "docs/assets/personnes/PER-001376.jpg":"e3fdad19ff70f2a94a78085efa0c754fead466d9",
        "docs/assets/personnes/PER-001378.jpg":"07a8308c5b91618ee1eb48645098086e6d342dba",
        "docs/assets/personnes/PER-001388.jpg":"c14433af85674a7c173dd4cbb2f2d91f953a7a04",
        "docs/assets/personnes/manifest.json":"4b953afab76db5642ed68910f3aa4a540c274a6e",
    }
    portrait_manifest="docs/assets/personnes/manifest.json"
    if changed.intersection(portraits_media01):
        require(set(portraits_media01)<=changed,"Livraison iconographique MEDIA01 incomplète")
        require(portrait_manifest in changed,"Manifeste MEDIA01 absent")
    for path,blob in {**logos_media01,**portraits_media01}.items():
        if path not in changed:
            continue
        target=ROOT/path
        require(target.is_file() and not target.is_symlink(),"Média non régulier : "+path)
        actual=subprocess.check_output(["git","hash-object","--no-filters",path],cwd=ROOT,text=True).strip()
        require(actual==blob,"Média non qualifié : "+path)
        allowed.add(path)
    require(changed<=allowed,"Autres fichiers publics modifiés : "+str(sorted(changed-allowed)))
    for path in UI:require(("20261130-g16" if path.endswith("index.html") and reader in changed else "20261130-g14") in (ROOT/path).read_text(),"Cache "+path)
    print("G14 publication OK : 124 géométries, 118 entrées administratives, 72 associations, 14 produits ; parité exacte et fonds antérieurs inchangés.")
if __name__=="__main__":main()
