#!/usr/bin/env python3
"""G12.1 : audit indépendant des fichiers effectivement publiés après G11.
Aucune réparation ; les anomalies éventuelles sont consignées, pas masquées.
"""
import argparse
import gzip
import hashlib
import itertools
import json
import subprocess
from collections import Counter
from pathlib import Path
import shapely
from shapely import coverage_is_valid, union_all, STRtree
from shapely.geometry import shape
from shapely.validation import explain_validity

ROOT=Path(__file__).resolve().parents[2]
BASE="01fdad9e3ec64986b88b01404454955b50b7fc78"
REG="docs/data/territoires/registre.json"
MAN="docs/data/manifest.json"
DROM={"01","02","03","04","06"}
METRO_DEP_EXCLUDE={"971","972","973","974","976"}

def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):
    raw=(ROOT/path).read_bytes()
    ref=subprocess.check_output(["git","show",BASE+":"+path],cwd=ROOT)
    require(raw==ref,"Source différente du jalon G11 : "+path)
    return json.loads(raw),{"path":path,"bytes":len(raw),"gzip_bytes":len(gzip.compress(raw,compresslevel=9,mtime=0)),"sha256":sha(raw)}
def features(fc,key):
    require(fc["type"]=="FeatureCollection","FeatureCollection")
    rows={f["properties"][key]:(f["properties"],shape(f["geometry"])) for f in fc["features"]}
    require(len(rows)==len(fc["features"]),"Identifiants dupliqués")
    return rows
def quality(rows,check_coverage=True):
    gs={k:g for k,(p,g) in rows.items()}
    invalid={k:explain_validity(g) for k,g in gs.items() if not g.is_valid or g.is_empty or g.geom_type not in ("Polygon","MultiPolygon") or g.area<=0}
    overlaps=[];edges=None
    if not invalid and check_coverage:
        keys=sorted(gs);geoms=[gs[k] for k in keys];tree=STRtree(geoms)
        for i,g in enumerate(geoms):
            for j in sorted(map(int,tree.query(g,predicate="intersects"))):
                if j<=i:continue
                ar=g.intersection(geoms[j]).area
                if ar>0:overlaps.append({"a":keys[i],"b":keys[j],"area_deg2":ar})
        edges=bool(coverage_is_valid(geoms))
    return {"count":len(gs),"invalid":invalid,"coverage_edges_valid":edges,"overlaps":overlaps}
def compare(g,gs):
    gs=list(gs)
    if not gs or not g.is_valid or any(not x.is_valid or x.is_empty for x in gs):return {"equals":False,"status":"NON_COMPARABLE"}
    u=union_all(gs)
    return {"equals":bool(g.equals(u)),"difference_deg2":g.symmetric_difference(u).area}
