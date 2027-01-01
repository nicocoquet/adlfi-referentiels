"""Isoler la publication Organismes des recettes cartographiques historiques.

Une nouvelle version n'est admise que si son export a été qualifié séparément.
La parité G06 et le lien entre commissions et ressorts restent vérifiés.
"""
import copy
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAT = "docs/data/organismes.json"
ARCHIVE = ROOT / "recette/territoires/organismes_165_CANDIDAT.json"
REPORTS = {
    "1.66": ROOT / "recette/organismes/hierarchie-centrale-pilote/rapport_parite_166.json",
    "1.67": ROOT / "recette/organismes/hierarchie-historique/rapport_parite_167A.json",
    "1.67B1": ROOT / "recette/organismes/hierarchie-historique/rapport_parite_167B1.json",
    "1.68": ROOT / "recette/organismes/garance/rapport_parite_168.json",
    "1.69": ROOT / "recette/organismes/hist07/rapport_parite_169.json",
}


# JASPER / PR 272 : livraison transversale qualifiée, sans changement de données.
JASPER_UI_BLOBS = {
    'docs/assets/site.css': '24e86fb9474cb61d4a0a7878a3c5332583193011',
    'docs/autorites/index.html': '7732a88b37d6ad3238c9cf9a2f597a5640c4b20b',
    'docs/index.html': '45154531464a6a0cfad678989ae051acdc716fb6',
    'docs/lieux/chronologie/index.html': 'b3d7b84ac39aa7ee4bc3a425fb1de96d53d1810e',
    'docs/lieux/index.html': '880abb60a0ed30ca34ed2e20981e0a1cb6f19c5c',
    'docs/natures-operations/index.html': '03cdf3a75d57d2ec3ada6deef6edc31f627ef8e8',
    'docs/organismes/index.html': '97ffb991e0139ee9b0dc1b0d884f6aafec7c220e',
    'docs/personnes/index.html': 'd6abbf1ad4c86d58fe03b3f26aa2099dc1f1ee30',
    'docs/territoires/comparaison-commissions.html': 'b0a1ae7d3fd1b31d2b54cd55d2e939309dd12787',
    'docs/territoires/comparaison-historique.html': '5df8270d28023a8eafc28d04113e59edfc113781',
    'docs/territoires/documentation.html': 'ee450cb1c63b057b1f3f99531f8c6f244cf3a393',
    'docs/territoires/index.html': 'e4775b191b02a046a9c22a13cbd4d6e407bfe835',
    'docs/territoires/manifest-beta.json': 'a75bdfffa5e62e424d15d60413b9a77c2894bd09',
}

def verify_jasper():
    """Reconnaît l'accueil JASPER et contrôle chaque ressource de cette livraison."""
    def digest(path):
        target = ROOT / path
        if not target.is_file() or target.is_symlink():
            raise ValueError("Ressource JASPER non régulière : " + path)
        raw = target.read_bytes()
        return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

    home = "docs/index.html"
    if digest(home) != JASPER_UI_BLOBS[home]:
        # Les recettes historiques conservent leurs propres témoins d'accueil.
        return {}
    module = json.loads((ROOT / "docs/data/manifest.json").read_bytes())["modules"]["personnes"]
    qualified = JASPER_HIST08_23_UI_BLOBS if module in (PERSONNES_HIST08_23_MANIFEST, PERSONNES_HIST08_24_MANIFEST, PERSONNES_HIST08_25_MANIFEST, PERSONNES_HIST08_26_MANIFEST, PERSONNES_HIST08_27_MANIFEST, PERSONNES_HIST08_28_MANIFEST, PERSONNES_HIST08_29_MANIFEST, PERSONNES_HIST08_30_MANIFEST, PERSONNES_HIST08_31_MANIFEST, PERSONNES_HIST08_32_MANIFEST, PERSONNES_HIST08_33_MANIFEST, PERSONNES_HIST08_34_MANIFEST, PERSONNES_HIST08_35_MANIFEST, PERSONNES_HIST08_36_MANIFEST, PERSONNES_HIST08_37_MANIFEST, PERSONNES_HIST08_38_MANIFEST, PERSONNES_HIST08_39_MANIFEST, PERSONNES_HIST08_40_MANIFEST) else JASPER_UI_BLOBS
    for path, expected in qualified.items():
        if digest(path) != expected:
            raise ValueError("Ressource JASPER non qualifiée : " + path)
    return dict(qualified)


def verify_organismes():
    raw = (ROOT / CAT).read_bytes()
    archived = ARCHIVE.read_bytes()
    data = json.loads(raw)
    manifest = json.loads((ROOT / "docs/data/manifest.json").read_bytes())["modules"]["organismes"]
    version = manifest.get("version_maitre")
    if raw == archived:
        if version != "1.65":
            raise ValueError("Version Organismes historique incohérente")
    else:
        if version not in REPORTS:
            raise ValueError("Version Organismes non qualifiée")
        report = json.loads(REPORTS[version].read_bytes())
        if hashlib.sha256(raw).hexdigest() != report["export_sha256"]:
            raise ValueError("Export Organismes différent de l'instantané qualifié")
        if data["provenance"]["source_sha256"] != report["candidate_sha256"]:
            raise ValueError("Provenance Organismes incohérente")
        if data["totals"] != report["candidate_totals"]:
            raise ValueError("Effectifs Organismes incohérents")
    expected = {"version_maitre": version,
                "data_schema": data["schema_version"],
                "source_sha256": data["provenance"]["source_sha256"],
                "relations": len(data["relations"])}
    for k, v in (("autorites", "authorities"), ("organismes", "organismes"),
                 ("services", "services"), ("autorites_visibles", "catalog_included"),
                 ("autorites_exclues", "catalog_excluded")):
        expected[k] = data["totals"][v]
    if any(manifest.get(k) != v for k, v in expected.items()):
        raise ValueError("Manifeste Organismes incohérent")
    registry = json.loads((ROOT / "docs/data/territoires/registre.json").read_bytes())
    old = {a["id"]: a for a in json.loads(archived)["authorities"]}
    new = {a["id"]: a for a in data["authorities"]}
    links = registry["catalogue_links"]
    if len(links) != manifest["ressorts_lies"]:
        raise ValueError("Effectif des autorités liées aux ressorts")
    for ident in links:
        if ident not in old or ident not in new:
            raise ValueError("Autorité territoriale manquante : " + ident)
        for field in ("kind", "names", "classification", "activity", "validation"):
            if new[ident][field] != old[ident][field]:
                raise ValueError("Autorité territoriale modifiée : " + ident + " " + field)
        if not new[ident]["presentation"]["visible"]:
            raise ValueError("Autorité territoriale masquée : " + ident)



# Livraison Personnes CA09 contrôlée indépendamment (visa éditorial, audit
# historique et parité des trois catalogues). Aucun préfixe de chemins ouvert.
PERSONNES_BASE = "c378b16e8ab4c608d2f5ea63ba6ad24cd4654f07"
PERSONNES_CA09_BLOBS = {
    "docs/assets/personnes.css": "d53deba31dce1731b602a8b7a60d85eead538704",
    "docs/assets/personnes.js": "f8ac4dd2f2d23939493fcfaa0343304fd3fe674f",
    "docs/data/personnes-articles.json": "20f4afaf74fce3de7d589236ea865c5c8fdd4d80",
    "docs/data/personnes-fonctions.json": "3b525044098f37e6100da9ae89df81be4a9ee88e",
    "docs/data/personnes.json": "694a7f879ea11690d23e2d8fa730d54233a553dd",
    "docs/personnes/index.html": "a5064f306c350d1bf9ababfd11fa703a1d317aea",
    "docs/schemas/personnes-fonctions.schema.json": "e73b1566865e8b5ab56721393eaabec25ee489bf",
    "docs/schemas/personnes.schema.json": "66d019286427dd888aca4c412d4f536b1c2498fe"
}
PERSONNES_CA09_MANIFEST = json.loads("{\"status\":\"pilote\",\"data\":\"data/personnes.json\",\"data_schema\":\"0.6.0\",\"autorites_validees\":1532,\"contributions_adlfi\":1980,\"notices_adlfi\":1779,\"page\":\"personnes/\",\"articles_lies\":{\"status\":\"pilote\",\"data\":\"data/personnes-articles.json\",\"data_schema\":\"0.1.0\",\"source\":\"Heurist, export du 27 novembre 2026\",\"autorites_reliees\":1516,\"articles\":2334,\"contributions\":4041,\"auteurs\":3602,\"collaborateurs\":439,\"par_revue\":{\"gallia\":1600,\"gallia_prehistoire\":734},\"perimetre\":\"Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive\"},\"fonctions_liees\":{\"status\":\"pilote\",\"data\":\"data/personnes-fonctions.json\",\"data_schema\":\"0.1.0\",\"sources\":9,\"attestations\":22,\"autorites_reliees\":10,\"perimetre\":\"Attestations institutionnelles validées, non mandats\"}}")



