#!/usr/bin/env python3
"""G13.1 — inventaire des archives GEOFLA pré-2015, sans reconstruction.
Distingue catalogue, liens, accès aux octets et qualification scientifique.
"""
import argparse
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT=Path(__file__).resolve().parents[2]
API="https://data.geopf.fr/telechargement"
DOC="https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/telechargement/"
LIMIT=50
MAX_PAGES=30
MAX_DOWNLOAD=30_000_000
MAX_FILES=12
PACKAGE_2014="GEOFLA_2-0_DEPARTEMENT_SHP_LAMB93_FXX_2014-12-05"
LEGACY_2014="https://wxs-telechargement.ign.fr/oikr5jryiph0iwhw36053ptm/telechargement/inspire/GEOFLA_THEME-DEPARTEMENTS_2014_"+PACKAGE_2014+"/file/"+PACKAGE_2014+".7z"

def require(ok,msg):
    if not ok:raise ValueError(msg)
def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+"\n")
def fetch(url,accept="application/json"):
    err=None
    for attempt in range(3):
        try:
            time.sleep(.15)
            return urlopen(Request(url,headers={"Accept":accept,"User-Agent":"AdlFI-inventaire-GEOFLA/1.0"}),timeout=45)
        except (HTTPError,URLError,TimeoutError) as e:
            err=e
            if isinstance(e,HTTPError) and e.code in (400,401,403,404,410):break
            time.sleep(2**attempt)
    raise err
def catalogue(url,params,dest,label):
    entries=[];expected=None;records=[]
    try:
        for page in range(1,MAX_PAGES+1):
            q=url+"?"+urlencode({**params,"limit":LIMIT,"page":page})
            with fetch(q) as response:
                raw=response.read(12_000_001)
                require(len(raw)<=12_000_000,"Page trop volumineuse")
                final=response.geturl()
            path=dest/f"{label}-{page:03d}.json"
            path.write_bytes(raw)
            records.append({"url":q,"final_url":final,"file":path.name,"sha256":hashlib.sha256(raw).hexdigest()})
            obj=json.loads(raw)
            current=int(obj["totalentries"]);pages=int(obj["pagecount"])
            if expected is None:expected=current
            require(current==expected,"Catalogue modifié pendant pagination")
            require(int(obj["page"])==page or current==0,"Pagination ignorée")
            rows=obj.get("entry") or []
            require(isinstance(rows,list),"Entrées inattendues")
            entries.extend(rows)
            if page>=pages:break
        else:raise ValueError("Limite de pagination atteinte")
        require(len(entries)==expected,"Effectif incomplet")
        ids=[e.get("id") for e in entries]
        require(None not in ids and len(ids)==len(set(ids)),"Identifiants manquants ou dupliqués")
        return {"status":"CATALOGUE_LU","total":expected,"pages":records,"entries":entries}
    except Exception as e:
        return {"status":"CATALOGUE_NON_VERIFIE","error":str(e),"pages":records,"entries":entries}
def fields(e):
    return {k:e[k] for k in ("id","title","editionDate","editionDateStart","editionDateEnd","zone","format","category","link","content") if k in e}
def dept_candidate(e):
    name=str(e.get("id","")).upper()
    return "DEPARTEMENT" in name or not any(x in name for x in ("COMMUNE","CANTON","ARRONDISSEMENT"))
def official(url,path):
    u=urlsplit(url)
    return u.scheme=="https" and u.hostname=="data.geopf.fr" and u.path.startswith(path) and not u.query and not u.fragment
