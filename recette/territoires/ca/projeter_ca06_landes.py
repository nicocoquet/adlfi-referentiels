#!/usr/bin/env python3
"""CA06.4C.8 — projection candidate Landes, état 1946 sur IGN 2020."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import shapefile
from py7zr import SevenZipFile
from pyproj import CRS, Transformer
from shapely import normalize, orient_polygons, union_all
from shapely.geometry import shape, mapping
from shapely.ops import transform
from shapely.strtree import STRtree

P10, P7 = "CA-S22-P-10", "CA-S22-P-07"
START, TARGET = "1947-01-01", "2020-01-01"
H_SHA = "08c532ed8dade0a048aa4e1d72b8a25852a3aa05ce79c7911276031235d6eeee"
M_SHA = "8b339fad8232e97233af3fd9468715af845e2cf8b14cb67b24d9a301ef8645f1"
A_SHA = "ff7a732872a069cbc31f426b613a751cf990e80f4a98e984ecd81d9adbf0fd08"
# Extraction compacte de la matrice candidate de 334 identités, collation
# du Dénombrement de la population 1946, p. 29 et 406-413.
MATRIX_SHA = "c0f2ac163a3fb9c4532290a4b4756779ab0fda5cbcc7beaa744d16478a531453"
CANTONS_VII = set("""40008 40019 40032 40043 40045 40046 40060 40085 40094 40108 40134 40156 40163 40165 40167 40171 40182 40184 40200 40217 40227 40229 40241 40246 40257 40278 40287 40295 40303 40307 40319 40332""".split())
D1947 = "4ac377356a8b2cada9752c8efab91748b7cc43ca3fd77b884605f3d1a3b6ec09"
D2020 = "a324a2525017db85c00bb64cc6ec21699194f56a512c71310bc95012a78a5919"

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def serial(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()

def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def partition_digest(state):
    return hashlib.sha256("".join(f"{k},{v}\n" for k,v in sorted(state.items())).encode()).hexdigest()

def propagate(history, movements):
    hist = [r for r in read(history) if r["TYPECOM"] == "COM" and r["COM"].startswith("40")]
    def snapshot(date):
        rows = [r["COM"] for r in hist if r["DATE_DEBUT"] <= date and
                (not r["DATE_FIN"] or date < r["DATE_FIN"])]
        require(len(rows) == len(set(rows)), "Doublons COG " + date)
        return set(rows)
    initial = snapshot(START)
    require(initial == snapshot("1946-11-19") and len(initial) == 334 and CANTONS_VII <= initial,
            "Univers initial")
    state = {k: {P7 if k in CANTONS_VII else P10} for k in initial}
    require(partition_digest({k: next(iter(v)) for k,v in state.items()}) == D1947, "Parite matrice initiale")
    events = defaultdict(list)
    for r in read(movements):
        d = r["DATE_EFF"]
        if not any(r["COM_"+s].startswith("40") for s in ("AV","AP")):
            continue
        require(not ("1946-11-19" < d <= START), "Mutation fenetre initiale")
        if START < d <= TARGET:
            require(all(r["COM_"+s].startswith("40") for s in ("AV","AP")), "Mutation externe")
            require(r["MOD"] in {"10","31","32"}, "Modalite inattendue")
            events[d].append(r)
    journal = []
    for d, rs in sorted(events.items()):
        before = {k:set(v) for k,v in state.items()}
        affected = {r["COM_AV"] for r in rs if r["TYPECOM_AV"] == "COM"}
        outgoing = defaultdict(set)
        for r in rs:
            if r["TYPECOM_AV"] == r["TYPECOM_AP"] == "COM":
                require(r["COM_AV"] in before, "Origine absente")
                outgoing[r["COM_AV"]].add(r["COM_AP"])
        require(set(outgoing) == affected, "Origine sans destination COM")
        state = {k:v for k,v in before.items() if k not in affected}
        for k, dests in outgoing.items():
            for dest in dests:
                state.setdefault(dest,set()).update(before[k])
        require(set(state) == snapshot(d), "Parite evenement " + d)
        journal.append({"date":d,"lignes":len(rs),"avant":len(before),"apres":len(state),
                        "mixtes":sorted(k for k,v in state.items() if len(v)>1)})
    require(len(journal)==12 and sum(e["lignes"] for e in journal)==32, "Parite mouvements 2020")
    require(set(state) == snapshot(TARGET) and all(len(v)==1 for v in state.values()), "Partition 2020")
    result = {k:next(iter(v)) for k,v in state.items()}
    require(Counter(result.values()) == {P10:297,P7:30}, "Effectifs 2020")
    require(partition_digest(result) == D2020, "Parite matrice 2020")
    return result, journal

def extract(archive, root, codes):
    with SevenZipFile(archive,"r") as arc:
        files=arc.getnames()
        paths={}
        targets=[]
        for layer in ("COMMUNE","DEPARTEMENT"):
            found=[n for n in files if PurePosixPath(n).name.upper()==layer+".SHP"]
            require(len(found)==1,"Couche non unique "+layer)
            s=found[0]
            paths[layer]=root/s
            lookup={n.casefold():n for n in files}
            for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                p=lookup.get((s[:-4]+ext).casefold())
                if p is None:
                    require(ext==".cpg","Composant manquant "+s+ext)
                    continue
                require(not PurePosixPath(p).is_absolute() and ".." not in PurePosixPath(p).parts,"Chemin interdit")
                targets.append(p)
        arc.extract(path=root,targets=sorted(set(targets)))
    out={}
    for layer,path in paths.items():
        crs=CRS.from_wkt(path.with_suffix(".prj").read_text(encoding="utf-8"))
        require(crs.to_epsg()==4326,"CRS inattendu "+layer)
        cpg=path.with_suffix(".cpg")
        enc=cpg.read_text(errors="replace").strip() if cpg.exists() else "cp1252"
        enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8","65001":"utf-8"}.get(enc.upper(),enc)
        rows={}
        with shapefile.Reader(str(path),encoding=enc) as reader:
            for rec in reader.iterRecords():
                attrs=rec.as_dict()
                if str(attrs["INSEE_DEP"]).strip()!="40":
                    continue
                if layer=="COMMUNE":
                    code=str(attrs["INSEE_COM"]).strip()
                    require(attrs["TYPE"]=="COM","Statut inattendu "+code)
                else:
                    code="40"
                require(code not in rows,"Code duplique "+code)
                g=shape(reader.shape(rec.oid).__geo_interface__)
                require(g.is_valid and not g.is_empty and g.geom_type in {"Polygon","MultiPolygon"},"Geometrie invalide "+code)
                rows[code]=g
        require(set(rows)==(set(codes) if layer=="COMMUNE" else {"40"}),"Codes IGN discordants "+layer)
        out[layer]=rows
    return out["COMMUNE"],out["DEPARTEMENT"]["40"]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("archive","historique","mouvements","output"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists(),"Sortie existante")
    require(not a.output.resolve().is_relative_to(Path(__file__).resolve().parents[3]/"docs"),"Sortie publique interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca06.landes.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"archive_sha256":A_SHA,
            "historique_sha256":H_SHA,"mouvements_sha256":M_SHA,
            "source_matrix_sha256":MATRIX_SHA,"partition_1947_sha256":D1947,
            "partition_2020_sha256":D2020,"geometry_reference_date":TARGET,
            "limits":["Matrice historique candidate, 335 observations et 334 codes; variante Uchacq a qualifier; collation independante non realisee.",
                      "Pas de preuve independante de stabilite des cantons entre les deux dates.",
                      "CA-DIV-005: Saint-Sever interprete comme ancien arrondissement; 47 communes de Aire, Geaune et Hagetmau restent hypothetiques.",
                      "Collation du fac-simile de Gallia CA-S24a non realisee; aucun ressort juridiquement valide.",
                      "Projection sur limites contemporaines, transferts parcellaires non controles.",
                      "Empreinte de la matrice complete informative; liste compacte controlee par digest des affectations.",
                      "Aucune reparation, generalisation ou accrochage applique."]}
    try:
        require(sha(a.archive)==A_SHA and sha(a.historique)==H_SHA and sha(a.mouvements)==M_SHA,"Empreintes sources")
        state,journal=propagate(a.historique,a.mouvements)
        report["journal"]=journal
        report["counts"]=dict(Counter(state.values()))
        with TemporaryDirectory() as t:
            communes,dept=extract(a.archive,Path(t),state)
        gs=[communes[k] for k in sorted(communes)]
        tree=STRtree(gs)
        for i,g in enumerate(gs):
            for j in tree.query(g,predicate="intersects"):
                if int(j)>i:
                    require(g.intersection(gs[int(j)]).area==0,"Recouvrement communal surfacique")
        masks={s:orient_polygons(normalize(union_all([communes[k] for k in sorted(state) if state[k]==s]))) for s in (P10,P7)}
        require(all(g.is_valid and not g.is_empty for g in masks.values()),"Masque invalide")
        combined=union_all(list(masks.values()))
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        area=lambda g:transform(project,g).area
        report["checks"]={"overlap_m2":area(masks[P10].intersection(masks[P7])),
                          "missing_m2":area(dept.difference(combined)),
                          "excess_m2":area(combined.difference(dept)),
                          "department_equals_union":dept.equals(combined)}
        require(masks[P10].intersection(masks[P7]).area==0,"Recouvrement des masques")
        require(dept.equals(combined),"Union differente du departement IGN; examiner le diagnostic")
        features=[]
        for s,g in masks.items():
            geom=mapping(g)
            require(shape(json.loads(json.dumps(geom))).equals(g),"Serialisation")
            features.append({"type":"Feature","id":s,"geometry":geom,"properties":{
                "observation_id":s,"departement":"40","communes":sorted(k for k in state if state[k]==s),
                "surface_reference_m2":area(g),"historical_boundary_certified":False,
                "geometry_status":"CANDIDAT_NON_PUBLIABLE"}})
        data=serial({"type":"FeatureCollection","features":features,"provenance":report})
        name="CA06-4C8-Landes-IGN2020-CANDIDAT.geojson"
        (a.output/name).write_bytes(data)
        report["product"]={"file":name,"sha256":hashlib.sha256(data).hexdigest()}
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e)
        raise
    finally:
        (a.output/"rapport.json").write_bytes(serial(report))
        print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
