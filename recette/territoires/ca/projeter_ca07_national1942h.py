#!/usr/bin/env python3
"""CA07.3 — partitions historiques H de février et mars 1942.
Projection sur IGN 2020, corrections communales candidates, aucune certification
historique ni correction de frontière nationale ou de transfert parcellaire.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import shapely
from shapely import union_all
from shapely.geometry import shape, mapping, Point, MultiPoint, LineString
from shapely.ops import split, transform
from pyproj import Transformer
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, METRO, PARIS, ALIASES,
    ARCHIVE_SHA, read_pinned, require, serial, check_partition,
)
from inventorier_ca02_f05b1 import MVT_SHA, COLS, digest
from moteur_ca03_partitions import clean
from moteur_ca03_corrections import read_layers
from corriger_ca04_s19 import ATTACHED, selection
from appliquer_ca06_corrections import apply

REG_COMMIT="376b781726b245ec02ff2f7e8814e622311d0712"
REG_PATH="recette/territoires/ca/ca07-compositions-1942-CANDIDAT.json"
REG_BLOB="de7d5e429757cd04980eea2b4b2185888805036e"
RH_SHA="87fcec8db416bad8683ece95fdc627a2efef14e41132bdfd709df642d5a5851a"
GML_SHA="2e037ce6058d3d8cc056c150189f6aa76c68770dcbc76f08f9e8371c94cc1c1e"
WKB={"line":"eda93704f343c77f5364b2f35853b50b6f3402c714801a1d5afaadc8c2a9c73c",
     "CA-S33-H-13":"16ce9547b1352daa69c6c5af7db9cc2ea823b05912e0f1b32b9667602f77ec84",
     "CA-S33-H-12":"042cdba503ee8713e6ea84cada8ceccf219771bd1a7fdce91146cd26135aca35"}
STATES={"1942-02-12/H":"1942-02-14","1942-03-27/H":"1942-03-28"}
EXPECTED={"49144","02344","44060","51494","28131","79224"}
UNRESOLVED={"28131"}
LIMITS=[
    "Compositions candidates CA-S33/CA-S34; date d'effet non établie.",
    "Univers métropolitain comparatif de 90 départements historiques; emprise nationale IGN 2020, non frontière de 1942.",
    "Rhône: reconstruction CA07.2B, Gier variante A CA07.2F, choix technique du bras principal fictif et raccords explicites non attestés historiquement.",
    "Masques communaux contemporains non certifiés; Dommerville non résolue.",
    "COG à partir de 1943: intervalle entre 1942 et la première couverture non documenté.",
    "Trois transferts parcellaires prioritaires connus (deux sens Ain/Isère et Les Angles/Avignon) non appliqués; inventaire non exhaustif.",
    "Les transferts parcellaires et les corrections frontalières de 1947 restent hors traitement.",
    "Séries historiques seulement; aucune continuité institutionnelle déduite.",
    "Aucune réparation, simplification ou grille de précision.",
]
def fp(g):
    return hashlib.sha256(shapely.to_wkb(shapely.normalize(g),byte_order=1)).hexdigest()

def gier(rh,path):
    """Rejoue le séparateur A déjà qualifié, avec contrôle indépendant WKB."""
    require(digest(path)==GML_SHA,"Empreinte GML")
    ns={"g":"http://www.opengis.net/gml/3.2"}
    fs=[m[0] for m in ET.parse(path).getroot() if len(m) and any(
        e.tag.rsplit("}",1)[-1]=="cleabs" and e.text=="COURDEAU0000002000804340" for e in m[0])]
    require(len(fs)==1,"Objet Gier")
    mc=fs[0].find(".//g:MultiCurve",ns)
    require(mc is not None and mc.attrib["srsDimension"]=="2" and mc.attrib["srsName"].endswith("::4326"),"CRS")
    ll=[]
    for pos in mc.findall(".//g:posList",ns):
        v=list(map(float,pos.text.split()))
        require(len(v)>=4 and len(v)%2==0,"Coordonnées Gier")
        ll.append(list(zip(v[1::2],v[::2])))
    require(len(ll)==13,"13 lignes GML")
    coords=[]
    for k in (0,1,3,4,6,7,9,10,12):
        cc=ll[k]
        start=coords[-1] if coords else (4.57370068,45.38885059)
        cc=cc if cc[0]==start else cc[::-1]
        require(cc[0]==start,"Continuité de l'itinéraire")
        coords.extend(cc if not coords else cc[1:])
    require(coords[-1]==(4.77684206,45.58660107),"Embouchure")
    i=max(i for i,xy in enumerate(coords) if not rh.covers(Point(xy)))
    a=(4.686359200812053,45.55706513251054)
    b=(4.776842060450225,45.58660107177898)
    require(a in rh.exterior.coords and b in rh.exterior.coords,"Sommets de raccord")
    line=LineString([a,*coords[i+1:-1],b])
    require(line.is_simple and rh.covers(line) and line.intersection(rh.boundary).equals(MultiPoint([a,b])),
            "Deux contacts seulement")
    polys=sorted(split(rh,line).geoms,key=lambda g:g.area,reverse=True)
    require(len(polys)==2 and polys[0].representative_point().y>polys[1].representative_point().y,"Nord/sud")
    masks=dict(zip(("CA-S33-H-13","CA-S33-H-12"),polys))
    check_partition(masks,rh)
    require(polys[0].boundary.intersection(polys[1].boundary).equals(line),"Séparateur partagé")
    require({"line":fp(line),**{k:fp(g) for k,g in masks.items()}}==WKB,"Parité CA07.2F WKB")
    return masks

def groups(reg,names):
    out={};alias={**ALIASES,"Seine-Inférieure":"Seine-Maritime"}
    for state in STATES:
        g={}
        for k,r in reg["states"][state]["groups"].items():
            labels=[a["departement"] for a in r["affectations"]]
            codes=[];pair={"Seine","Seine-et-Oise"}.intersection(labels)
            if pair:
                require(pair=={"Seine","Seine-et-Oise"},"Groupe parisien")
                codes.extend(sorted(PARIS))
            for n in labels:
                if n in pair:continue
                if n=="Corse":codes.extend(("2A","2B"))
                else:codes.append(names[alias.get(n,n)])
            require(len(codes)==len(set(codes)),"Doublon "+k)
            fractions=r["fractions"]
            require((bool(fractions))==(k in ("CA-S33-H-12","CA-S33-H-13")),"Fractions "+k)
            if fractions:require(len(fractions)==1 and fractions[0]["departement"]=="Rhône","Rhône")
            g[k]={"label":r["label"],"composition_source":r["composition_source"],
                  "codes":sorted(codes),"fractions":fractions,"affectations":r["affectations"]}
        require(len(g)==15 and {x["label"] for x in g.values()}=={str(i) for i in range(1,16)},"15 ressorts")
        require(Counter(c for x in g.values() for c in x["codes"])==Counter(METRO-{"69"}),"95 codes entiers")
        out[state]=g
    return out

def audit(moves,g,date):
    m={c:k for k,v in g.items() for c in v["codes"]}
    require(m["2A"]==m["2B"],"Corse");m["20"]=m["2A"]
    cross=[];rhone=[];same=0;missing=[]
    for row in moves:
        if not date<row["DATE_EFF"]<="2020-01-01":continue
        r={k:row[k] for k in COLS};a,b=r["COM_AV"],r["COM_AP"]
        if not a or not b:missing.append(r);continue
        a,b=a[:2],b[:2]
        if a==b:continue
        if "69" in (a,b):rhone.append(r);continue
        require(a in m and b in m,"Préfixe inconnu")
        if m[a]!=m[b]:cross.append({**r,"target":m[a],"donor":m[b]})
        else:same+=1
    exp=EXPECTED if date=="1942-02-14" else EXPECTED-{"02344"}
    require(len(cross)==len(exp) and {r["COM_AV"] for r in cross}==exp,"Mutations prioritaires")
    require(len(rhone)==30 and all(r["MOD"]=="41" and r["COM_AP"].startswith("69") for r in rhone),"Rhône déjà traité")
    require(len(missing)==129 and same==912-30-len(cross),"Effectifs audit")
    return {"priority":cross,"rhone_already_treated":rhone,"missing_endpoints":missing,"same":same}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("archive","mouvements","rhone","gml","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca07.national1942h.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"checks":{},"states":{}}
    try:
        require(digest(a.archive)==ARCHIVE_SHA and digest(a.mouvements)==MVT_SHA and digest(a.rhone)==RH_SHA,"Empreintes")
        reg,rsha=read_pinned(REG_COMMIT,REG_PATH,REG_BLOB)
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        names={f["properties"]["nom"]:f["properties"]["code"] for f in src["features"] if f["properties"]["code"] in METRO}
        require(len(names)==96,"Libellés")
        gg=groups(reg,names)
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:moves=list(csv.DictReader(f))
        require(len(moves)==13734,"Effectif COG")
        audits={s:audit(moves,g,STATES[s]) for s,g in gg.items()}
        selected={r["COM_AV"]:r for v in audits.values() for r in v["priority"] if r["COM_AV"] not in UNRESOLVED}
        require(set(selected)==EXPECTED-UNRESOLVED and set(selected)<=set(ATTACHED),"Masques antérieurs")
        cc={ATTACHED[k][1] for k in selected};ec={ATTACHED[k][0] for k in selected}
        with TemporaryDirectory() as t:
            layers,report["inventory"]=read_layers(a.archive,cc,ec,Path(t))
        ds={c:g for c,(g,_) in layers["DEPARTEMENT"].items()}
        ref,report["checks"]["native"]=check_partition(ds)
        rh={f["id"]:shape(f["geometry"]) for f in json.loads(a.rhone.read_bytes())["features"]}
        require(set(rh)=={"01","38","69"},"Trois départements CA07.2B")
        _,report["checks"]["rhone_reuse"]=check_partition(rh,union_all([ds[k] for k in rh]))
        require(ds["69"].covers(rh["69"]) and rh["01"].covers(ds["01"]) and rh["38"].covers(ds["38"]),"Sens des rattachements")
        parts=gier(rh["69"],a.gml)
        report["checks"]["gier_wkb"]=WKB
        old={**ds,**rh}
        check_partition(old,ref)
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        masks={};details={}
        for k,r in sorted(selected.items()):masks[k],details[k]=selection(r,layers,ds,project)
        # Les masques de correction peuvent être disjoints sans former un département.
        from itertools import combinations
        require(all(g.intersection(h).area==0 for g,h in combinations(masks.values(),2)),"Masques recouvrants")
        report["masks"]=details
        prov={"schema":report["schema"],"status":"CANDIDAT_NON_PUBLIABLE","historical_boundary_certified":False,
              "archive_sha256":ARCHIVE_SHA,"mouvements_sha256":MVT_SHA,"registre_commit":REG_COMMIT,
              "registre_blob":REG_BLOB,"registre_sha256":rsha,"names_sha256":ssha,
              "rhone_sha256":RH_SHA,"gier_gml_sha256":GML_SHA,"gier_wkb":WKB,
              "geometry_reference_date":"2020-01-01","limits":LIMITS}
        allgs={}
        for state,g in gg.items():
            base={k:clean(union_all([old[c] for c in v["codes"]]+([parts[k]] if v["fractions"] else []))) for k,v in g.items()}
            _,bc=check_partition(base,ref)
            rules=[{"id":r["COM_AV"],"mask_id":r["COM_AV"],"target":r["target"],"donor":r["donor"]} for r in audits[state]["priority"]]
            after,applied,pending,checks=apply(base,rules,masks,ref)
            require(len(applied)==(5 if state.startswith("1942-02") else 4) and pending==["28131"],"Règles")
            allgs[state]={"avant":base,"apres":after}
            rp={"before":bc,"after":checks,"audit":audits[state],"applied":applied,"pending":pending,"products":{}}
            for stage,gs in allgs[state].items():
                fs=[]
                for k,geom in sorted(gs.items()):
                    mapping_geo=mapping(geom)
                    require(shape(json.loads(json.dumps(mapping_geo))).equals(geom),"Sérialisation")
                    fs.append({"type":"Feature","id":k,"geometry":mapping_geo,"properties":{
                        **g[k],"observation_id":k,"serie":"H","date_acte_etat":state.split("/")[0],
                        "date_publication_etat":STATES[state],"date_effet":None,
                        "stage":stage,"historical_boundary_certified":False,
                        "geometry_status":"CANDIDAT_NON_PUBLIABLE"}})
                name=f"CA07-3-{state.split('/')[0]}-H-{stage}-CANDIDAT.geojson"
                raw=serial({"type":"FeatureCollection","provenance":prov,"features":fs})
                (a.output/name).write_bytes(raw)
                check_partition({f["id"]:shape(f["geometry"]) for f in json.loads(raw)["features"]},ref)
                rp["products"][stage]={"file":name,"features":len(fs),"sha256":hashlib.sha256(raw).hexdigest()}
            report["states"][state]=rp
        for stage in ("avant","apres"):
            aa,bb=({gg[s][k]["label"]:geom for k,geom in allgs[s][stage].items()} for s in STATES)
            changed={k for k in aa if not aa[k].equals(bb[k])}
            require(changed=={"1","4","15"},"Transition février/mars "+stage)
            for k in ("1","4"):require(bb[k].covers(aa[k]),"Extension "+k)
            require(aa["15"].covers(bb["15"]),"Réduction XV")
            require(union_all([bb[k].difference(aa[k]) for k in ("1","4")]).equals(aa["15"].difference(bb["15"])),"Conservation transition")
            report["checks"]["transition_"+stage]={"changed_labels":sorted(changed),"unchanged":12,
                "gain_m2":{k:transform(project,bb[k].difference(aa[k])).area for k in ("1","4")}}
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport_CA07_3.json").write_bytes(serial(report))
        print(json.dumps({"status":report["status"],"checks":report["checks"],
            "states":{k:{"applied":v["applied"],"pending":v["pending"],"products":v["products"]} for k,v in report["states"].items()},
            "error":report.get("error")},ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