# Deuxième livraison CA09 : lot des quatre annuaires 1984-1986.
# Les huit ressources du premier pilote restent qualifiées à leurs empreintes initiales.
PERSONNES_CA09_ANNUAIRES_BLOBS = dict(PERSONNES_CA09_BLOBS)
PERSONNES_CA09_ANNUAIRES_BLOBS["docs/data/personnes-fonctions.json"] = "97ec5f12e53d7889445b57571b482a52cdbe4fda"
PERSONNES_CA09_ANNUAIRES_MANIFEST = copy.deepcopy(PERSONNES_CA09_MANIFEST)
PERSONNES_CA09_ANNUAIRES_MANIFEST["fonctions_liees"].update(attestations=207, autorites_reliees=51)



# Troisième livraison CA09 : corpus historique 1942-1956.
PERSONNES_CA09_HISTORIQUE_BLOBS = dict(PERSONNES_CA09_ANNUAIRES_BLOBS)
PERSONNES_CA09_HISTORIQUE_BLOBS.update({
    "docs/data/personnes.json": "d30f86291ef2ee3314171fec258d38aa6ea6c75b",
    "docs/data/personnes-fonctions.json": "12e36c95f9d926e067bd3ed73cd44e6a1aa9b147",
})
PERSONNES_CA09_HISTORIQUE_MANIFEST = copy.deepcopy(PERSONNES_CA09_ANNUAIRES_MANIFEST)
PERSONNES_CA09_HISTORIQUE_MANIFEST["autorites_validees"] = 1533
PERSONNES_CA09_HISTORIQUE_MANIFEST["fonctions_liees"].update(sources=18, attestations=382, autorites_reliees=92)

# Quatrième livraison CA09 : annuaires 1979 et 1981 (visa éditorial).
PERSONNES_CA09_1979_1981_BLOBS = dict(PERSONNES_CA09_HISTORIQUE_BLOBS)
PERSONNES_CA09_1979_1981_BLOBS.update({
    "docs/data/personnes.json": "6bac9177fde07e742cedb1f0f02b50c02901543d",
    "docs/data/personnes-fonctions.json": "8ee775f3eea74f6f3b397222670af7584d646344",
})
PERSONNES_CA09_1979_1981_MANIFEST = copy.deepcopy(PERSONNES_CA09_HISTORIQUE_MANIFEST)
PERSONNES_CA09_1979_1981_MANIFEST["autorites_validees"] = 1534
PERSONNES_CA09_1979_1981_MANIFEST["fonctions_liees"].update(sources=20, attestations=473, autorites_reliees=110)

# HIST07 : projection reproductible et rapprochements visés.
PERSONNES_HIST07_BLOBS = {'docs/assets/personnes-editoriales.js': 'ae04949e17fac8e4bcd8fe7005c0c3b49aa38c63', 'docs/assets/personnes-relations.js': '05d3271512c7d195ac22bfd3fad059aac99ca652', 'docs/assets/personnes.css': '89d1b3190159880eb286211a941cc2ee09b458c3', 'docs/assets/personnes.js': '9f080fc4d0aefe5c9863ae1876c1431151c03ae5', 'docs/data/personnes-articles.json': '20f4afaf74fce3de7d589236ea865c5c8fdd4d80', 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7', 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344', 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed', 'docs/data/personnes.json': '18cf6fcb5ad54bac353a8052c1f63352c17fdef4', 'docs/personnes/index.html': '7f1621b13764af8e7b5b6fe598fc9f01601152bf', 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf', 'docs/schemas/personnes.schema.json': '66d019286427dd888aca4c412d4f536b1c2498fe'}
PERSONNES_HIST07_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.6.0", "autorites_validees": 1547, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1516, "articles": 2334, "contributions": 4041, "auteurs": 3602, "collaborateurs": 439, "par_revue": {"gallia": 1600, "gallia_prehistoire": 734}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}}')

# MEDIA01 : livraison graphique visée séparément, sans changement des catalogues.
# Les témoins HIST07 restent immuables. Les deux ressources auxiliaires sont
# qualifiées elles aussi, sans étendre les chemins comparés aux témoins historiques.
PERSONNES_MEDIA01_BLOBS = dict(PERSONNES_HIST07_BLOBS)
PERSONNES_MEDIA01_BLOBS.update({
    "docs/assets/personnes.js": "fe601beac79bbc84952884ffb33c17406246bced",
    "docs/assets/personnes.css": "bb59f52c7836f129de97390644872f1422c87f2f",
})
PERSONNES_MEDIA01_AUX_BLOBS = {
    "docs/assets/personnes/manifest.json": "4b953afab76db5642ed68910f3aa4a540c274a6e",
    "scripts/synchroniser_portraits_publies.py": "bfa60854284a4ff17780576a96bff1da92b7950c",
}
PERSONNES_MEDIA01_COUNT = 54


def verify_media01_inventory(manifest, names, people):
    """Contrôle strict de la bibliothèque, y compris les JPEG non indexés."""
    entries = manifest.get("available")
    if manifest.get("schema_version") != "1.0" or not isinstance(entries, dict):
        raise ValueError("Manifeste iconographique MEDIA01 invalide")
    if len(entries) != PERSONNES_MEDIA01_COUNT or not set(entries) <= set(people):
        raise ValueError("Effectifs ou autorités MEDIA01 incohérents")
    if {"PER-000500", "PER-000785"} & set(entries):
        raise ValueError("Portrait en réserve dans MEDIA01")
    expected = {p + ".jpg" for p in entries} | {"manifest.json"}
    if set(names) != expected:
        raise ValueError("Bibliothèque MEDIA01 différente du manifeste")



# HIST08.15b : livraison additive distincte de MEDIA01 et des témoins HIST07.
PERSONNES_HIST08_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.6.0", "autorites_validees": 1621, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1516, "articles": 2334, "contributions": 4041, "auteurs": 3602, "collaborateurs": 439, "par_revue": {"gallia": 1600, "gallia_prehistoire": 734}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.1.0", "lignes": 155, "autorites_reliees": 146, "directions": 9, "compositions": 146, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}}')
PERSONNES_HIST08_BLOBS = {'docs/assets/personnes-editoriales.js': 'ae04949e17fac8e4bcd8fe7005c0c3b49aa38c63', 'docs/assets/personnes-hist08.js': '23d5d3cbfd20f4ced73a6782c10f880dae0cdd63', 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f', 'docs/assets/personnes.css': 'f0c93536283cf19087baf6262f1b6be44e8d802f', 'docs/assets/personnes.js': 'fe550731345d98898a83ce228a481b93f943c09f', 'docs/data/personnes-articles.json': '20f4afaf74fce3de7d589236ea865c5c8fdd4d80', 'docs/data/personnes-fonctions-complementaires.json': 'cf8cb4fe613c64d28564e653ad4e476949b22676', 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7', 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344', 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed', 'docs/data/personnes.json': '30c6e918f0747a5aa0742b638e283cc60d71e601', 'docs/personnes/index.html': '08c770a221f7b6f1cd350659af72cfa0468149e3', 'docs/schemas/personnes-fonctions-complementaires.schema.json': '3e011c91e5c933bea481cae3b204720be2249674', 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf', 'docs/schemas/personnes.schema.json': '66d019286427dd888aca4c412d4f536b1c2498fe'}


# HIST08.18 : nouvelle livraison fermée, après JASPER et HIST08.15b.
PERSONNES_HIST08_18_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '54d2b85d06c709fe1025db80b362a9d706603b45',
 'docs/data/personnes-articles.json': '20f4afaf74fce3de7d589236ea865c5c8fdd4d80',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '9831c2ff7c6fec84c8177677a2dc33ac4517607b',
 'docs/personnes/index.html': 'd6abbf1ad4c86d58fe03b3f26aa2099dc1f1ee30',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '505b7e046ff8de6a7e80297bd3c7298aaf2679d1',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec'}
PERSONNES_HIST08_18_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.7.0", "autorites_validees": 1647, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1516, "articles": 2334, "contributions": 4041, "auteurs": 3602, "collaborateurs": 439, "par_revue": {"gallia": 1600, "gallia_prehistoire": 734}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}}')

PERSONNES_HIST08_22_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': 'c6e671dd06e9bf3110410364244452d306f0c152',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '02d392bafe935edd8a108a4eadd1c2795d8e4382',
 'docs/personnes/index.html': 'd6abbf1ad4c86d58fe03b3f26aa2099dc1f1ee30',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b'}
PERSONNES_HIST08_22_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1648, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1517, "articles": 2334, "contributions": 4041, "auteurs": 3602, "collaborateurs": 439, "par_revue": {"gallia": 1600, "gallia_prehistoire": 734}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}}')

