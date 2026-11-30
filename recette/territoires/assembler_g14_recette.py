#!/usr/bin/env python3
"""G14.2 : intégration isolée du pilote 2013 et contrôle indépendant des unions.
Ne modifie aucun fichier public dans le dépôt.
"""
import argparse
import copy
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from shapely import coverage_is_valid, union_all
from shapely.geometry import shape
from comparer_g13_cog import cog_table, norm, METRO_EXCLUDE
from reconstruire_g09_fonds_2016 import require, serial

ROOT=Path(__file__).resolve().parents[2]
KEY="g14-cira-2013"
DATE="2013-01-01"
EDITION="2013-11-13"
COUNTS={"departements":96,"regions":22,"cira":6}
PATHS={"departements":"data/lieux-historique/departements-2013.geojson",
       "regions":"data/lieux-historique/regions-2013.geojson",
       "cira":"data/territoires/cira-metropole-reference-2013-CANDIDAT.geojson"}
SHA={"departements":"7d508c3654bdffe3b9791a451d65a608a899fdc2b2582c0510b940eecb071cc1",
     "regions":"d66e452851500c39114da8ef4a3276895408b7ebeb2d8c8c2773ee38a0b3c185",
     "cira":"4cb8813a41b4561c7b6fafd596d5dee5e19d371b59bce5d6cdd2ac0f7e2e4753"}

def read(path):return json.loads(path.read_bytes())
def sha(raw):return hashlib.sha256(raw).hexdigest()
def replace(s,old,new):
    require(s.count(old)==1,"Ancre : "+old)
    return s.replace(old,new,1)
def patch(path,changes):
    s=path.read_text()
    for old,new in changes:s=replace(s,old,new)
    path.write_text(s)

