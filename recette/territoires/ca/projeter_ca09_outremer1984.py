#!/usr/bin/env python3
"""CA09.4C : reconstruction candidate, sans certification historique."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import shapefile
from py7zr import SevenZipFile
from pyproj import CRS, Transformer
from shapely.geometry import shape, mapping
from shapely.geometry.polygon import orient
from shapely.geometry import MultiPolygon
from shapely.ops import transform, unary_union
from controler_ca09_compatibilite import com, digest, COM_SHA, EXPECTED, require

ROOT = Path(__file__).resolve().parents[3]
REG = Path(__file__).with_name("ca09-outremer-1984-CANDIDAT.json")
GROUPS = {"CA09-REG-22":("971","977","978"),"CA09-REG-23":("972",),
          "CA09-REG-24":("974",),"CA09-REG-25":("973",)}
METRIC = {"971":5490,"972":5490,"973":32622,"974":32740,"977":5490,"978":5490}
LIMITS = [
    "Annexe strictement contemporaine de 1984 non collationnée.",
    "Date d'effet du décret non établie; aucune autorité institutionnelle déduite.",
    "Contours de substitution IGN 2020 et 2025, non contours historiques certifiés.",
    "Saint-Pierre-et-Miquelon: lacune de compétence; Mayotte non incluse.",
    "Aucune réparation, simplification ou accrochage; export candidat hors docs.",
]

def valid(g):
    return not g.is_empty and g.is_valid and g.geom_type in ("Polygon","MultiPolygon")

def native_departments(archive):
    require(digest(archive)==EXPECTED,"Archive 2020 divergente")
    with TemporaryDirectory() as tmp:
        with SevenZipFile(archive,"r") as z:
            names=z.getnames()
            shp=[n for n in names if PurePosixPath(n).name.upper()=="DEPARTEMENT.SHP"]
            require(len(shp)==1,"Couche non unique")
            stem=shp[0][:-4]
            targets=[stem+e for e in (".shp",".shx",".dbf",".prj",".cpg") if stem+e in names]
            require(all(stem+e in targets for e in (".shp",".shx",".dbf",".prj")),"Composants absents")
            require(all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts for n in targets),"Chemin interdit")
            z.extract(path=tmp,targets=targets)
        p=Path(tmp)/shp[0]
        require(CRS.from_wkt(p.with_suffix(".prj").read_text()).to_epsg()==4326,"CRS inattendu")
        enc=p.with_suffix(".cpg").read_text().strip() if p.with_suffix(".cpg").exists() else "cp1252"
        enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8","65001":"utf-8"}.get(enc.upper(),enc)
        gs={}
        with shapefile.Reader(str(p),encoding=enc) as r:
            for rec in r.iterRecords():
                code=str(rec.as_dict()["INSEE_DEP"]).strip()
                if code not in ("971","972","973","974"): continue
                require(code not in gs,"Doublon "+code)
                gs[code]=shape(r.shape(rec.oid).__geo_interface__)
        require(set(gs)=={"971","972","973","974"},"Couverture DROM")
        return gs

def project(g,src,dst):
    return transform(Transformer.from_crs(src,dst,always_xy=True,allow_ballpark=False).transform,g)

def oriented(g):
    return orient(g,sign=1.0) if g.geom_type=="Polygon" else MultiPolygon([orient(p,sign=1.0) for p in g.geoms])

def write_product(path,features,prov):
    raw=(json.dumps({"type":"FeatureCollection","provenance":prov,"features":features},
                    ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(",",":"))+"\n").encode()
    path.write_bytes(raw)
    rt=json.loads(path.read_bytes())
    for a,b in zip(features,rt["features"]):
        require(a["id"]==b["id"] and shape(a["geometry"]).equals_exact(shape(b["geometry"]),0),"Sérialisation")
    return {"file":path.name,"features":len(features),"sha256":hashlib.sha256(raw).hexdigest()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("archive","com-dir","output"):p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    reg=json.loads(REG.read_bytes())
    rows={r["id"]:r for r in reg["regions"]}
    require({k:tuple(v["geometry_components_candidates"]) for k,v in rows.items()}==GROUPS,"Composition documentaire divergente")
    native=native_departments(a.archive)
    native.update({"977":com(a.com_dir,"BLM","977"),"978":com(a.com_dir,"MAF","978")})
    crs={c:5490 if c in ("977","978") else 4326 for c in native}
    require(all(valid(g) for g in native.values()),"Source invalide")
    metric={c:project(g,crs[c],METRIC[c]) if crs[c]!=METRIC[c] else g for c,g in native.items()}
    export={c:oriented(project(g,crs[c],4326) if crs[c]!=4326 else g) for c,g in native.items()}
    sources={c:{"edition":"2025-01-01" if c in ("977","978") else "2020-11-20",
                "archive_sha256":COM_SHA["BLM"] if c=="977" else COM_SHA["MAF"] if c=="978" else EXPECTED,
                "native_epsg":crs[c],"metric_epsg":METRIC[c]} for c in native}
    require(all(valid(g) for g in list(metric.values())+list(export.values())),"Projection invalide")
    component_checks={}
    for c,g in export.items():
        back=project(g,4326,METRIC[c])
        require(valid(back),"Retour métrique invalide")
        delta=abs(back.area-metric[c].area)
        haus=back.hausdorff_distance(metric[c])
        require(delta<0.1 and haus<0.001,"Retour métrique divergent "+c)
        component_checks[c]={"area_m2":metric[c].area,"roundtrip_area_delta_m2":delta,"roundtrip_hausdorff_m":haus}
    cf=[{"type":"Feature","id":c,"geometry":mapping(export[c]),"properties":{"code":c,**sources[c],
         "status":"CANDIDAT_NON_PUBLIABLE","historical_boundary_certified":False}} for c in sorted(export)]
    rf=[];checks={}
    for rid,codes in GROUPS.items():
        epsg=METRIC[codes[0]]
        require(all(METRIC[c]==epsg for c in codes),"CRS métriques mixtes")
        for c,d in itertools.combinations(codes,2):
            require(metric[c].disjoint(metric[d]) and export[c].disjoint(export[d]),"Recouvrement")
        u=unary_union([metric[c] for c in codes])
        g=oriented(unary_union([export[c] for c in codes]))
        require(valid(u) and valid(g),"Union invalide")
        total=sum(metric[c].area for c in codes)
        require(abs(u.area-total)<0.001,"Conservation surfacique")
        back=project(g,4326,epsg)
        require(valid(back) and abs(back.area-u.area)<0.1 and back.hausdorff_distance(u)<0.001,"Export régional divergent")
        checks[rid]={"area_m2":u.area,"sum_m2":total,"difference_m2":u.area-total,
                     "roundtrip_area_delta_m2":abs(back.area-u.area),"roundtrip_hausdorff_m":back.hausdorff_distance(u),
                     "parts":len(g.geoms) if g.geom_type=="MultiPolygon" else 1}
        rf.append({"type":"Feature","id":rid,"geometry":mapping(g),"properties":{"label":rows[rid]["label"],
                   "components":list(codes),"sources":{c:sources[c] for c in codes},"metric_epsg":epsg,
                   "institutional_authority_id":None,"historical_boundary_certified":False,"status":"CANDIDAT_NON_PUBLIABLE"}})
    for f,h in itertools.combinations(rf,2):
        require(shape(f["geometry"]).disjoint(shape(h["geometry"])),"Régions non disjointes")
    prov={"schema":"adlfi.recette.ca09.outremer1984.v1","status":"CANDIDAT_NON_PUBLIABLE",
          "historical_boundary_certified":False,"historical_year":1984,"date_acte":"1984-11-20",
          "date_publication":"1984-11-24","date_effet":None,"geojson_crs":"OGC:CRS84",
          "registre_sha256":digest(REG),"limits":LIMITS}
    a.output.mkdir(parents=True)
    products={"components":write_product(a.output/"CA09-4C-composants-CANDIDAT.geojson",cf,prov),
              "regions":write_product(a.output/"CA09-4C-regions-CANDIDAT.geojson",rf,prov)}
    report={**prov,"products":products,"components":component_checks,"regions":checks,"publication_authorized":False}
    (a.output/"rapport_CA09_4C.json").write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print(json.dumps(report,ensure_ascii=False))

if __name__=="__main__":
    main()