PERSONNES_HIST08_23_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': 'c6e671dd06e9bf3110410364244452d306f0c152',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '4a94d2c5cd54a8243de62503fc0d1fc3012d7d67',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70'}
PERSONNES_HIST08_23_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1648, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1517, "articles": 2334, "contributions": 4041, "auteurs": 3602, "collaborateurs": 439, "par_revue": {"gallia": 1600, "gallia_prehistoire": 734}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.23"}')

# La livraison JASPER initiale reste le témoin historique ; seule la page Personnes évolue.
JASPER_HIST08_23_UI_BLOBS = dict(JASPER_UI_BLOBS)
JASPER_HIST08_23_UI_BLOBS["docs/personnes/index.html"] = PERSONNES_HIST08_23_BLOBS["docs/personnes/index.html"]

PERSONNES_HIST08_24_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': 'be6b934250b780dc76bc171b001a2c69fbb5605e',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '20017beeb6deb6eb7f7647bd386bc09688612332',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c'}
PERSONNES_HIST08_24_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1649, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1518, "articles": 2334, "contributions": 4041, "auteurs": 3602, "collaborateurs": 439, "par_revue": {"gallia": 1600, "gallia_prehistoire": 734}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.24"}')

PERSONNES_HIST08_25_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': 'be6b934250b780dc76bc171b001a2c69fbb5605e',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '65f44daf8b7c18a4f5db9ce114568a03fdc5b265',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532'}
PERSONNES_HIST08_25_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1649, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1518, "articles": 2334, "contributions": 4041, "auteurs": 3602, "collaborateurs": 439, "par_revue": {"gallia": 1600, "gallia_prehistoire": 734}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.25"}')

PERSONNES_HIST08_26_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': 'be6b934250b780dc76bc171b001a2c69fbb5605e',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': 'aa54c49d3ab2a8e17a1b53233e95896938f9775c',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86'}
PERSONNES_HIST08_26_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1649, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1518, "articles": 2334, "contributions": 4041, "auteurs": 3602, "collaborateurs": 439, "par_revue": {"gallia": 1600, "gallia_prehistoire": 734}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.26"}')

PERSONNES_HIST08_27_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': 'be6b934250b780dc76bc171b001a2c69fbb5605e',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '9a66cabdd46bd2f30a4f5343076b785ceb0fd5e8',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3'}
PERSONNES_HIST08_27_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1649, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1518, "articles": 2334, "contributions": 4041, "auteurs": 3602, "collaborateurs": 439, "par_revue": {"gallia": 1600, "gallia_prehistoire": 734}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.27"}')

PERSONNES_HIST08_28_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': 'b15803c4d9c67f41f1b216c174d8d843472f34d8',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '30a6c0db525963d4e69a35703205b248548da48e',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98'}
PERSONNES_HIST08_28_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1689, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1558, "articles": 2361, "contributions": 4081, "auteurs": 3641, "collaborateurs": 440, "par_revue": {"gallia": 1620, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.28"}')

PERSONNES_HIST08_29_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': '0f984952a87a26b5b5c4bc38064bd653b3e7f3d7',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': 'dbf0a2cd38a327d58e639d4672678e5da108763f',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db'}
PERSONNES_HIST08_29_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1728, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1597, "articles": 2380, "contributions": 4120, "auteurs": 3677, "collaborateurs": 443, "par_revue": {"gallia": 1639, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.29"}')

PERSONNES_HIST08_30_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': '24bdde7a0c90a195b66ee3046d17eeae79f881e2',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': 'e7e662322d65cd9847f51a91f72b455f6ba9d00f',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3'}
PERSONNES_HIST08_30_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1767, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1636, "articles": 2398, "contributions": 4159, "auteurs": 3710, "collaborateurs": 449, "par_revue": {"gallia": 1657, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.30"}')

PERSONNES_HIST08_31_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': '14d6d514987eab811ae01f6823e6e9a8a9eff1ba',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '7664fe9306041e035f8e38fa4f5ed304960f3dcf',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3',
 'recette/personnes/HIST08_31_LOT38.tsv': '1346c48908e21f710d3434202d1c6aba9507dabd',
 'recette/personnes/HIST08_31_notes.md': '352730c9135aae74bce124d257c798839c2d03ef'}
PERSONNES_HIST08_31_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1805, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1674, "articles": 2418, "contributions": 4197, "auteurs": 3745, "collaborateurs": 452, "par_revue": {"gallia": 1677, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.31"}')

PERSONNES_HIST08_32_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': '61abd207e4c02eb320d5dfdf56840b742a94ebe1',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '9e2c0aab445bcb51863ba77988141d325e595f01',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3',
 'recette/personnes/HIST08_31_LOT38.tsv': '1346c48908e21f710d3434202d1c6aba9507dabd',
 'recette/personnes/HIST08_31_notes.md': '352730c9135aae74bce124d257c798839c2d03ef',
 'recette/personnes/HIST08_32_LOT39.tsv': '48ff63252fd6a734a5bc7a4eacca006567779d30',
 'recette/personnes/HIST08_32_arbitrages.tsv': 'e4fe9de1452e85afb90c830511ab441c3ba32b4f',
 'recette/personnes/HIST08_32_notes.md': '6c6342035759a1db8ab24b42d7d706ff1652d6cd'}
PERSONNES_HIST08_32_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1844, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1713, "articles": 2434, "contributions": 4235, "auteurs": 3783, "collaborateurs": 452, "par_revue": {"gallia": 1693, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.32"}')

PERSONNES_HIST08_33_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': '8b01dc2615abc26cc33bc678d8b7da804cb9f3e7',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '471b13d5a0d9ca3d80a0c6446fd9e791a5e043e8',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3',
 'recette/personnes/HIST08_31_LOT38.tsv': '1346c48908e21f710d3434202d1c6aba9507dabd',
 'recette/personnes/HIST08_31_notes.md': '352730c9135aae74bce124d257c798839c2d03ef',
 'recette/personnes/HIST08_32_LOT39.tsv': '48ff63252fd6a734a5bc7a4eacca006567779d30',
 'recette/personnes/HIST08_32_arbitrages.tsv': 'e4fe9de1452e85afb90c830511ab441c3ba32b4f',
 'recette/personnes/HIST08_32_notes.md': '6c6342035759a1db8ab24b42d7d706ff1652d6cd',
 'recette/personnes/HIST08_33_LOT40.tsv': 'a565a1db9316f701ed61beb87d0d29d0f3369db8',
 'recette/personnes/HIST08_33_arbitrages.tsv': '7d2ad4b8ac42d8c3d27c3745fde599ecff47e2fe',
 'recette/personnes/HIST08_33_notes.md': '29f5c8e64bd838146571d51181ea2ff36dcd8d0c'}
PERSONNES_HIST08_33_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1884, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026", "autorites_reliees": 1753, "articles": 2434, "contributions": 4275, "auteurs": 3823, "collaborateurs": 452, "par_revue": {"gallia": 1693, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.33"}')

PERSONNES_HIST08_34_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': '46c7e4aa18b26a14f2a3dfd2c1f5177e5a6ef4a6',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': 'c52f18da4e90092eef6b873a7a7128d2701dd9e6',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3',
 'recette/personnes/HIST08_31_LOT38.tsv': '1346c48908e21f710d3434202d1c6aba9507dabd',
 'recette/personnes/HIST08_31_notes.md': '352730c9135aae74bce124d257c798839c2d03ef',
 'recette/personnes/HIST08_32_LOT39.tsv': '48ff63252fd6a734a5bc7a4eacca006567779d30',
 'recette/personnes/HIST08_32_arbitrages.tsv': 'e4fe9de1452e85afb90c830511ab441c3ba32b4f',
 'recette/personnes/HIST08_32_notes.md': '6c6342035759a1db8ab24b42d7d706ff1652d6cd',
 'recette/personnes/HIST08_33_LOT40.tsv': 'a565a1db9316f701ed61beb87d0d29d0f3369db8',
 'recette/personnes/HIST08_33_arbitrages.tsv': '7d2ad4b8ac42d8c3d27c3745fde599ecff47e2fe',
 'recette/personnes/HIST08_33_notes.md': '29f5c8e64bd838146571d51181ea2ff36dcd8d0c',
 'recette/personnes/HIST08_34_LOT40.tsv': '78206c42687fb852bf18465e054c82e177529b87',
 'recette/personnes/HIST08_34_arbitrages.tsv': '2ea35dfdc7a80eabf3353dc648845c9a6f425663',
 'recette/personnes/HIST08_34_hors_heurist.tsv': '3c9dd14bdf88cab08a802bc88ac86d10b3e9421b',
 'recette/personnes/HIST08_34_notes.md': 'dac1384140e5e08ed0deb40575d6600b1015850b'}
