#!/usr/bin/env python3
"""CA07.6 : double projection P 1942, documentaire et hypothétique.
Même fond natif, mêmes corrections; qualification distincte de la géométrie.
La projection documentaire ne transforme pas les hypothèses en affectations.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import shapely
from shapely import union_all
from shapely.geometry import shape, mapping, LineString, Point, MultiPoint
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

REG_COMMIT="d8ac0aecb5aa7829fb33eb40499561a449f603ff"
REG_PATH="recette/territoires/ca/ca07-prehistoire-consolidation-CANDIDAT.json"
REG_BLOB="9066029a56def87fda2b87bc02a40b64583a1ac4"
LOIRE_SHA="b3ad12022e3fd0cee78d01c49832eb1b1e36a2484b24cf9590f68b4ab9327713"
RHONE_SHA="87fcec8db416bad8683ece95fdc627a2efef14e41132bdfd709df642d5a5851a"
GML_SHA="1828e0fc34d8524414b03d4dd3d3e2a8887af6f309628707083589ce4841f797"
WKB={"line":"973f6011cd675fd8e0c4c551a2698c3c05c43d26883fd82edd651f02d292e8a5",
     "CA-S33-P-01":"2479a4b16f0fd4f01a8b43dcd722757f9e7a31e6d647adfb2ab29b0e82c9869a",
     "CA-S33-P-03":"521bd269a94eeef6487fce5bcc8b82a2b7d35677119085b38e535e82008f50ba"}
EXPLICIT="EXPLICITE"
RETRO="CORROBORE_SOURCE_RETROSPECTIVE"
CONTEMP="CORROBORE_SOURCE_CONTEMPORAINE_INDEXEE"
HYP="HYPOTHESE_DIRECTIONNELLE"
COND="COMPLEMENT_CONDITIONNEL"
FRACTION="FRACTION_EXPLICITE_GEOMETRIE_CANDIDATE"
RESERVE="RESERVE_DOMMERVILLE_PARENT_ENTIER"
DOCUMENTED={EXPLICIT,RETRO,CONTEMP,FRACTION}
EXPECTED={EXPLICIT:46,RETRO:5,CONTEMP:1,HYP:20,COND:17}
LIMITS=[
 "CA-S33: date d'effet non établie; univers métropolitain comparatif, non administration effective de 1942.",
 "Statuts documentaires issus de CA07.5; corroborations Var et Normandie fondées sur texte indexé, fac-similés non collationnés.",
 "Les 20 hypothèses directionnelles et 17 compléments conditionnels ne sont pas des affectations attestées.",
 "Loire-Inférieure: variante centrale CA07.4D / itinéraire principal Madeleine CA07.4E; raccords, îles et fragments amont non validés historiquement.",
 "Dommerville: la totalité du parent contemporain Angerville est mise en réserve documentaire par précaution, sans prétendre correspondre à la superficie de Dommerville. Le scénario de ressort ne change pas.",
 "Escaufourt et Le Puy-Saint-Bonnet: réaffectation de masques contemporains candidats, pas des limites historiques attestées.",
 "Rattachements Loire et Rhône déjà traités par CA07.4B et CA07.2B, sans double correction.",
 "COG à partir de 1943; transferts parcellaires et frontière de 1947 hors traitement.",
 "Les Angles/Avignon: échange parcellaire inter-ressorts connu non appliqué; incidence des échanges internes à la Loire à instruire.",
 "Fond IGN 2020, aucune précision historique garantie; aucune réparation, grille ou simplification.",
]
PROJECT=Transformer.from_crs(4326,2154,always_xy=True).transform
def area(g):return transform(PROJECT,g).area
def fp(g):return hashlib.sha256(shapely.to_wkb(shapely.normalize(g),byte_order=1)).hexdigest()

def loire(d,path):
    require(digest(path)==GML_SHA,"Empreinte GML Loire")
    ns={"g":"http://www.opengis.net/gml/3.2"}
    fs=[m[0] for m in ET.parse(path).getroot() if m.tag.rsplit("}",1)[-1]=="member"
        and any(e.tag.rsplit("}",1)[-1]=="cleabs" and e.text=="COURDEAU0000002000808543" for e in m[0])]
    require(len(fs)==1,"Objet Loire")
    mc=fs[0].find(".//g:MultiCurve",ns)
    require(mc is not None,"MultiCurve")
    lines=[]
    for el in mc.findall(".//g:LineString",ns):
        dim=int(el.attrib.get("srsDimension",mc.attrib.get("srsDimension","2")))
        require(dim in (2,3) and el.attrib.get("srsName",mc.attrib.get("srsName","")).endswith("::4326"),"CRS/dim")
        vals=list(map(float,el.find("g:posList",ns).text.split()))
        require(len(vals)%dim==0,"Coordonnées")
        lines.append(LineString([(vals[j+1],vals[j]) for j in range(0,len(vals),dim)]))
    require(len(lines)==33 and len(lines[0].coords)==1564,"Axe CA07.4C")
    require([i for i,g in enumerate(lines) if g.intersection(d).length>0]==[0],"Axe unique")
    line=lines[0]
    m,*islands=sorted(d.geoms,key=area,reverse=True)
    require(len(islands)==5,"Cinq composantes insulaires")
    secs=list(line.intersection(m).geoms)
    require(len(secs)==19 and Point(secs[-1].coords[-1]).equals(Point(line.coords[-1])),"Sections")
    a=(-1.3541992398083118,47.30415376376177)
    b=(-2.180393366015382,47.275878218986314)
    require(a in m.exterior.coords and b in m.exterior.coords,"Sommets de raccord")
    sep=LineString([a,*list(secs[-1].coords)[2:],b])
    require(sep.is_simple and m.covers(sep) and sep.intersection(m.boundary).equals(MultiPoint([a,b])),"Contacts")
    parts=sorted(split(m,sep).geoms,key=area,reverse=True)
    require(len(parts)==2 and parts[0].representative_point().y>parts[1].representative_point().y,"Nord/sud")
    check_partition(dict(enumerate(parts)),m)
    require(parts[0].boundary.intersection(parts[1].boundary).equals(sep),"Séparateur partagé")
    pp=[transform(PROJECT,g) for g in parts]
    for g in islands:
        t=transform(PROJECT,g)
        require(t.distance(pp[0])<t.distance(pp[1]),"Affectation insulaire")
    masks={"CA-S33-P-01":clean(union_all([parts[0],*islands])),"CA-S33-P-03":clean(parts[1])}
    check_partition(masks,d)
    require({"line":fp(sep),**{k:fp(g) for k,g in masks.items()}}==WKB,"Parité WKB CA07.4D C")
    return masks

def definitions(reg,names):
    rows=reg["affectations"]
    require(len(rows)==89 and len({r["departement"] for r in rows})==89 and Counter(r["status"] for r in rows)==EXPECTED,"Registre")
    aliases={**ALIASES,"Seine-Inférieure":"Seine-Maritime"}
    codes={}
    for r in rows:
        n=r["departement"];pair=(r["observation_id"],r["status"])
        if n in ("Seine","Seine-et-Oise"):cc=PARIS
        elif n=="Corse":cc={"2A","2B"}
        else:cc={names[aliases.get(n,n)]}
        for c in cc:
            require(c not in codes or codes[c]==pair,"Code conflictuel "+c)
            codes[c]=pair
    require(set(codes)==METRO-{"44"},"95 codes entiers")
    require({x["observation_id"] for x in reg["fractions"]}=={"CA-S33-P-01","CA-S33-P-03"},"Fractions")
    return codes

def audit(moves,codes):
    m={**codes,"20":codes["2A"]}
    require(m["20"]==m["2B"],"Corse")
    cross=[];qualification=[];loire_rows=[];missing=[];inter=0
    for row in moves:
        if not "1942-02-14"<row["DATE_EFF"]<="2020-01-01":continue
        r={k:row[k] for k in COLS};a,b=r["COM_AV"],r["COM_AP"]
        if not a or not b:missing.append(r);continue
        if a[:2]==b[:2]:continue
        inter+=1
        if "44" in (a[:2],b[:2]):loire_rows.append(r);continue
        require(a[:2] in m and b[:2] in m,"Préfixe inconnu")
        origin,dest=m[a[:2]],m[b[:2]]
        if origin!=dest:
            row={**r,"origin":list(origin),"destination":list(dest)}
            if origin[0]!=dest[0]:cross.append(row)
            if origin[1]!=dest[1]:qualification.append(row)
    require(inter==912 and len(missing)==129,"Audit COG")
    require(len(loire_rows)==2 and {r["COM_AV"] for r in loire_rows}=={"44060","49144"},"Loire déjà corrigée")
    require(len(cross)==2 and {r["COM_AV"] for r in cross}=={"02285","79224"},"Deux changements de ressort")
    require(len(qualification)==2 and {r["COM_AV"] for r in qualification}=={"02285","28131"},"Deux changements de niveau de preuve")
    return {"inter_prefixes":inter,"missing_endpoints":missing,"loire_already_treated":loire_rows,
            "cross_ressorts":cross,"cross_qualification":qualification}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("archive","mouvements","loire","rhone","gml","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    require(shapely.__version__=="2.1.2","Shapely")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca07.prehistoire.double_projection.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"checks":{},"products":{}}
    try:
        require(digest(a.archive)==ARCHIVE_SHA and digest(a.mouvements)==MVT_SHA and
                digest(a.loire)==LOIRE_SHA and digest(a.rhone)==RHONE_SHA,"Empreintes")
        reg,rsha=read_pinned(REG_COMMIT,REG_PATH,REG_BLOB)
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        names={f["properties"]["nom"]:f["properties"]["code"] for f in src["features"] if f["properties"]["code"] in METRO}
        codes=definitions(reg,names)
        with a.mouvements.open(encoding="utf-8-sig",newline="") as f:moves=list(csv.DictReader(f))
        require(len(moves)==13734,"Effectif COG")
        ar=audit(moves,codes);report["audit"]=ar
        require(ATTACHED["02285"]==("02285","59545","COMA") and ATTACHED["79224"]==("79224","49099","COMA"),"Masques")
        with TemporaryDirectory() as t:
            layers,report["inventory"]=read_layers(a.archive,{"59545","49099","91016"},{"02285","79224"},Path(t))
        ds={k:g for k,(g,_) in layers["DEPARTEMENT"].items()}
        ref,report["checks"]["native"]=check_partition(ds)
        old={**ds}
        for path,expected in ((a.loire,{"44","49"}),(a.rhone,{"01","38","69"})):
            geoms={f["id"]:shape(f["geometry"]) for f in json.loads(path.read_bytes())["features"]}
            require(set(geoms)==expected,"Emprise intermédiaire")
            check_partition(geoms,union_all([ds[k] for k in expected]))
            old.update(geoms)
        check_partition(old,ref)
        fractions=loire(old["44"],a.gml)
        report["checks"]["loire_wkb"]=WKB
        # Atomes contemporains groupés par ressort ET qualification.
        grouped=defaultdict(list)
        for c,k in codes.items():grouped[k].append(old[c])
        for k,g in fractions.items():grouped[(k,FRACTION)].append(g)
        baseline={k:clean(union_all(v)) for k,v in grouped.items()}
        check_partition(baseline,ref)
        corrected={**baseline}
        for r in ar["cross_ressorts"]:
            g,meta=selection(r,layers,ds,PROJECT)
            origin,dest=tuple(r["origin"]),tuple(r["destination"])
            require(corrected[dest].covers(g) and corrected[origin].intersection(g).area==0,"Masque hors donneur")
            corrected[dest]=clean(corrected[dest].difference(g))
            corrected[origin]=clean(union_all([corrected[origin],g]))
            require(corrected[origin].covers(g) and corrected[dest].intersection(g).area==0,"Réaffectation")
            report.setdefault("masks",[]).append(meta)
        parent,attrs=layers["COMMUNE"]["91016"]
        donor=("CA-S33-P-01",EXPLICIT)
        require(attrs["TYPE"]=="COM" and attrs["INSEE_DEP"]=="91" and corrected[donor].covers(parent),"Parent Angerville")
        corrected[donor]=clean(corrected[donor].difference(parent))
        corrected[("CA-S33-P-01",RESERVE)]=parent
        _,report["checks"]["qualified_full"]=check_partition(corrected,ref)
        report["reserve_dommerville"]={"code_parent":"91016","surface_parent_reference_m2":area(parent),
            "qualification":"Emprise conservatoire du parent entier, non estimation de Dommerville"}
        def aggregate(gs):
            groups=defaultdict(list)
            for (k,s),g in gs.items():groups[k].append(g)
            return {k:clean(union_all(v)) for k,v in groups.items()}
        scenario=aggregate(corrected)
        require(len(scenario)==6,"Six ressorts")
        _,report["checks"]["scenario"]=check_partition(scenario,ref)
        documented={k:g for k,g in corrected.items() if k[1] in DOCUMENTED}
        unresolved={k:g for k,g in corrected.items() if k[1] not in DOCUMENTED}
        known=union_all(list(documented.values()));unknown=union_all(list(unresolved.values()))
        _,report["checks"]["documented_complement"]=check_partition({"documented":known,"unresolved":unknown},ref)
        report["areas_reference_m2"]={"documented":area(known),"unresolved":area(unknown),"reference":area(ref)}
        report["area_by_status_m2"]={s:area(union_all([g for (k,t),g in corrected.items() if t==s]))
            for s in sorted({s for k,s in corrected})}
        prov={"schema":report["schema"],"status":"CANDIDAT_NON_PUBLIABLE","historical_boundary_certified":False,
            "archive_sha256":ARCHIVE_SHA,"mouvements_sha256":MVT_SHA,"registre_commit":REG_COMMIT,
            "registre_blob":REG_BLOB,"registre_sha256":rsha,"names_sha256":ssha,"loire_sha256":LOIRE_SHA,
            "rhone_sha256":RHONE_SHA,"loire_gml_sha256":GML_SHA,"loire_wkb":WKB,
            "geometry_reference_date":"2020-01-01","date_acte":"1942-02-12","date_effet":None,"limits":LIMITS}
        def write(name,items,expected):
            features=[]
            for fid,g,props in items:
                geom=mapping(g)
                require(shape(json.loads(json.dumps(geom))).equals(g),"Sérialisation "+fid)
                features.append({"type":"Feature","id":fid,"geometry":geom,"properties":{
                    **props,"historical_boundary_certified":False,"status":"CANDIDAT_NON_PUBLIABLE"}})
            raw=serial({"type":"FeatureCollection","provenance":prov,"features":features})
            check_partition({f["id"]:shape(f["geometry"]) for f in json.loads(raw)["features"]},expected)
            (a.output/name).write_bytes(raw)
            report["products"][name]={"features":len(features),"sha256":hashlib.sha256(raw).hexdigest()}
        write("CA07-6-P1942-scenario-HYPOTHETIQUE.geojson",
              [(k,g,{"observation_id":k,"documentary_status":"SCENARIO_HYPOTHETIQUE",
                  "qualification_statuses":sorted(s for (kk,s) in corrected if kk==k)}) for k,g in sorted(scenario.items())],ref)
        write("CA07-6-P1942-documentaire-PARTIEL.geojson",
              [(k+"-"+s,g,{"observation_id":k,"documentary_status":s}) for (k,s),g in sorted(documented.items())],known)
        write("CA07-6-P1942-lacunes-DIAGNOSTIC.geojson",
              [(k+"-"+s,g,{"observation_id":None,"scenario_observation_id":k,"documentary_status":s}) for (k,s),g in sorted(unresolved.items())],unknown)
        require(set(scenario)=={f"CA-S33-P-{i:02}" for i in range(1,7)},"Identifiants")
        for (k,s),g in corrected.items():require(scenario[k].covers(g),"Parité documentaire/scénario")
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport_CA07_6.json").write_bytes(serial(report))
        print(json.dumps({k:v for k,v in report.items() if k not in ("audit","inventory","limits")},ensure_ascii=False),flush=True)

if __name__=="__main__":main()
