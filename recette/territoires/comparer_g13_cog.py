#!/usr/bin/env python3
"""G13.3 : concordances COG et instruction des CRS manquants.
Aucune attribution de CRS ni reconstruction : les hypothèses restent des diagnostics.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import statistics
import tempfile
import time
from urllib.error import HTTPError, URLError
import unicodedata
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup
import geopandas as gpd
from pyproj import CRS, Transformer
from py7zr import SevenZipFile
from diagnostiquer_g13_geofla import ROOT, SOURCES, acquire, require, dump

INDEX="https://www.insee.fr/fr/information/2560452"
METRO_EXCLUDE={"971","972","973","974","975","976","977","978"}
MISSING={2001,2002,2003}

# Liens individuels vérifiés sur l'index officiel Insee le 30 novembre 2026.
# Ne pas dépendre du téléchargement de la page HTML générale pour lancer la recette.
COG_PAGE_IDS={1999:2560686,2000:2560681,2001:2560676,2002:2560671,
              2003:2560666,2004:2560661,2005:2560656,2006:2560651,
              2007:2560646,2008:2560640,2009:2560635,2010:2560630,
              2011:2560625,2012:2560620,2013:2560615}

def fetch(url,max_bytes=5_000_000):
    require(urlsplit(url).hostname=="www.insee.fr" and urlsplit(url).scheme=="https","URL Insee")
    error=None
    for attempt in range(4):
        try:
            with urlopen(Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; AdlFI-GEOFLA/1.0)","Accept":"*/*"}),timeout=45) as r:
                raw=r.read(max_bytes+1)
                require(len(raw)<=max_bytes,"Budget Insee")
                return raw,r.geturl()
        except (HTTPError,URLError,TimeoutError) as e:
            error=e
            if isinstance(e,HTTPError) and e.code in (400,401,403,404,410):break
            if attempt<3:time.sleep(2**attempt)
    raise error

def catalogue():
    result={y:f"https://www.insee.fr/fr/information/{ident}" for y,ident in COG_PAGE_IDS.items()}
    require(set(result)==set(range(1999,2014)),"Périmètre des pages COG")
    return result

def cog_table(page,y,kind,folder):
    name=("depts" if kind=="departements" else "reg")+str(y)+"-txt.zip"
    # Le chemin des ZIP suit la convention Insee attestée (dont les liens 2013).
    # Télécharger d'abord le fichier, puis si nécessaire vérifier le lien sur la page annuelle.
    url=f"https://www.insee.fr/fr/statistiques/fichier/{COG_PAGE_IDS[y]}/{name}"
    try:
        data,final=fetch(url)
        require(zipfile.is_zipfile(io.BytesIO(data)),"Réponse non ZIP")
    except (HTTPError,URLError,TimeoutError,ValueError):
        raw,final=fetch(page)
        soup=BeautifulSoup(raw,"html.parser")
        links={urljoin(final,a["href"]) for a in soup.find_all("a",href=True) if Path(urlsplit(a["href"]).path).name.lower()==name}
        require(len(links)==1,"Lien COG "+name)
        url=links.pop()
        data,final=fetch(url)
        require(zipfile.is_zipfile(io.BytesIO(data)),"Réponse non ZIP")
    (folder/name).write_bytes(data)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        members=[n for n in z.namelist() if Path(n).name.lower()==name.replace("-txt.zip",".txt")]
        require(len(members)==1,"Membre "+name)
        member=members[0];blob=z.read(member)
    for enc in ("utf-8-sig","latin-1"):
        try:txt=blob.decode(enc);break
        except UnicodeDecodeError:continue
    reader=csv.DictReader(io.StringIO(txt),delimiter="\t")
    rows={}
    for r in reader:
        v={str(k).strip().upper():str(val or "").strip() for k,val in r.items()}
        reg=v.get("REGION") or v.get("REG")
        code=v.get("DEP") if kind=="departements" else reg
        nom=v.get("NCCENR") or v.get("LIBELLE")
        require(bool(code and reg and nom) and code not in rows,"Code COG manquant ou dupliqué")
        rows[code]={"region":reg,"nom":nom}
    return rows,{"url":url,"page":page,"sha256":hashlib.sha256(data).hexdigest(),"member":member,"member_sha256":hashlib.sha256(blob).hexdigest(),"encoding":enc,"count":len(rows)}

def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD",str(s).casefold()) if c.isalnum() and not unicodedata.combining(c))

def read_source(path,year):
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        with SevenZipFile(path,"r") as arc:
            names=arc.getnames()
            require(all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts for n in names),"Chemins archive")
            candidates=[n for n in names if PurePosixPath(n).name.upper()=="DEPARTEMENT.SHP"]
            require(len(candidates)==1,"Couche départementale")
            shp=candidates[0];stem=shp[:-4].casefold()
            targets=[x for x in names if x.rsplit(".",1)[0].casefold()==stem and x.lower().endswith((".shp",".shx",".dbf",".prj",".cpg"))]
            docs=[i.filename for i in arc.list() if not i.is_directory and i.filename.lower().endswith((".txt",".xml",".prj",".html",".htm")) and i.uncompressed is not None and i.uncompressed<=500_000 and re.search(r"projection|metad|readme|lisez|descript|geofla|\.prj$",i.filename,re.I)]
            if year in MISSING:targets+=docs[:60]
            arc.extract(path=root,targets=sorted(set(targets)))
        frame=gpd.read_file(root/shp)
        require(len(frame)==96 and {"CODE_DEPT","CODE_REG","NOM_DEPT","NOM_REGION"}<=set(frame.columns),"Structure IGN")
        attrs={};centers={}
        for row in frame.itertuples():
            code=str(row.CODE_DEPT).strip();region=str(row.CODE_REG).strip()
            require(code and region and code not in attrs,"Code IGN")
            attrs[code]={"region":region,"nom":str(row.NOM_DEPT),"region_nom":str(row.NOM_REGION)}
            c=row.geometry.centroid;centers[code]=(c.x,c.y)
        metadata=[]
        if year in MISSING:
            for n in sorted(set(docs[:60])|{n for n in targets if n.lower().endswith(".prj")}):
                b=(root/n).read_bytes()
                txt=b.decode("utf-8",errors="replace")
                if "\ufffd" in txt:txt=b.decode("latin-1")
                matches=[l.strip()[:500] for l in txt.splitlines() if re.search(r"lambert|27572|2154|NTF|RGF93|projection",l,re.I)]
                if matches:metadata.append({"file":n,"sha256":hashlib.sha256(b).hexdigest(),"excerpts":matches[:30]})
        return attrs,centers,frame.crs,{"path":shp,"projection_sidecars":[n for n in targets if n.lower().endswith(".prj")],"metadata_candidates":docs if year in MISSING else [],"metadata_excerpts":metadata,"bounds":list(map(float,frame.total_bounds))}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    a.output.mkdir(parents=True);folder=a.output/"cog";folder.mkdir()
    pages=catalogue();dump(folder/"pages-cog-verifiees.json",pages)
    src=json.loads(SOURCES.read_bytes())
    registry=json.loads((ROOT/"docs/data/territoires/registre.json").read_bytes())
    versions=[v for v in registry["versions"] if v["territory_key"].startswith("cira-") and not v["territory_key"].endswith("outre-mer")]
    require(len(versions)==6,"Six CIRA")
    groups={v["key"]:{m["code"] for m in v["members"]} for v in versions}
    report={"schema":"adlfi.recette.territoires.g13.cog.v1","status":"DIAGNOSTIC_NON_PUBLIABLE","cog_index":INDEX,"cog_pages":pages,"source_manifest_sha256":hashlib.sha256(SOURCES.read_bytes()).hexdigest(),"years":[],"projection_hypotheses":[]}
    points={};crs_by_year={}
    with tempfile.TemporaryDirectory() as td:
        for s in src["archives"]:
            y=s["year"];r={"year":y,"edition":s["edition"],"archive_sha256":s["sha256"],"status":"NON_QUALIFIE"}
            try:
                path,sha=acquire(s,Path(td))
                attrs,centers,crs,meta=read_source(path,y);path.unlink()
                points[y]=centers;crs_by_year[y]=crs
                r.update({"ign":attrs,"crs":str(crs) if crs is not None else None,"epsg":crs.to_epsg() if crs is not None else None,"source_metadata":meta})
                if y<1999:r["status"]="COG_ANNUEL_NON_DISPONIBLE"
                else:
                    dep,dm=cog_table(pages[y],y,"departements",folder)
                    reg,rm=cog_table(pages[y],y,"regions",folder)
                    metro={k:v for k,v in dep.items() if k not in METRO_EXCLUDE}
                    metro_regions={v["region"] for v in metro.values()}
                    require(len(metro)==96 and len(metro_regions)==22 and metro_regions<=set(reg),"Effectifs COG")
                    r["cog_sources"]={"departements":dm,"regions":rm};r["cog_metropole"]={"departements":metro,"regions":{k:reg[k] for k in sorted(metro_regions)}}
                    r["codes_missing_ign"]=sorted(set(metro)-set(attrs));r["codes_extra_ign"]=sorted(set(attrs)-set(metro))
                    r["parent_differences"]=[{"code":k,"ign":attrs[k]["region"],"cog":metro[k]["region"]} for k in sorted(set(metro)&set(attrs)) if attrs[k]["region"]!=metro[k]["region"]]
                    r["name_differences"]=[{"code":k,"ign":attrs[k]["nom"],"cog":metro[k]["nom"]} for k in sorted(set(metro)&set(attrs)) if norm(attrs[k]["nom"])!=norm(metro[k]["nom"])]
                    r["region_name_differences"]=[{"code":k,"ign":sorted({v["region_nom"] for v in attrs.values() if v["region"]==k}),"cog":reg[k]["nom"]} for k in sorted(metro_regions) if {norm(v["region_nom"]) for v in attrs.values() if v["region"]==k}!={norm(reg[k]["nom"])}]
                    r["ctra_groups_not_used"]=False
                    r["cira_departments"]={k:sorted(d for d,v in metro.items() if v["region"] in codes) for k,codes in groups.items()}
                    require(sorted(d for ds in r["cira_departments"].values() for d in ds)==sorted(metro),"Partition CIRA")
                    r["status"]="COG_CONCORDANT" if not any(r[k] for k in ("codes_missing_ign","codes_extra_ign","parent_differences")) else "DIVERGENCES_COG"
            except Exception as e:r["error"]=str(e)
            report["years"].append(r)
            dump(a.output/"rapport-g13-cog.json",report)
            print("G13 COG",json.dumps({k:r.get(k) for k in ("year","status","epsg","codes_missing_ign","codes_extra_ign","parent_differences","name_differences","region_name_differences","error")},ensure_ascii=False),flush=True)
    # Comparaison de centroïdes avec deux sources voisines attestées.
    # Il ne s'agit pas d'une preuve documentaire de CRS : aucune assignation n'est effectuée.
    for y in sorted(MISSING):
        if y not in points:continue
        for epsg in (2154,27572):
            transformer=Transformer.from_crs(epsg,2154,always_xy=True)
            test={k:transformer.transform(*p) for k,p in points[y].items()}
            for ref in (2000,2004):
                if ref not in points or crs_by_year[ref] is None:continue
                t=Transformer.from_crs(crs_by_year[ref],2154,always_xy=True)
                distances=[]
                for k,xy in points[ref].items():
                    if k not in test:continue
                    a0,b0=t.transform(*xy);a1,b1=test[k]
                    distances.append(((a0-a1)**2+(b0-b1)**2)**.5)
                report["projection_hypotheses"].append({"year":y,"hypothesis_epsg":epsg,"comparison_year":ref,"count":len(distances),"median_centroid_distance_m":statistics.median(distances),"max_centroid_distance_m":max(distances),"status":"HYPOTHESE_NON_VALIDEE"})
    report["summary"]={"cog_concordant":[r["year"] for r in report["years"] if r["status"]=="COG_CONCORDANT"],"crs_missing":[r["year"] for r in report["years"] if "crs" in r and r["crs"] is None],"cog_unavailable":[r["year"] for r in report["years"] if r["status"]=="COG_ANNUEL_NON_DISPONIBLE"],"errors":[{"year":r["year"],"error":r["error"]} for r in report["years"] if "error" in r]}
    report["status"]="DIAGNOSTIC_ACHEVE_NON_PUBLIABLE"
    dump(a.output/"rapport-g13-cog.json",report)
    print("G13.3 synthese",json.dumps({"summary":report["summary"],"projection_hypotheses":report["projection_hypotheses"]},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