PERSONNES_HIST08_34_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1925, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026 ; complément éditorial documenté hors Heurist (HIST08.34)", "autorites_reliees": 1794, "articles": 2434, "contributions": 4316, "auteurs": 3841, "collaborateurs": 475, "par_revue": {"gallia": 1693, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.34"}')

PERSONNES_HIST08_35_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': 'b60d02e8a1016641dc3832e825c0207152cbc298',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '2c115b6bea0747aa2aec24b0057f5e985c71bcdc',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3',
 'recette/personnes/HIST08_31_LOT38.tsv': '1346c48908e21f710d3434202d1c6aba9507dabd',
 'recette/personnes/HIST08_31_notes.md': '352730c9135aae74bce124d257c798839c2d03ef',
 'recette/personnes/HIST08_32_LOT39.tsv': '48ff63252fd6a734a5bc7a4eacca006567779d30',
 'recette/personnes/HIST08_32_arbitrages.tsv': 'e4fe9de1452e85afb90c830511ab441c3ba32b4f',
 'recette/personnes/HIST08_32_notes.md': '6c6342035759a1db8ab24b42d7d706ff1652d6cd',
 'recette/personnes/HIST08_33_LOT40.tsv': 'a565a1db9316f701ed61beb87d0d29d0f3369db8',
 'recette/personnes/HIST08_33_arbitrages.tsv': '7d2ad4b8ac42d8c3d27c3745fde599ecff47e2fe',
 'recette/personnes/HIST08_33_notes.md': '29f5c8e64bd838146571d51181ea2ff36dcd8d0c',
 'recette/personnes/HIST08_34_LOT40.tsv': '78206c42687fb852bf18465e054c82e177529b87',
 'recette/personnes/HIST08_34_arbitrages.tsv': '2ea35dfdc7a80eabf3353dc648845c9a6f425663',
 'recette/personnes/HIST08_34_hors_heurist.tsv': '3c9dd14bdf88cab08a802bc88ac86d10b3e9421b',
 'recette/personnes/HIST08_34_notes.md': 'dac1384140e5e08ed0deb40575d6600b1015850b',
 'recette/personnes/HIST08_35_LOT38.tsv': '5b0e9e2f819ef3e6eeb37fa5a4f137fbecb8607d',
 'recette/personnes/HIST08_35_arbitrages.tsv': '2853b56fa028a7b44ef8f6c5034154f17e13c217',
 'recette/personnes/HIST08_35_notes.md': 'cb8a97dd233af6c8c4a58cf2c60c9b858624531b',
 'recette/personnes/HIST08_35_rangs_resolus.tsv': '7fe75fc27de339ec570e3af0a5688aabc1e63fd3'}
PERSONNES_HIST08_35_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 1963, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026 ; complément éditorial documenté hors Heurist (HIST08.34)", "autorites_reliees": 1832, "articles": 2434, "contributions": 4354, "auteurs": 3860, "collaborateurs": 494, "par_revue": {"gallia": 1693, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.35"}')

PERSONNES_HIST08_36_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': '38c2c59e53f4922c93bc590e1dcc71e4411decd8',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '0a6fd6d68af963727191c772f62b72f651f68092',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3',
 'recette/personnes/HIST08_31_LOT38.tsv': '1346c48908e21f710d3434202d1c6aba9507dabd',
 'recette/personnes/HIST08_31_notes.md': '352730c9135aae74bce124d257c798839c2d03ef',
 'recette/personnes/HIST08_32_LOT39.tsv': '48ff63252fd6a734a5bc7a4eacca006567779d30',
 'recette/personnes/HIST08_32_arbitrages.tsv': 'e4fe9de1452e85afb90c830511ab441c3ba32b4f',
 'recette/personnes/HIST08_32_notes.md': '6c6342035759a1db8ab24b42d7d706ff1652d6cd',
 'recette/personnes/HIST08_33_LOT40.tsv': 'a565a1db9316f701ed61beb87d0d29d0f3369db8',
 'recette/personnes/HIST08_33_arbitrages.tsv': '7d2ad4b8ac42d8c3d27c3745fde599ecff47e2fe',
 'recette/personnes/HIST08_33_notes.md': '29f5c8e64bd838146571d51181ea2ff36dcd8d0c',
 'recette/personnes/HIST08_34_LOT40.tsv': '78206c42687fb852bf18465e054c82e177529b87',
 'recette/personnes/HIST08_34_arbitrages.tsv': '2ea35dfdc7a80eabf3353dc648845c9a6f425663',
 'recette/personnes/HIST08_34_hors_heurist.tsv': '3c9dd14bdf88cab08a802bc88ac86d10b3e9421b',
 'recette/personnes/HIST08_34_notes.md': 'dac1384140e5e08ed0deb40575d6600b1015850b',
 'recette/personnes/HIST08_35_LOT38.tsv': '5b0e9e2f819ef3e6eeb37fa5a4f137fbecb8607d',
 'recette/personnes/HIST08_35_arbitrages.tsv': '2853b56fa028a7b44ef8f6c5034154f17e13c217',
 'recette/personnes/HIST08_35_notes.md': 'cb8a97dd233af6c8c4a58cf2c60c9b858624531b',
 'recette/personnes/HIST08_35_rangs_resolus.tsv': '7fe75fc27de339ec570e3af0a5688aabc1e63fd3',
 'recette/personnes/HIST08_36_LOT39.tsv': '316fbdac60878322a92c183e11b8334a16e1173d',
 'recette/personnes/HIST08_36_arbitrages.tsv': 'ab461cb95416c375ca736d69ac6850b06e6fd30f',
 'recette/personnes/HIST08_36_hors_heurist.tsv': '13b16a8c54a42fe88750e5ae4dae53826b1aee49',
 'recette/personnes/HIST08_36_notes.md': 'f0473f62503b82e9e32ac7b9a3afec463117e97e',
 'recette/personnes/HIST08_36_rangs_resolus.tsv': '82e5a2e1ddf148c58e2b2af1f866686dfe7c2229'}
PERSONNES_HIST08_36_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 2002, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026 ; complément éditorial documenté hors Heurist (HIST08.34)", "autorites_reliees": 1871, "articles": 2434, "contributions": 4395, "auteurs": 3881, "collaborateurs": 514, "par_revue": {"gallia": 1693, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.36"}')