def download(url,dest,expected_bytes=None):
    row={"url":url,"status":"NON_ACQUIS"}
    try:
        with fetch(url,"application/octet-stream") as response:
            row["http_status"]=response.status;row["final_url"]=response.geturl()
            raw=response.read(MAX_DOWNLOAD+1)
        if len(raw)>MAX_DOWNLOAD:
            row["status"]="VOLUME_SUPERIEUR_AU_BUDGET";return row
        row.update({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
        if expected_bytes is not None:require(len(raw)==int(expected_bytes),"Taille différente du catalogue")
        if raw.startswith(b"7z\xbc\xaf\x27\x1c"):fmt="7z"
        elif raw.startswith(b"PK\x03\x04"):fmt="zip"
        elif raw.startswith(b"\x1f\x8b"):fmt="gzip"
        else:raise ValueError("Signature d'archive non reconnue")
        row.update({"status":"OCTETS_ACQUIS_NON_QUALIFIES","format_detecte":fmt})
        name=Path(urlsplit(url).path).name
        path=dest/name
        if path.exists():path=dest/(row["sha256"][:12]+"-"+name)
        path.write_bytes(raw);row["file"]=path.name
    except Exception as e:
        row["error"]=str(e)
    return row
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",type=Path,required=True);a=parser.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    a.output.mkdir(parents=True)
    metadata=a.output/"catalogue";metadata.mkdir()
    archives=a.output/"archives";archives.mkdir()
    report={"schema":"adlfi.recette.territoires.g13.inventaire.v1","status":"INVENTAIRE_NON_PUBLIABLE","documentation_api":DOC,
        "catalogue_documentaire":"https://www.data.gouv.fr/pages/donnees-geographiques",
        "trace_2014":"https://josm.openstreetmap.de/changeset/30908/osm/applications/editors/josm/plugins/opendata/modules/fr.datagouvfr/src/org/openstreetmap/josm/plugins/opendata/modules/fr/datagouvfr/datasets/administration/GeoFlaHandler.java",
        "cog":"https://www.insee.fr/fr/information/2560452","note_cog":"Fichiers annuels 1999–2026 ; 1997 requiert une instruction indépendante de la nomenclature.",
        "queries":{},"subresources":[],"downloads":[],"limits":{"max_bytes_per_file":MAX_DOWNLOAD,"max_files":MAX_FILES,"max_pages":MAX_PAGES,"historical_boundary_certified":False}}
    base=API+"/resource/GEOFLA"
    # Contrôle positif 2016, puis filtre historique et inventaire non filtré.
    results={}
    for label,params in (("controle-2016",{"editionDateFrom":"2016-01-01","editionDateTo":"2016-12-31"}),
                         ("pre2015",{"editionDateFrom":"1995-01-01","editionDateTo":"2014-12-31"}),("complet",{})):
        result=catalogue(base,params,metadata,label);results[label]=result
        report["queries"][label]={k:v for k,v in result.items() if k!="entries"}
        report["queries"][label]["entries"]=[fields(e) for e in result["entries"]]
    relevant={}
    for e in results["pre2015"]["entries"]+results["complet"]["entries"]:
        date=str(e.get("editionDate",""))
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}",date) and "1995-01-01"<=date<"2015-01-01":
            relevant[e["id"]]=e
    # Toutes les éditions restent dans le catalogue ; seules les ressources
    # départementales ou potentiellement multithématiques sont interrogées au niveau fichier.
    candidates=[];seen=set()
    for i,e in enumerate(sorted(relevant.values(),key=lambda x:x["id"])):
        if not dept_candidate(e):continue
        url=e["id"]
        if not official(url,"/telechargement/resource/GEOFLA/"):continue
        result=catalogue(url,{},metadata,f"sous-ressource-{i:03d}")
        row={"resource":fields(e),**{k:v for k,v in result.items() if k!="entries"},"files":[fields(x) for x in result["entries"]]}
        report["subresources"].append(row)
        for f in result["entries"]:
            for link in f.get("link") or []:
                u=link.get("href","");length=link.get("length")
                if not official(u,"/telechargement/download/GEOFLA/") or u in seen:continue
                seen.add(u)
                if not u.lower().endswith((".7z",".zip",".tar.gz")):continue
                # Priorité aux paquets départementaux métropolitains distincts, pas aux gros paquets communaux.
                if "DEPARTEMENT" in u.upper() and ("FXX" in u.upper() or "LAMB93" in u.upper()) and length is not None and 0<int(length)<=MAX_DOWNLOAD:
                    candidates.append((e["editionDate"],u,int(length)))
    for date,url,size in sorted(candidates,reverse=True)[:MAX_FILES]:
        report["downloads"].append({"edition":date,"source":"LIEN_CATALOGUE",**download(url,archives,size)})
    # Une URL migrée est une hypothèse explicite, pas une ressource attestée.
    if not any(PACKAGE_2014 in d["url"] and d["status"]=="OCTETS_ACQUIS_NON_QUALIFIES" for d in report["downloads"]):
        migrated=API+"/download/GEOFLA/"+PACKAGE_2014+"/"+PACKAGE_2014+".7z"
        for label,url in (("HYPOTHESE_URL_MIGREE",migrated),("LIEN_HISTORIQUE_2014",LEGACY_2014)):
            d=download(url,archives)
            report["downloads"].append({"edition":"2014-12-05","source":label,**d})
            if d["status"]=="OCTETS_ACQUIS_NON_QUALIFIES":break
    report["summary"]={"catalogue_entries_pre2015":len(relevant),"editions":sorted({e["editionDate"] for e in relevant.values()}),
        "subresources_examined":len(report["subresources"]),"archives_acquired":sum(d["status"]=="OCTETS_ACQUIS_NON_QUALIFIES" for d in report["downloads"]),
        "catalogue_status":{k:v["status"] for k,v in report["queries"].items()}}
    report["status"]="INVENTAIRE_EXECUTE_NON_QUALIFIE"
    dump(a.output/"rapport-g13-inventaire.json",report)
    print("G13 synthese",json.dumps({"summary":report["summary"],"downloads":report["downloads"]},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