def assemble(folder,site):
    require(not site.exists() and not site.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    proof=read(ROOT/"recette/territoires/rapport-g14-reconstruction-2013.json")["report"]
    require(proof["status"]=="CANDIDATS_NON_PUBLIABLES_QUALIFIES","Qualification")
    old=read(ROOT/"docs/data/territoires/registre.json")
    registry=copy.deepcopy(old)
    require(len(old["bindings"])==66 and len(old["products"])==13,"Registre de départ")
    qualification=read(ROOT/"recette/territoires/qualification-sources-g13.json")
    cog=next(x for x in qualification["cog_sources"] if x["year"]==2013)
    with tempfile.TemporaryDirectory() as td:
        deps,dm=cog_table("https://www.insee.fr/fr/information/2560615",2013,"departements",Path(td))
        regs,rm=cog_table("https://www.insee.fr/fr/information/2560615",2013,"regions",Path(td))
    require(dm["sha256"]==cog["departements"]["sha256"] and rm["sha256"]==cog["regions"]["sha256"],"COG épinglé")
    dep={k:v for k,v in deps.items() if k not in METRO_EXCLUDE}
    reg={k:regs[k] for k in sorted({v["region"] for v in dep.values()})}
    require(len(dep)==96 and len(reg)==22,"Périmètre métropolitain")
    files={};geoms={};props={}
    for level,path in PATHS.items():
        p=proof["products"][level];raw=(folder/p["file"]).read_bytes()
        require(sha(raw)==SHA[level]==p["sha256"] and len(raw)==p["bytes"],"Empreinte "+level)
        fc=json.loads(raw);pr=fc["provenance"]
        require(pr["status"]=="CANDIDAT_NON_PUBLIABLE" and pr["cog_au_premier_janvier"]=="2013" and pr["edition_IGN"]==EDITION and pr["perimetre"]=="France métropolitaine exclusivement" and pr["historical_boundary_certified"] is False,"Provenance "+level)
        key="version_key" if level=="cira" else "code"
        fs={f["properties"][key]:f for f in fc["features"]}
        require(len(fs)==len(fc["features"])==COUNTS[level],"Effectifs "+level)
        geoms[level]={k:shape(f["geometry"]) for k,f in fs.items()}
        props[level]={k:f["properties"] for k,f in fs.items()}
        gs=list(geoms[level].values())
        require(all(g.is_valid and not g.is_empty and g.area>0 and g.geom_type in ("Polygon","MultiPolygon") for g in gs) and coverage_is_valid(gs),"Couverture "+level)
        files[path]=raw
    require(set(props["departements"])==set(dep) and set(props["regions"])==set(reg),"Codes COG")
    for k,p in props["departements"].items():
        require(p["annee"]==2013 and p["nom"]==dep[k]["nom"] and p["code_region_parent"]==dep[k]["region"] and p["nom_region_parent"]==reg[dep[k]["region"]]["nom"] and p["pactols_valide"] is False,"Département "+k)
    for k,p in props["regions"].items():
        codes=sorted(d for d,v in dep.items() if v["region"]==k)
        require(p["annee"]==2013 and p["nom"]==reg[k]["nom"] and p["departements"]==codes and p["pactols_valide"] is False,"Région "+k)
        require(geoms["regions"][k].equals(union_all([geoms["departements"][c] for c in codes])),"Union région "+k)
    versions={v["key"]:v for v in old["versions"] if v["territory_key"].startswith("cira-") and not v["territory_key"].endswith("outre-mer") and v["interval"]["from"]<=DATE and (v["interval"]["to_exclusive"] is None or DATE<v["interval"]["to_exclusive"])}
    ts={t["key"]:t for t in old["territories"]}
    require(set(versions)==set(props["cira"]),"Six versions")
    for k,p in props["cira"].items():
        v=versions[k];t=ts[v["territory_key"]];codes=sorted(m["code"] for m in v["members"])
        ds=sorted(d for d,x in dep.items() if x["region"] in codes)
        require(p["authority_id"]==t["authority_id"] and p["territory_key"]==t["key"] and p["label"]==t["label"] and p["members_cog"]==codes and p["geometry_departments_cog"]==ds and p["valid_from"]==v["interval"]["from"] and p["valid_to_exclusive"]==v["interval"]["to_exclusive"] and p["geometry_reference_date"]==DATE and p["geometry_edition"]==EDITION,"CIRA "+k)
        g=geoms["cira"][k]
        require(g.equals(union_all([geoms["departements"][d] for d in ds])) and g.equals(union_all([geoms["regions"][c] for c in codes])),"Union CIRA "+k)
    u=union_all(list(geoms["departements"].values()))
    for level in ("regions","cira"):require(u.equals(union_all(list(geoms[level].values()))),"Union commune "+level)
    registry["products"].append({"key":KEY,"file":Path(PATHS["cira"]).name,"reference_date":DATE,"edition":EDITION,"edition_precision":"day","versions":sorted(versions),"sha256":SHA["cira"],"bytes":proof["products"]["cira"]["bytes"],"status":"CANDIDAT_NON_PUBLIABLE"})
    for k in sorted(versions):
        registry["bindings"].append({"version_key":k,"product_key":KEY,"reference_date":DATE,"geometry_edition":EDITION,"geometry_edition_precision":"day","geometry_status":"contour_cartographique_de_reference","historical_boundary_certified":False})
    require(len(registry["bindings"])==72 and len(registry["products"])==14,"Effectifs registre")
    require(all(registry[k]==v for k,v in old.items() if k not in ("bindings","products")),"Registre institutionnel")
    shutil.copytree(ROOT/"docs",site)
    for path,raw in files.items():
        require(not (site/path).exists(),"Écrasement "+path)
        (site/path).write_bytes(raw)
    (site/"data/territoires/registre.json").write_bytes(serial(registry))
    entries=[]
    for level in ("regions","departements"):
        for k,p in sorted(props[level].items()):
            # Conserver mots et espaces pour le moteur de recherche existant.
            import unicodedata
            name="".join(c for c in unicodedata.normalize("NFD",p["nom"].lower()) if not unicodedata.combining(c))
            entries.append({"kind":"admin","code":k,"year":2013,"level":p["niveau"],"label":p["nom"],"champs":sorted({name,k.lower(),norm(p["nom"])})})
    (site/"data/lieux-historique/index-geofla-anciens.json").write_bytes(serial({"schema":"adlfi.lieux.admin.index_geofla_anciens.v1","annees":[2013],"nouvelles_correspondances_pactols":0,"entries":entries}))
    patch(site/"assets/lieux-multiechelon.js",[
        ("edition_IGN:{'2015'","edition_IGN:{'2013':'2013-11-13','2015'"),
        ("source_COG:{'2015'","source_COG:{'2013':'https://www.insee.fr/fr/information/2560615','2015'"),
        ("new Set([2015,2016,...ANNEES_QUALIFIEES,2026])","new Set([2013,2015,2016,...ANNEES_QUALIFIEES,2026])"),
        ("async function layerFor(y,l){","""function validateAdminGeofla(index){
 if(index.schema!=='adlfi.lieux.admin.index_geofla_anciens.v1'||JSON.stringify(index.annees)!=='[2013]'||index.nouvelles_correspondances_pactols!==0||index.entries?.length!==118)throw Error('Index GEOFLA ancien incompatible');
 const seen=new Set(),counts={region:0,departement:0};
 for(const e of index.entries){
   const k=e.level+'/'+e.code;
   if(e.kind!=='admin'||e.year!==2013||!Object.hasOwn(counts,e.level)||!e.code||!e.label||!e.champs?.length||seen.has(k))throw Error('Entrée GEOFLA ancienne invalide');
   seen.add(k);counts[e.level]++;
 }
 if(counts.region!==22||counts.departement!==96)throw Error('Effectifs GEOFLA anciens');
}
async function layerFor(y,l){"""),
        ("(y===2015?22:13)","(y===2015||y===2013?22:13)"),
        ("         (fc.provenance?.schema!=='adlfi.lieux.contours.historiques.v1'||","""         y===2013?
         (fc.provenance?.schema!=='adlfi.lieux.contours.annuels.v1'||fc.provenance?.edition_IGN!=='2013-11-13'||
          fc.provenance?.perimetre!=='France métropolitaine exclusivement'||fc.provenance?.generalisation_m!==100||
          fc.provenance?.historical_boundary_certified!==false):
         (fc.provenance?.schema!=='adlfi.lieux.contours.historiques.v1'||"""),
        ("indexPonts,indexOutremer,","indexPonts,indexGeofla,indexOutremer,"),
        ("loadJSON(ROOT+'lieux-historique/index-ponts.json'),","loadJSON(ROOT+'lieux-historique/index-ponts.json'),\n   loadJSON(ROOT+'lieux-historique/index-geofla-anciens.json'),"),
        ("validateAdminPonts(indexPonts);","validateAdminPonts(indexPonts);validateAdminGeofla(indexGeofla);"),
        ("indexPonts.entries,autresCOG,","indexPonts.entries,indexGeofla.entries,autresCOG,"),
        ("       ' · IGN GEOFLA '+geo.edition_IGN[String(y)]+', généralisation à 100 m (affichage seulement).');","       ' · IGN GEOFLA '+geo.edition_IGN[String(y)]+', généralisation à 100 m (affichage seulement).'+(y===2013?' France métropolitaine exclusivement ; aucun fond administratif ultramarin de 2013 qualifié.':''));"),
        ("const refYear=y<2015?2015:","const refYear=y<2015?2015:"),
    ])
    patch(site/"assets/territoires.js",[
      ("registre.json?v=20261130-g11","registre.json?v=g14-recette"),
      ("     else if(year>=1995&&year<=2017)","     else if(year===2013)msg+=' CIRA métropolitaines : contours IGN du 13 novembre 2013, issus du même fond administratif métropolitain. ';\n     else if(year>=1995&&year<=2017)")
    ])
    patch(site/"lieux/index.html",[
      ("territoires.js?v=20261130-g11","territoires.js?v=g14-recette"),
      ("lieux-multiechelon.js?v=20261130-g11","lieux-multiechelon.js?v=g14-recette"),
      ("Couches métropolitaines 2015 et 2016","Couches métropolitaines 2013, 2015 et 2016"),
      ("IGN GEOFLA 2015/2016","IGN GEOFLA 2013/2015/2016"),
      ("(ou 2015 avant 2015 ; 2026 pour les communes)","(ou le repère initial 2015 pour les années antérieures non couvertes ; 2026 pour les communes)")
    ])
    print("G14 assemblage OK : 124 géométries, 118 entrées administratives, 72 associations, 14 produits ; versions et repères des autres années inchangés.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--site",type=Path,required=True);a=p.parse_args();assemble(a.input,a.site)
if __name__=="__main__":main()