PERSONNES_HIST08_37_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': '1a1f112078845c838aa1d2b79ad4a52ec7efabbd',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': 'fe51d76428b7a085cdc8941055f518b5f8c657a8',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3',
 'recette/personnes/HIST08_31_LOT38.tsv': '1346c48908e21f710d3434202d1c6aba9507dabd',
 'recette/personnes/HIST08_31_notes.md': '352730c9135aae74bce124d257c798839c2d03ef',
 'recette/personnes/HIST08_32_LOT39.tsv': '48ff63252fd6a734a5bc7a4eacca006567779d30',
 'recette/personnes/HIST08_32_arbitrages.tsv': 'e4fe9de1452e85afb90c830511ab441c3ba32b4f',
 'recette/personnes/HIST08_32_notes.md': '6c6342035759a1db8ab24b42d7d706ff1652d6cd',
 'recette/personnes/HIST08_33_LOT40.tsv': 'a565a1db9316f701ed61beb87d0d29d0f3369db8',
 'recette/personnes/HIST08_33_arbitrages.tsv': '7d2ad4b8ac42d8c3d27c3745fde599ecff47e2fe',
 'recette/personnes/HIST08_33_notes.md': '29f5c8e64bd838146571d51181ea2ff36dcd8d0c',
 'recette/personnes/HIST08_34_LOT40.tsv': '78206c42687fb852bf18465e054c82e177529b87',
 'recette/personnes/HIST08_34_arbitrages.tsv': '2ea35dfdc7a80eabf3353dc648845c9a6f425663',
 'recette/personnes/HIST08_34_hors_heurist.tsv': '3c9dd14bdf88cab08a802bc88ac86d10b3e9421b',
 'recette/personnes/HIST08_34_notes.md': 'dac1384140e5e08ed0deb40575d6600b1015850b',
 'recette/personnes/HIST08_35_LOT38.tsv': '5b0e9e2f819ef3e6eeb37fa5a4f137fbecb8607d',
 'recette/personnes/HIST08_35_arbitrages.tsv': '2853b56fa028a7b44ef8f6c5034154f17e13c217',
 'recette/personnes/HIST08_35_notes.md': 'cb8a97dd233af6c8c4a58cf2c60c9b858624531b',
 'recette/personnes/HIST08_35_rangs_resolus.tsv': '7fe75fc27de339ec570e3af0a5688aabc1e63fd3',
 'recette/personnes/HIST08_36_LOT39.tsv': '316fbdac60878322a92c183e11b8334a16e1173d',
 'recette/personnes/HIST08_36_arbitrages.tsv': 'ab461cb95416c375ca736d69ac6850b06e6fd30f',
 'recette/personnes/HIST08_36_hors_heurist.tsv': '13b16a8c54a42fe88750e5ae4dae53826b1aee49',
 'recette/personnes/HIST08_36_notes.md': 'f0473f62503b82e9e32ac7b9a3afec463117e97e',
 'recette/personnes/HIST08_36_rangs_resolus.tsv': '82e5a2e1ddf148c58e2b2af1f866686dfe7c2229',
 'recette/personnes/HIST08_37_LOT39.tsv': 'f1e4e2037cd63f46d484ed2874d519865ec373a7',
 'recette/personnes/HIST08_37_arbitrages.tsv': 'dc89a2daf5177d0be98621c40eb64bf851f80c9d',
 'recette/personnes/HIST08_37_notes.md': 'e2d675200fca96f7d3f99828465cd6b04128bd26',
 'recette/personnes/HIST08_37_rangs_resolus.tsv': '1fcb7813222ae2b33683fad674ec416d89241e2c'}
PERSONNES_HIST08_37_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 2041, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026 ; complément éditorial documenté hors Heurist (HIST08.34)", "autorites_reliees": 1910, "articles": 2434, "contributions": 4434, "auteurs": 3906, "collaborateurs": 528, "par_revue": {"gallia": 1693, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.37"}')

PERSONNES_HIST08_38_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': 'e38666a2756ac0f8ff82a78a2ec7d36e754189cd',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': 'd5c73acf8da44cfa05ba09661a8ee25e8f0e9144',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3',
 'recette/personnes/HIST08_31_LOT38.tsv': '1346c48908e21f710d3434202d1c6aba9507dabd',
 'recette/personnes/HIST08_31_notes.md': '352730c9135aae74bce124d257c798839c2d03ef',
 'recette/personnes/HIST08_32_LOT39.tsv': '48ff63252fd6a734a5bc7a4eacca006567779d30',
 'recette/personnes/HIST08_32_arbitrages.tsv': 'e4fe9de1452e85afb90c830511ab441c3ba32b4f',
 'recette/personnes/HIST08_32_notes.md': '6c6342035759a1db8ab24b42d7d706ff1652d6cd',
 'recette/personnes/HIST08_33_LOT40.tsv': 'a565a1db9316f701ed61beb87d0d29d0f3369db8',
 'recette/personnes/HIST08_33_arbitrages.tsv': '7d2ad4b8ac42d8c3d27c3745fde599ecff47e2fe',
 'recette/personnes/HIST08_33_notes.md': '29f5c8e64bd838146571d51181ea2ff36dcd8d0c',
 'recette/personnes/HIST08_34_LOT40.tsv': '78206c42687fb852bf18465e054c82e177529b87',
 'recette/personnes/HIST08_34_arbitrages.tsv': '2ea35dfdc7a80eabf3353dc648845c9a6f425663',
 'recette/personnes/HIST08_34_hors_heurist.tsv': '3c9dd14bdf88cab08a802bc88ac86d10b3e9421b',
 'recette/personnes/HIST08_34_notes.md': 'dac1384140e5e08ed0deb40575d6600b1015850b',
 'recette/personnes/HIST08_35_LOT38.tsv': '5b0e9e2f819ef3e6eeb37fa5a4f137fbecb8607d',
 'recette/personnes/HIST08_35_arbitrages.tsv': '2853b56fa028a7b44ef8f6c5034154f17e13c217',
 'recette/personnes/HIST08_35_notes.md': 'cb8a97dd233af6c8c4a58cf2c60c9b858624531b',
 'recette/personnes/HIST08_35_rangs_resolus.tsv': '7fe75fc27de339ec570e3af0a5688aabc1e63fd3',
 'recette/personnes/HIST08_36_LOT39.tsv': '316fbdac60878322a92c183e11b8334a16e1173d',
 'recette/personnes/HIST08_36_arbitrages.tsv': 'ab461cb95416c375ca736d69ac6850b06e6fd30f',
 'recette/personnes/HIST08_36_hors_heurist.tsv': '13b16a8c54a42fe88750e5ae4dae53826b1aee49',
 'recette/personnes/HIST08_36_notes.md': 'f0473f62503b82e9e32ac7b9a3afec463117e97e',
 'recette/personnes/HIST08_36_rangs_resolus.tsv': '82e5a2e1ddf148c58e2b2af1f866686dfe7c2229',
 'recette/personnes/HIST08_37_LOT39.tsv': 'f1e4e2037cd63f46d484ed2874d519865ec373a7',
 'recette/personnes/HIST08_37_arbitrages.tsv': 'dc89a2daf5177d0be98621c40eb64bf851f80c9d',
 'recette/personnes/HIST08_37_notes.md': 'e2d675200fca96f7d3f99828465cd6b04128bd26',
 'recette/personnes/HIST08_37_rangs_resolus.tsv': '1fcb7813222ae2b33683fad674ec416d89241e2c',
 'recette/personnes/HIST08_38_LOT40.tsv': 'd7c7040f77232003dde4867fbb825eb141cea1b9',
 'recette/personnes/HIST08_38_arbitrages.tsv': '94018d7dd0189a55e9362cc8edce44a35d555e3d',
 'recette/personnes/HIST08_38_hors_heurist.tsv': '7d2400251ff9809b78080a84c5e88fba92aa13fc',
 'recette/personnes/HIST08_38_notes.md': '373d4aa566682b0bf95c49beb7bbac8dbb5c4794',
 'recette/personnes/HIST08_38_rangs_resolus.tsv': 'da26b2ee4831459dd504c0f78275dbac4af085dd'}
PERSONNES_HIST08_38_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 2081, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026 ; complément éditorial documenté hors Heurist (HIST08.34)", "autorites_reliees": 1950, "articles": 2434, "contributions": 4477, "auteurs": 3937, "collaborateurs": 540, "par_revue": {"gallia": 1693, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.38"}')

