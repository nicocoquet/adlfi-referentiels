#!/usr/bin/env python3
"""CA09.4B: inventory only; no historical geometry or publication."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import shapefile
from py7zr import SevenZipFile
from pyproj import CRS, Transformer
from shapely.geometry import shape
from shapely.ops import transform

EXPECTED = "ff7a732872a069cbc31f426b613a751cf990e80f4a98e984ecd81d9adbf0fd08"
CODES = {"971":32620,"972":32620,"973":32622,"974":32740,"977":32620,"978":32620}
COM = {"977":"97701","978":"97801"}
ROOT = Path(__file__).resolve().parents[3]

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists() or a.output.resolve().is_relative_to(ROOT/"docs"):
        raise ValueError("Output forbidden")
    if digest(a.archive)!=EXPECTED:
        raise ValueError("Archive fingerprint mismatch")
    report={"schema":"adlfi.ca.ca09.inventory.v1","status":"DIAGNOSTIC_NON_PUBLIABLE","historical_boundary_certified":False,"archive_sha256":EXPECTED,"edition":"2020-11-20","layers":{},"components":{k:[] for k in CODES}}
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        with SevenZipFile(a.archive,"r") as arc:
            names=arc.getnames()
            paths={}
            targets=[]
            for layer in ("DEPARTEMENT","COMMUNE"):
                found=[n for n in names if PurePosixPath(n).name.upper()==layer+".SHP"]
                if len(found)!=1:
                    raise ValueError("Layer not unique: "+layer)
                s=found[0]
                paths[layer]=root/s
                for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                    n=s[:-4]+ext
                    if n not in names:
                        if ext==".cpg": continue
                        raise ValueError("Missing "+n)
                    if PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts:
                        raise ValueError("Unsafe path")
                    targets.append(n)
            arc.extract(path=root,targets=targets)
        for layer,path in paths.items():
            crs=CRS.from_wkt(path.with_suffix(".prj").read_text())
            if crs.to_epsg()!=4326:
                raise ValueError("Unexpected CRS")
            cpg=path.with_suffix(".cpg")
            enc=cpg.read_text().strip() if cpg.exists() else "cp1252"
            enc={"1252":"cp1252","ANSI 1252":"cp1252","65001":"utf-8","UTF8":"utf-8"}.get(enc.upper(),enc)
            with shapefile.Reader(str(path),encoding=enc) as reader:
                fields=[f[0] for f in reader.fields[1:]]
                field="INSEE_DEP" if layer=="DEPARTEMENT" else "INSEE_COM"
                if field not in fields: raise ValueError("Missing code field")
                report["layers"][layer]={"count":len(reader),"fields":fields,"crs":crs.to_string(),"sha256":{ext:digest(path.with_suffix(ext)) for ext in (".shp",".shx",".dbf",".prj",".cpg") if path.with_suffix(ext).exists()}}
                seen=set()
                for rec in reader.iterRecords():
                    attrs=rec.as_dict()
                    code=str(attrs[field]).strip()
                    territory=code if layer=="DEPARTEMENT" else code[:3]
                    if territory not in CODES: continue
                    if code in seen: raise ValueError("Duplicate "+code)
                    seen.add(code)
                    g=shape(reader.shape(rec.oid).__geo_interface__)
                    ok=g.is_valid and not g.is_empty and g.geom_type in ("Polygon","MultiPolygon")
                    epsg=CODES[territory]
                    area=transform(Transformer.from_crs(crs,epsg,always_xy=True).transform,g).area if ok else None
                    report["components"][territory].append({"layer":layer,"code":code,"id_ign":attrs.get("ID"),"label":attrs.get("NOM_DEP" if layer=="DEPARTEMENT" else "NOM_COM"),"valid_polygon":ok,"geometry_type":g.geom_type,"bounds":list(g.bounds),"parts":len(g.geoms) if g.geom_type=="MultiPolygon" else 1,"metric_epsg":epsg,"area_m2":area})
    report["coverage"]={}
    for code,rows in report["components"].items():
        deps=[r for r in rows if r["layer"]=="DEPARTEMENT"]
        communes=[r for r in rows if r["layer"]=="COMMUNE"]
        report["coverage"][code]={"department_rows":len(deps),"commune_rows":len(communes),"expected_com_code_present":any(r["code"]==COM.get(code) for r in communes) if code in COM else None,"all_observed_valid":all(r["valid_polygon"] for r in rows) if rows else None,"status":"PRESENT_A_QUALIFIER" if rows else "ABSENT_DU_FOND_INSPECTE"}
    report["limits"]=["Absence in this archive is not historical absence.","UTM areas are diagnostic, not legal areas.","No union, repair, historical correction or geometry export."]
    a.output.mkdir(parents=True)
    (a.output/"rapport_CA09_4B.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report["coverage"],ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
