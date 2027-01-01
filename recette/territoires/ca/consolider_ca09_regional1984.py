#!/usr/bin/env python3
"""CA09.4D : consolidation sans transformation des coordonnées."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
from shapely.geometry import shape
from shapely import coverage_is_valid
from controler_ca09_compatibilite import require, digest

ROOT=Path(__file__).resolve().parents[3]
REG=Path(__file__).with_name("ca09-regionalisation-1984-CANDIDAT.json")
OUTREMER=Path(__file__).with_name("ca09-outremer-1984-CANDIDAT.json")
METRO_NAME="CA09-3-1984-regions-METROPOLE-apres-CANDIDAT.geojson"
DROM_NAME="CA09-4C-regions-CANDIDAT.geojson"
METRO_IDS={f"CA09-REG-{i:02d}" for i in list(range(1,22))+[26]}
DROM_IDS={f"CA09-REG-{i:02d}" for i in range(22,26)}
EXPECTED_CODES={f"{i:02d}" for i in range(1,96)}-{"20"}|{"2A","2B"}
GROUPS={"CA09-REG-22":["971","977","978"],"CA09-REG-23":["972"],
        "CA09-REG-24":["974"],"CA09-REG-25":["973"]}

def serial(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def read_product(folder,report_name,product_key,filename,ids):
    report=json.loads((folder/report_name).read_bytes())
    proof=report["products"][product_key]
    p=folder/filename
    require(proof["file"]==filename and proof["features"]==len(ids),"Manifeste amont")
    require(digest(p)==proof["sha256"],"Intégrité amont")
    src=json.loads(p.read_bytes())
    require(src["type"]=="FeatureCollection","Type produit")
    require(src["provenance"]["historical_boundary_certified"] is False,"Statut historique amont")
    require(src["provenance"]["status"]=="CANDIDAT_NON_PUBLIABLE","Statut produit amont")
    fs=src["features"]
    require(len(fs)==len(ids) and {f["id"] for f in fs}==ids,"Effectifs/identifiants amont")
    for f in fs:
        g=shape(f["geometry"])
        require(g.is_valid and not g.is_empty and g.geom_type in ("Polygon","MultiPolygon"),"Géométrie "+f["id"])
    return src,report,proof

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("metro-dir","drom-dir","output"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    reg=json.loads(REG.read_bytes())
    doc={r["id"]:r for r in reg["regions"]}
    require(len(reg["regions"])==len(doc)==26 and set(doc)==METRO_IDS|DROM_IDS,"Registre national")
    om=json.loads(OUTREMER.read_bytes())
    require({r["id"]:r["geometry_components_candidates"] for r in om["regions"]}==GROUPS,"Registre ultramarin")
    m,mr,mp=read_product(a.metro_dir,"rapport_CA09_3B.json","apres",METRO_NAME,METRO_IDS)
    d,dr,dp=read_product(a.drom_dir,"rapport_CA09_4C.json","regions",DROM_NAME,DROM_IDS)
    require(mr["changed_regions"]==["CA09-REG-02","CA09-REG-13"] and mr["mask"]["old"]=="02344","Gernicourt")
    require(dr["publication_authorized"] is False,"Autorisation amont")
    require(dr["registre_sha256"]==digest(OUTREMER),"Provenance registre outre-mer")
    require(m["provenance"]["registre_sha256"]==digest(REG),"Provenance registre national")
    require(all(src["provenance"]["date_acte"]=="1984-11-20" and src["provenance"]["date_publication"]=="1984-11-24" and src["provenance"]["date_effet"] is None for src in (m,d)),"Chronologie")
    features=[];codes=[];original={}
    for source,src,proof in (("METROPOLE",m,mp),("OUTRE_MER",d,dp)):
        for f in src["features"]:
            rid=f["id"];props=f["properties"];r=doc[rid]
            if source=="METROPOLE":
                require(props["departements"]==r["departements"] and props["label_source"]==r["label_source"],"Composition "+rid)
                require(props["stage"]=="apres","Version métropolitaine")
                cs=props["codes"]
            else:
                require(props["label"]==r["label_source"] and props["components"]==GROUPS[rid],"Composition "+rid)
                cs=props["components"]
            require(props["institutional_authority_id"] is None,"Autorité inférée")
            codes.extend(cs)
            original[rid]=serial(f["geometry"])
            features.append({"type":"Feature","id":rid,"geometry":f["geometry"],"properties":{
                "label_source":r["label_source"],"composition_source":r["composition_source"],
                "departements_documentaires":r["departements"],"perimetre":r["perimetre"],
                "components_reference_codes":cs,"source_product":source,
                "source_product_sha256":proof["sha256"],"source_properties":props,
                "institutional_authority_id":None,"historical_boundary_certified":False,
                "status":"CANDIDAT_NON_PUBLIABLE"}})
    require(Counter(codes)==Counter(EXPECTED_CODES|{"971","972","973","974","977","978"}),"102 composants de référence")
    features.sort(key=lambda f:f["id"])
    gs={f["id"]:shape(f["geometry"]) for f in features}
    require(coverage_is_valid([gs[k] for k in sorted(METRO_IDS)]),"Couverture métropolitaine")
    for (i,g),(j,h) in itertools.combinations(gs.items(),2):
        require(g.intersection(h).area==0,"Recouvrement "+i+" "+j)
    prov={"schema":"adlfi.recette.ca09.national1984.v1","status":"CANDIDAT_NON_PUBLIABLE",
          "historical_boundary_certified":False,"publication_authorized":False,
          "historical_year":1984,"date_acte":"1984-11-20","date_publication":"1984-11-24","date_effet":None,
          "geojson_crs":"OGC:CRS84","registre_sha256":digest(REG),"registre_outremer_sha256":digest(OUTREMER),
          "sources":{"METROPOLE":{"product":mp,"provenance":m["provenance"]},
                     "OUTRE_MER":{"product":dp,"provenance":d["provenance"]}},
          "coverage_exceptions":om["coverage_exceptions"],
          "limits":["100 départements documentaires; 102 composants de référence contemporains.",
                    "Gernicourt corrigé à titre candidat; Les Angles/Avignon non corrigé.",
                    "Aucune nouvelle transformation des coordonnées; aucune certification historique."]}
    a.output.mkdir(parents=True)
    dest=a.output/"CA09-4D-regions-FRANCE-1984-CANDIDAT.geojson"
    dest.write_bytes(serial({"type":"FeatureCollection","provenance":prov,"features":features}))
    rt=json.loads(dest.read_bytes())
    require(all(serial(f["geometry"])==original[f["id"]] for f in rt["features"]),"Conservation exacte des coordonnées")
    report={"schema":prov["schema"],"status":"CANDIDAT_NON_PUBLIABLE","publication_authorized":False,
            "historical_boundary_certified":False,"counts":{"regions":26,"metro":22,"outremer":4,
            "documentary_departments":sum(len(r["departements"]) for r in doc.values()),"reference_components":len(codes)},
            "checks":{"source_coordinates_identical":True,"valid_geometries":True,"positive_area_overlaps":0,
                      "metro_coverage_valid":True},"product":{"file":dest.name,"sha256":digest(dest)},
            "source_products":{"METROPOLE":mp["sha256"],"OUTRE_MER":dp["sha256"]}}
    require(report["counts"]["documentary_departments"]==100,"100 départements documentaires")
    (a.output/"rapport_CA09_4D.json").write_bytes(serial(report))
    print(json.dumps(report,ensure_ascii=False))

if __name__=="__main__":
    main()