PERSONNES_HIST08_39_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': '605996bdaf55b8f13634ff1783830eb7e1bbd82a',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '9f74210b2a5e45e677da054c5abf9c24b16efbfb',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3',
 'recette/personnes/HIST08_31_LOT38.tsv': '1346c48908e21f710d3434202d1c6aba9507dabd',
 'recette/personnes/HIST08_31_notes.md': '352730c9135aae74bce124d257c798839c2d03ef',
 'recette/personnes/HIST08_32_LOT39.tsv': '48ff63252fd6a734a5bc7a4eacca006567779d30',
 'recette/personnes/HIST08_32_arbitrages.tsv': 'e4fe9de1452e85afb90c830511ab441c3ba32b4f',
 'recette/personnes/HIST08_32_notes.md': '6c6342035759a1db8ab24b42d7d706ff1652d6cd',
 'recette/personnes/HIST08_33_LOT40.tsv': 'a565a1db9316f701ed61beb87d0d29d0f3369db8',
 'recette/personnes/HIST08_33_arbitrages.tsv': '7d2ad4b8ac42d8c3d27c3745fde599ecff47e2fe',
 'recette/personnes/HIST08_33_notes.md': '29f5c8e64bd838146571d51181ea2ff36dcd8d0c',
 'recette/personnes/HIST08_34_LOT40.tsv': '78206c42687fb852bf18465e054c82e177529b87',
 'recette/personnes/HIST08_34_arbitrages.tsv': '2ea35dfdc7a80eabf3353dc648845c9a6f425663',
 'recette/personnes/HIST08_34_hors_heurist.tsv': '3c9dd14bdf88cab08a802bc88ac86d10b3e9421b',
 'recette/personnes/HIST08_34_notes.md': 'dac1384140e5e08ed0deb40575d6600b1015850b',
 'recette/personnes/HIST08_35_LOT38.tsv': '5b0e9e2f819ef3e6eeb37fa5a4f137fbecb8607d',
 'recette/personnes/HIST08_35_arbitrages.tsv': '2853b56fa028a7b44ef8f6c5034154f17e13c217',
 'recette/personnes/HIST08_35_notes.md': 'cb8a97dd233af6c8c4a58cf2c60c9b858624531b',
 'recette/personnes/HIST08_35_rangs_resolus.tsv': '7fe75fc27de339ec570e3af0a5688aabc1e63fd3',
 'recette/personnes/HIST08_36_LOT39.tsv': '316fbdac60878322a92c183e11b8334a16e1173d',
 'recette/personnes/HIST08_36_arbitrages.tsv': 'ab461cb95416c375ca736d69ac6850b06e6fd30f',
 'recette/personnes/HIST08_36_hors_heurist.tsv': '13b16a8c54a42fe88750e5ae4dae53826b1aee49',
 'recette/personnes/HIST08_36_notes.md': 'f0473f62503b82e9e32ac7b9a3afec463117e97e',
 'recette/personnes/HIST08_36_rangs_resolus.tsv': '82e5a2e1ddf148c58e2b2af1f866686dfe7c2229',
 'recette/personnes/HIST08_37_LOT39.tsv': 'f1e4e2037cd63f46d484ed2874d519865ec373a7',
 'recette/personnes/HIST08_37_arbitrages.tsv': 'dc89a2daf5177d0be98621c40eb64bf851f80c9d',
 'recette/personnes/HIST08_37_notes.md': 'e2d675200fca96f7d3f99828465cd6b04128bd26',
 'recette/personnes/HIST08_37_rangs_resolus.tsv': '1fcb7813222ae2b33683fad674ec416d89241e2c',
 'recette/personnes/HIST08_38_LOT40.tsv': 'd7c7040f77232003dde4867fbb825eb141cea1b9',
 'recette/personnes/HIST08_38_arbitrages.tsv': '94018d7dd0189a55e9362cc8edce44a35d555e3d',
 'recette/personnes/HIST08_38_hors_heurist.tsv': '7d2400251ff9809b78080a84c5e88fba92aa13fc',
 'recette/personnes/HIST08_38_notes.md': '373d4aa566682b0bf95c49beb7bbac8dbb5c4794',
 'recette/personnes/HIST08_38_rangs_resolus.tsv': 'da26b2ee4831459dd504c0f78275dbac4af085dd',
 'recette/personnes/HIST08_39_LOT40.tsv': '36d3299e3bc3289bfb39564663c422e15d6defd2',
 'recette/personnes/HIST08_39_arbitrages.tsv': '7e7314f82ae3cb36d235d94b854b8edddb8ace60',
 'recette/personnes/HIST08_39_notes.md': '00f8154b646ad38d3455a687ed19de813ab2f2d0',
 'recette/personnes/HIST08_39_rangs_resolus.tsv': '3880ea2d16f0080f5c6bb419b818b55caa1f0a3a',
 'recette/personnes/HIST08_39_titres_corriges.tsv': 'e1f68a60337ad8b5753776489206112c251e20f5'}
PERSONNES_HIST08_39_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 2121, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026 ; complément éditorial documenté hors Heurist (HIST08.34)", "autorites_reliees": 1990, "articles": 2434, "contributions": 4517, "auteurs": 3963, "collaborateurs": 554, "par_revue": {"gallia": 1693, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.39"}')