def active(r,y):
    date=f"{y}-01-01"
    return {v["key"]:v for v in r["versions"] if v["interval"]["from"]<=date and (v["interval"]["to_exclusive"] is None or date<v["interval"]["to_exclusive"])}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to((ROOT/"docs").resolve()),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    a.output.mkdir(parents=True)
    r,rm=load(REG);m,mm=load(MAN);e=m["modules"]["lieux"]["ressorts_archeologiques"]
    vs={v["key"]:v for v in r["versions"]};ts={t["key"]:t for t in r["territories"]}
    ps={p["key"]:p for p in r["products"]};bs={(b["version_key"],b["reference_date"]):b for b in r["bindings"]}
    require(len(ts)==len(r["territories"])==13 and len(vs)==len(r["versions"])==14 and len(bs)==len(r["bindings"])==66 and len(ps)==len(r["products"])==13,"Effectifs G11")
    require(e["associations_geometriques"]==len(bs) and e["geometries"]==["data/territoires/"+p["file"] for p in r["products"]],"Manifeste")
    require(e["millesimes_geometriques"]==list(range(2015,2027)),"Série")
    require(e["historical_boundary_certified"] is False,"Statut historique")
    report={"schema":"adlfi.recette.territoires.g12.audit.v1","status":"DIAGNOSTIC_NON_PUBLIABLE","base_commit":BASE,"registry":rm,"manifest":mm,"years":[],"products":[],"findings":[],"annual_selection":[],"documentary_reservations":r["documentary_reservations"],"unit_note":"degrés carrés : indicateur topologique, non mesure de surface physique","shapely":shapely.__version__,"geos":shapely.geos_version_string}
    findings=report["findings"]
    def flag(ok,where,detail):
        if not ok:findings.append({"scope":where,"detail":detail})
    def check_quality(q,where,coverage=True):
        flag(not q["invalid"],where,{"invalid":q["invalid"]})
        if coverage:flag(q["coverage_edges_valid"] is True and not q["overlaps"],where,{"coverage_edges_valid":q["coverage_edges_valid"],"overlaps":q["overlaps"]})
    deps={};regs={}
    for y in range(2015,2027):
        arow={"year":y}
        for level,dest in (("departements",deps),("regions",regs)):
            path=f"docs/data/lieux-historique/{level}-{y}.geojson";fc,meta=load(path)
            require(str(fc["provenance"]["cog_au_premier_janvier"])==str(y),"Millésime "+path)
            rows=features(fc,"code");dest[y]=rows
            expected=(96 if y<=2016 else 101) if level=="departements" else (22 if y==2015 else 13 if y==2016 else 18)
            require(len(rows)==expected,"Effectif "+path)
            require(all(p["annee"]==y and p["niveau"]==("departement" if level=="departements" else "region") for p,g in rows.values()),"Identité "+path)
            q=quality(rows);check_quality(q,path)
            arow[level]={**meta,**q}
        dep=deps[y];reg=regs[y]
        groups={k:p["departements"] for k,(p,g) in reg.items()}
        require(sorted(c for cs in groups.values() for c in cs)==sorted(dep),"Partition régionale "+str(y))
        require(all(dep[c][0]["code_region_parent"]==k for k,cs in groups.items() for c in cs),"Rattachements "+str(y))
        differences={k:compare(g,(dep[c][1] for c in groups[k])) for k,(p,g) in reg.items()}
        for k,q in differences.items():flag(q["equals"],f"region/{y}/{k}",q)
        arow["region_department_unions"]=differences
        report["years"].append(arow)
        print("G12 administration",y,"valides",sum(not q["invalid"] for q in (arow["departements"],arow["regions"])),"unions exactes",sum(q["equals"] for q in differences.values()),"/",len(reg),flush=True)
    # Les trois COM sont documentées séparément des fonds administratifs nationaux.
    om={k:g for k,(p,g) in regs[2026].items() if k in DROM}
    spm,_=load("docs/data/lieux-outremer/contours-communes-spm-2026.geojson")
    om["975"]=union_all([g for p,g in features(spm,"code").values()])
    ant,antmeta=load("recette/territoires/produits-g04/g03b/contours-collectivites-antilles-2026-candidat.geojson")
    require(antmeta["sha256"]=="45c496211c3f363ba3bd9e939c76fd346588e3751694db55145a046fe4d29127","Témoin G03b")
    om.update({k:g for k,(p,g) in features(ant,"code").items()})
    require(set(om)==DROM|{"975","977","978"},"Composants outre-mer")
    for p in r["products"]:
        key=p["key"];y=int(p["reference_date"][:4]);fc,meta=load("docs/data/territoires/"+p["file"])
        if "sha256" in p:require(meta["sha256"]==p["sha256"] and meta["bytes"]==p["bytes"],"Empreinte "+key)
        require(fc["provenance"]["status"]=="contours_cartographiques_de_reference","Statut "+key)
        rows=features(fc,"version_key");require(set(rows)==set(p["versions"]),"Versions "+key)
        is_om=key=="g03b"
        q=quality(rows,not is_om);check_quality(q,key,not is_om)
        checks={}
        for vk,(pr,g) in sorted(rows.items()):
            v=vs[vk];t=ts[v["territory_key"]]
            require(pr["authority_id"]==t["authority_id"] and pr["territory_key"]==v["territory_key"],"Autorité "+vk)
            b=bs[(vk,p["reference_date"])]
            require(b["product_key"]==key and b["geometry_edition"]==p["edition"] and b["historical_boundary_certified"] is False,"Association "+vk)
            codes=sorted(x["code"] for x in v["members"])
            if is_om:components=[om[c] for c in codes]
            elif t["family"]=="CIRA":
                parent15={c:pr0["code_region_parent"] for c,(pr0,g0) in deps[2015].items()}
                components=[g0 for c,(pr0,g0) in deps[y].items() if parent15.get(c) in codes]
            else:components=[regs[y][c][1] for c in codes]
            q0=compare(g,components);checks[vk]=q0;flag(q0["equals"],key+"/"+vk,q0)
        if not is_om:
            metro=[g for c,(pr,g) in deps[y].items() if c not in METRO_DEP_EXCLUDE]
            allg=union_all([g for pr,g in rows.values()]);partition=compare(allg,metro);flag(partition["equals"],key+"/partition",partition)
        else:partition=None
        report["products"].append({**meta,"key":key,"reference_date":p["reference_date"],**q,"component_unions":checks,"metro_partition":partition,"coverage_note":"versions successives non simultanées : pas de test de recouvrement entre elles" if is_om else None})
    used=set();counts=Counter()
    for y in range(1943,2027):
        date=f"{y}-01-01";current=active(r,y)
        groups=[s for s in r["annual_states"] if s["first_year"]<=y<=s["last_year"]]
        require(len(groups)==1 and set(groups[0]["versions"])==set(current),"État annuel "+str(y))
        rows=[]
        for k,v in sorted(current.items()):
            exact=(k,date) in bs;fallback=(k,v["geometry"]["reference_date"])
            require(fallback in bs and bs[fallback]==v["geometry"],"Repère initial "+k)
            b=bs[(k,date)] if exact else bs[fallback]
            used.add((k,b["reference_date"]))
            scope="outremer" if v["territory_key"].endswith("outre-mer") else "metro"
            period="2015_2026" if y>=2015 else "avant2015"
            counts[scope+"_"+period+"_total"]+=1
            if exact:counts[scope+"_"+period+"_exact"]+=1
            rows.append({"version_key":k,"authority_id":ts[v["territory_key"]]["authority_id"],"product_key":b["product_key"],"geometry_reference_date":b["reference_date"],"is_reference":not exact})
        report["annual_selection"].append({"year":y,"active":len(rows),"exact":sum(not x["is_reference"] for x in rows),"rows":rows})
    for k,b in bs.items():require(k in used,"Association jamais sélectionnée "+str(k))
    require(sum(s["active"] for s in report["annual_selection"])==202 and sum(s["exact"] for s in report["annual_selection"])==64,"Couverture temporelle")
    report["coverage"]=dict(counts)
    report["outside_validity_bindings"]=[b for (k,date),b in bs.items() if k not in active(r,int(date[:4]))]
    report["summary"]={"administrative_files":24,"commission_files":13,"administrative_features":sum(len(deps[y])+len(regs[y]) for y in deps),"commission_features":sum(p["count"] for p in report["products"]),"findings":len(findings),"annual_states":84,"active_pairs":202,"exact_pairs":64}
    report["status"]="AUDIT_ACHEVE_NON_PUBLIABLE"
    (a.output/"rapport-g12-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("G12 synthese",json.dumps({"summary":report["summary"],"coverage":report["coverage"],"findings":findings},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