PERSONNES_HIST08_40_BLOBS = {'docs/assets/personnes-editoriales.js': '95f4c39134f421d0d8c20ed68ad3a06f3e584975',
 'docs/assets/personnes-hist08.js': '79dceb6a4273e5b68104c716a4b7186ab8f9eded',
 'docs/assets/personnes-identifiants/manifest.json': '0de817f302e0c2a0f08b67096937752ef931f4ac',
 'docs/assets/personnes-identifiants/openedition.webp': 'a50959bc67534ddf425dc2ab452f11c4858901a1',
 'docs/assets/personnes-identifiants/wikidata.webp': '61274397996269f541e7e3072e5c8ed52212cb6d',
 'docs/assets/personnes-relations.js': 'ae5eb506b3380d955f21ee1bd633c3358038403f',
 'docs/assets/personnes.css': '99c40dea08bde70f3bb4a26c4b49441625d8cbd9',
 'docs/assets/personnes.js': '5ac9049b04cf17db26113555728113e4a4bef68a',
 'docs/data/personnes-articles.json': '8abefe6c83c3ecc9142a715f612b419ce876fe85',
 'docs/data/personnes-chronologie-adlfi.json': '79516d2e7224a255d0de24c4be73beb96d875cd1',
 'docs/data/personnes-fonctions-complementaires.json': 'fbd33e72b2862d0952a6635c584804c261343f13',
 'docs/data/personnes-fonctions-editoriales.json': '9395008ef9542def43df6c53c5e50291132e88b7',
 'docs/data/personnes-fonctions.json': '8ee775f3eea74f6f3b397222670af7584d646344',
 'docs/data/personnes-relations-institutionnelles.json': 'd58360684504d08e42b046386fe448edff2009ed',
 'docs/data/personnes.json': '98f37157db4d70fc691d73569025e64a4a64c28d',
 'docs/personnes/index.html': 'bea9bc00375b8e7bb4caf7d6ea377356b8bfee5b',
 'docs/schemas/personnes-chronologie-adlfi.schema.json': '835c86f466ce3d6b7a2751d7353568ecad9480ec',
 'docs/schemas/personnes-fonctions-complementaires.schema.json': '2b91c99218a6c285b8b1c1723550ccb0cfcfbe09',
 'docs/schemas/personnes-fonctions.schema.json': 'e73b1566865e8b5ab56721393eaabec25ee489bf',
 'docs/schemas/personnes.schema.json': '31f577e07decb6793a08efc21fd4482a2098b45b',
 'recette/personnes/HIST08_23_ALIGNEMENTS.tsv': '4dba78841c2070458bd5fade82b7c52db5dfb3a6',
 'recette/personnes/HIST08_23_NOMS.tsv': '6672cc7a99980c50a49fc259fb7c8a69b3c31d9b',
 'recette/personnes/HIST08_23_notes.md': '9c54fb47e30266703bb259632730ec080a5d3d70',
 'recette/personnes/HIST08_24_SCISSION.tsv': '94c3498413f84f5e5c7c4cfea56367cbf4e123c9',
 'recette/personnes/HIST08_24_notes.md': '30384ba0d3eb86b1023a70a6d26aabdbaeb9b69c',
 'recette/personnes/HIST08_25_ALIGNEMENTS.tsv': '0b41bf86ea87569ce6f9b30fffc175cc8f232276',
 'recette/personnes/HIST08_25_notes.md': '1da3b68d9b201862b8539b395a9fd3bf43b0b532',
 'recette/personnes/HIST08_26_ALIGNEMENTS.tsv': 'f6b75a8f9599708c002f10478c66a40d6c0c4b34',
 'recette/personnes/HIST08_26_notes.md': '24ee583d7142ba776ddaa998cac4e8497a48fb86',
 'recette/personnes/HIST08_27_ALIGNEMENTS.tsv': 'c150f3b674ddcfdb73a3b96c4289334dc26852c8',
 'recette/personnes/HIST08_27_instruction.tsv': 'd532ea2f27dff04cee6be792d691fd73749e8d34',
 'recette/personnes/HIST08_27_notes.md': 'c9ae1ab7db9612b39a6cbae948e52a6c8fc124a3',
 'recette/personnes/HIST08_28_LOT40.tsv': '572a3f228d03a847c52239533d05011bfcb8d997',
 'recette/personnes/HIST08_28_notes.md': 'f4ae996307473fafa36d7b27fdfcfa0e89323d98',
 'recette/personnes/HIST08_29_LOT39.tsv': 'cd5ed2e5f99d3fbc19fef462399a31c83caf613f',
 'recette/personnes/HIST08_29_notes.md': 'bacb02456413107ea1c8a5553e7f4a34c3b744db',
 'recette/personnes/HIST08_30_LOT39.tsv': '0c745f1f5f84d6787963885721129fce7440d571',
 'recette/personnes/HIST08_30_Pech_IV_rangs.tsv': 'b31dd5db014547d736c3257f5b1b8b5f53fe4315',
 'recette/personnes/HIST08_30_notes.md': '392db9962754a392f0b004068019e5e6f61f75f3',
 'recette/personnes/HIST08_31_LOT38.tsv': '1346c48908e21f710d3434202d1c6aba9507dabd',
 'recette/personnes/HIST08_31_notes.md': '352730c9135aae74bce124d257c798839c2d03ef',
 'recette/personnes/HIST08_32_LOT39.tsv': '48ff63252fd6a734a5bc7a4eacca006567779d30',
 'recette/personnes/HIST08_32_arbitrages.tsv': 'e4fe9de1452e85afb90c830511ab441c3ba32b4f',
 'recette/personnes/HIST08_32_notes.md': '6c6342035759a1db8ab24b42d7d706ff1652d6cd',
 'recette/personnes/HIST08_33_LOT40.tsv': 'a565a1db9316f701ed61beb87d0d29d0f3369db8',
 'recette/personnes/HIST08_33_arbitrages.tsv': '7d2ad4b8ac42d8c3d27c3745fde599ecff47e2fe',
 'recette/personnes/HIST08_33_notes.md': '29f5c8e64bd838146571d51181ea2ff36dcd8d0c',
 'recette/personnes/HIST08_34_LOT40.tsv': '78206c42687fb852bf18465e054c82e177529b87',
 'recette/personnes/HIST08_34_arbitrages.tsv': '2ea35dfdc7a80eabf3353dc648845c9a6f425663',
 'recette/personnes/HIST08_34_hors_heurist.tsv': '3c9dd14bdf88cab08a802bc88ac86d10b3e9421b',
 'recette/personnes/HIST08_34_notes.md': 'dac1384140e5e08ed0deb40575d6600b1015850b',
 'recette/personnes/HIST08_35_LOT38.tsv': '5b0e9e2f819ef3e6eeb37fa5a4f137fbecb8607d',
 'recette/personnes/HIST08_35_arbitrages.tsv': '2853b56fa028a7b44ef8f6c5034154f17e13c217',
 'recette/personnes/HIST08_35_notes.md': 'cb8a97dd233af6c8c4a58cf2c60c9b858624531b',
 'recette/personnes/HIST08_35_rangs_resolus.tsv': '7fe75fc27de339ec570e3af0a5688aabc1e63fd3',
 'recette/personnes/HIST08_36_LOT39.tsv': '316fbdac60878322a92c183e11b8334a16e1173d',
 'recette/personnes/HIST08_36_arbitrages.tsv': 'ab461cb95416c375ca736d69ac6850b06e6fd30f',
 'recette/personnes/HIST08_36_hors_heurist.tsv': '13b16a8c54a42fe88750e5ae4dae53826b1aee49',
 'recette/personnes/HIST08_36_notes.md': 'f0473f62503b82e9e32ac7b9a3afec463117e97e',
 'recette/personnes/HIST08_36_rangs_resolus.tsv': '82e5a2e1ddf148c58e2b2af1f866686dfe7c2229',
 'recette/personnes/HIST08_37_LOT39.tsv': 'f1e4e2037cd63f46d484ed2874d519865ec373a7',
 'recette/personnes/HIST08_37_arbitrages.tsv': 'dc89a2daf5177d0be98621c40eb64bf851f80c9d',
 'recette/personnes/HIST08_37_notes.md': 'e2d675200fca96f7d3f99828465cd6b04128bd26',
 'recette/personnes/HIST08_37_rangs_resolus.tsv': '1fcb7813222ae2b33683fad674ec416d89241e2c',
 'recette/personnes/HIST08_38_LOT40.tsv': 'd7c7040f77232003dde4867fbb825eb141cea1b9',
 'recette/personnes/HIST08_38_arbitrages.tsv': '94018d7dd0189a55e9362cc8edce44a35d555e3d',
 'recette/personnes/HIST08_38_hors_heurist.tsv': '7d2400251ff9809b78080a84c5e88fba92aa13fc',
 'recette/personnes/HIST08_38_notes.md': '373d4aa566682b0bf95c49beb7bbac8dbb5c4794',
 'recette/personnes/HIST08_38_rangs_resolus.tsv': 'da26b2ee4831459dd504c0f78275dbac4af085dd',
 'recette/personnes/HIST08_39_LOT40.tsv': '36d3299e3bc3289bfb39564663c422e15d6defd2',
 'recette/personnes/HIST08_39_arbitrages.tsv': '7e7314f82ae3cb36d235d94b854b8edddb8ace60',
 'recette/personnes/HIST08_39_notes.md': '00f8154b646ad38d3455a687ed19de813ab2f2d0',
 'recette/personnes/HIST08_39_rangs_resolus.tsv': '3880ea2d16f0080f5c6bb419b818b55caa1f0a3a',
 'recette/personnes/HIST08_39_titres_corriges.tsv': 'e1f68a60337ad8b5753776489206112c251e20f5',
 'recette/personnes/HIST08_40_LOT28.tsv': '73bab5968b8dfb1988bb5001ce9d852a6d0b5c86',
 'recette/personnes/HIST08_40_arbitrages.tsv': '05738d62519d38a00d996ae8485354a5c3d466bf',
 'recette/personnes/HIST08_40_notes.md': '2efe5fbf1c0db184083fc7c1f6502b74107e7f0a',
 'recette/personnes/HIST08_40_titres_corriges.tsv': 'e4cc5e36a24648ce4e44bcc027d0c0b87ed8ff46'}
PERSONNES_HIST08_40_MANIFEST = json.loads('{"status": "pilote", "data": "data/personnes.json", "data_schema": "0.8.0", "autorites_validees": 2149, "contributions_adlfi": 1980, "notices_adlfi": 1779, "page": "personnes/", "articles_lies": {"status": "pilote", "data": "data/personnes-articles.json", "data_schema": "0.1.0", "source": "Heurist, export du 27 novembre 2026 ; complément éditorial documenté hors Heurist (HIST08.34)", "autorites_reliees": 2018, "articles": 2434, "contributions": 4545, "auteurs": 3988, "collaborateurs": 557, "par_revue": {"gallia": 1693, "gallia_prehistoire": 741}, "perimetre": "Contributions bibliographiques des auteurs et collaborateurs aux articles ; couverture non exhaustive"}, "fonctions_liees": {"status": "pilote", "data": "data/personnes-fonctions.json", "data_schema": "0.1.0", "sources": 20, "attestations": 473, "autorites_reliees": 110, "perimetre": "Attestations institutionnelles validées, non mandats"}, "fonctions_editoriales": {"status": "pilote", "data": "data/personnes-fonctions-editoriales.json", "data_schema": "0.1.0", "attestations": 552, "mandats": 9, "autorites_reliees": 70, "perimetre": "Gallia, mentions annuelles jusqu’en 2026 et mandats de direction"}, "relations_institutionnelles": {"status": "pilote", "data": "data/personnes-relations-institutionnelles.json", "data_schema": "0.1.0", "relations": 116, "emplois": 66, "affiliations": 50, "autorites_reliees": 59, "organismes_relies": 54}, "fonctions_complementaires": {"status": "pilote", "data": "data/personnes-fonctions-complementaires.json", "data_schema": "0.2.0", "lignes": 237, "autorites_reliees": 178, "directions": 26, "compositions": 211, "perimetre": "Synthèses de consultation CNRA et Inrap ; années attestées et mandatures collectives, non dates individuelles de mandat"}, "chronologie_notices": {"status": "pilote", "data": "data/personnes-chronologie-adlfi.json", "data_schema": "0.2.0", "source": "OpenEdition, extraction OAI-PMH/MODS — titres_soustitres_oai.csv", "source_sha256": "8c138c9ce446f89ba8c5e3b93968615045bccaddf2df32d032736b9a4f7b5dd3", "publication_source_sha256": "098a5300793fb0c1b2a5f57f0d11025efc19e5e057135571a188fe8484525280", "notices": 1779, "operation_dated": 1778, "operation_undated": 1, "perimetre": "Sous-titres OAI et années de terrain (tri par dernière année attestée) ; années de publication conservées séparément"}, "revision_alignements": "HIST08.40"}')

def qualified_personnes_blobs(module):
    if module == PERSONNES_HIST08_40_MANIFEST:
        return PERSONNES_HIST08_40_BLOBS
    if module == PERSONNES_HIST08_39_MANIFEST:
        return PERSONNES_HIST08_39_BLOBS
    if module == PERSONNES_HIST08_38_MANIFEST:
        return PERSONNES_HIST08_38_BLOBS
    if module == PERSONNES_HIST08_37_MANIFEST:
        return PERSONNES_HIST08_37_BLOBS
    if module == PERSONNES_HIST08_36_MANIFEST:
        return PERSONNES_HIST08_36_BLOBS
    if module == PERSONNES_HIST08_35_MANIFEST:
        return PERSONNES_HIST08_35_BLOBS
    if module == PERSONNES_HIST08_34_MANIFEST:
        return PERSONNES_HIST08_34_BLOBS
    if module == PERSONNES_HIST08_33_MANIFEST:
        return PERSONNES_HIST08_33_BLOBS
    if module == PERSONNES_HIST08_32_MANIFEST:
        return PERSONNES_HIST08_32_BLOBS
    if module == PERSONNES_HIST08_31_MANIFEST:
        return PERSONNES_HIST08_31_BLOBS
    if module == PERSONNES_HIST08_30_MANIFEST:
        return PERSONNES_HIST08_30_BLOBS
    if module == PERSONNES_HIST08_29_MANIFEST:
        return PERSONNES_HIST08_29_BLOBS
    if module == PERSONNES_HIST08_28_MANIFEST:
        return PERSONNES_HIST08_28_BLOBS
    if module == PERSONNES_HIST08_27_MANIFEST:
        return PERSONNES_HIST08_27_BLOBS
    if module == PERSONNES_HIST08_26_MANIFEST:
        return PERSONNES_HIST08_26_BLOBS
    if module == PERSONNES_HIST08_25_MANIFEST:
        return PERSONNES_HIST08_25_BLOBS
    if module == PERSONNES_HIST08_24_MANIFEST:
        return PERSONNES_HIST08_24_BLOBS
    if module == PERSONNES_HIST08_23_MANIFEST:
        return PERSONNES_HIST08_23_BLOBS
    if module == PERSONNES_HIST08_22_MANIFEST:
        return PERSONNES_HIST08_22_BLOBS
    if module == PERSONNES_HIST08_18_MANIFEST:
        return PERSONNES_HIST08_18_BLOBS
    if module == PERSONNES_HIST08_MANIFEST:
        return PERSONNES_HIST08_BLOBS
    if module == PERSONNES_HIST07_MANIFEST:
        return PERSONNES_HIST07_BLOBS
    if module == PERSONNES_CA09_MANIFEST:
        return PERSONNES_CA09_BLOBS
    if module == PERSONNES_CA09_ANNUAIRES_MANIFEST:
        return PERSONNES_CA09_ANNUAIRES_BLOBS
    if module == PERSONNES_CA09_HISTORIQUE_MANIFEST:
        return PERSONNES_CA09_HISTORIQUE_BLOBS
    if module == PERSONNES_CA09_1979_1981_MANIFEST:
        return PERSONNES_CA09_1979_1981_BLOBS
    return None


def historical_personnes_file(path):
    return subprocess.check_output(["git", "show", PERSONNES_BASE + ":" + path], cwd=ROOT)


def verify_personnes(ref=None):
    """Autorise uniquement les ressources publiques CA09 exactement qualifiées."""
    def read(path):
        if ref is None:
            return (ROOT / path).read_bytes()
        return subprocess.check_output(["git", "show", ref + ":" + path], cwd=ROOT)
    actual = json.loads(read("docs/data/manifest.json"))["modules"]["personnes"]
    old = json.loads(historical_personnes_file("docs/data/manifest.json"))["modules"]["personnes"]
    if actual == old:
        return set()
    qualified = qualified_personnes_blobs(actual)
    if qualified is None:
        raise ValueError("Manifeste Personnes non qualifié")
    def exists(path):
        if ref is None:
            p = ROOT / path
            return p.exists() or p.is_symlink()
        return subprocess.run(["git", "cat-file", "-e", ref + ":" + path],
                              cwd=ROOT, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode == 0

    hist08 = actual == PERSONNES_HIST08_MANIFEST
    hist08_18 = actual == PERSONNES_HIST08_18_MANIFEST
    hist08_22 = actual == PERSONNES_HIST08_22_MANIFEST
    hist08_23 = actual == PERSONNES_HIST08_23_MANIFEST
    hist08_24 = actual == PERSONNES_HIST08_24_MANIFEST
    hist08_25 = actual == PERSONNES_HIST08_25_MANIFEST
    hist08_26 = actual == PERSONNES_HIST08_26_MANIFEST
    hist08_27 = actual == PERSONNES_HIST08_27_MANIFEST
    hist08_28 = actual == PERSONNES_HIST08_28_MANIFEST
    hist08_29 = actual == PERSONNES_HIST08_29_MANIFEST
    hist08_30 = actual == PERSONNES_HIST08_30_MANIFEST
    hist08_31 = actual == PERSONNES_HIST08_31_MANIFEST
    hist08_32 = actual == PERSONNES_HIST08_32_MANIFEST
    hist08_33 = actual == PERSONNES_HIST08_33_MANIFEST
    hist08_34 = actual == PERSONNES_HIST08_34_MANIFEST
    hist08_35 = actual == PERSONNES_HIST08_35_MANIFEST
    hist08_36 = actual == PERSONNES_HIST08_36_MANIFEST
    hist08_37 = actual == PERSONNES_HIST08_37_MANIFEST
    hist08_38 = actual == PERSONNES_HIST08_38_MANIFEST
    hist08_39 = actual == PERSONNES_HIST08_39_MANIFEST
    hist08_40 = actual == PERSONNES_HIST08_40_MANIFEST
    media01 = hist08 or hist08_18 or hist08_22 or hist08_23 or hist08_24 or hist08_25 or hist08_26 or hist08_27 or hist08_28 or hist08_29 or hist08_30 or hist08_31 or hist08_32 or hist08_33 or hist08_34 or hist08_35 or hist08_36 or hist08_37 or hist08_38 or hist08_39 or hist08_40 or (actual == PERSONNES_HIST07_MANIFEST and any(
        exists(p) for p in PERSONNES_MEDIA01_AUX_BLOBS))
    if media01 and not (hist08 or hist08_18 or hist08_22 or hist08_23 or hist08_24 or hist08_25 or hist08_26 or hist08_27 or hist08_28 or hist08_29 or hist08_30 or hist08_31 or hist08_32 or hist08_33 or hist08_34 or hist08_35 or hist08_36 or hist08_37 or hist08_38 or hist08_39 or hist08_40):
        qualified = PERSONNES_MEDIA01_BLOBS
    checked = dict(qualified)
    if media01:
        checked.update(PERSONNES_MEDIA01_AUX_BLOBS)
    for path, expected in checked.items():
        try:
            raw = read(path)
        except (OSError, subprocess.CalledProcessError) as exc:
            raise ValueError("Ressource Personnes absente : " + path) from exc
        digest = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if (hist08 and path == "docs/personnes/index.html"
                and digest == JASPER_UI_BLOBS[path]):
            # Le témoin HIST08 original et la livraison JASPER restent distincts.
            continue
        if digest != expected:
            raise ValueError("Ressource Personnes non qualifiée : " + path)
    if media01:
        folder = "docs/assets/personnes"
        if ref is None:
            names = []
            for p in (ROOT / folder).iterdir():
                if p.name == ".DS_Store" and p.is_file():
                    continue
                if not p.is_file() or p.is_symlink():
                    raise ValueError("Ressource MEDIA01 non régulière : " + p.name)
                names.append(p.name)
        else:
            names = subprocess.check_output(
                ["git", "ls-tree", "--name-only", ref + ":" + folder],
                cwd=ROOT, text=True).splitlines()
        manifest = json.loads(read(folder + "/manifest.json"))
        people = {p["id"] for p in json.loads(read("docs/data/personnes.json"))["authorities"]}
        verify_media01_inventory(manifest, names, people)
    return set(qualified)


def personnes_original_equal(path, historical):
    """Conserve le témoin ancien et contrôle toute livraison indépendante."""
    if (ROOT / path).read_bytes() == historical:
        return True
    return (path in ("docs/data/personnes.json", "docs/data/personnes-articles.json")
            and historical_personnes_file(path) == historical
            and path in verify_personnes())


def manifest_territoires_equal(actual, expected):
    # Le module Organismes est contrôlé indépendamment et intégralement.
    verify_organismes()
    excluded = {"organismes"}
    if actual["modules"]["personnes"] != expected["modules"]["personnes"]:
        old = json.loads(historical_personnes_file("docs/data/manifest.json"))["modules"]["personnes"]
        if (expected["modules"]["personnes"] != old
                or qualified_personnes_blobs(actual["modules"]["personnes"]) is None
                or not verify_personnes()):
            return False
        excluded.add("personnes")
    def scoped(value):
        return dict(value, modules={k: v for k, v in value["modules"].items()
                                    if k not in excluded})
    return scoped(actual) == scoped(expected)
