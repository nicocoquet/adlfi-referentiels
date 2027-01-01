#!/usr/bin/env python3
"""CA06.4C.4 — projection candidate Corrèze, état 1946 sur IGN 2020."""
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

P6, P7 = "CA-S22-P-06", "CA-S22-P-07"
START, TARGET = "1947-01-01", "2020-01-01"
H_SHA = "08c532ed8dade0a048aa4e1d72b8a25852a3aa05ce79c7911276031235d6eeee"
M_SHA = "8b339fad8232e97233af3fd9468715af845e2cf8b14cb67b24d9a301ef8645f1"
A_SHA = "ff7a732872a069cbc31f426b613a751cf990e80f4a98e984ecd81d9adbf0fd08"
# Extraction compacte de la matrice candidate de 289 identités, collation
# du Dénombrement de la population 1946, p. 19-20 et 206-212.
MATRIX_SHA = "13c5607294a2b31dce7f508d78afab7380da486396f477ac5ee3a19744eb23dc"
BRIVE = set("""19003 19005 19011 19012 19013 19015 19019 19022 19023 19024 19025 19026 19029 19030 19031 19032 19035 19043 19044 19047 19049 19050 19054 19057 19059 19063 19066 19067 19068 19072 19077 19078 19093 19094 19099 19105 19107 19109 19115 19116 19117 19119 19120 19121 19123 19124 19126 19138 19144 19147 19150 19151 19152 19153 19154 19156 19161 19162 19163 19169 19170 19177 19178 19179 19182 19184 19187 19188 19191 19195 19196 19198 19202 19216 19217 19223 19229 19230 19234 19239 19242 19243 19246 19253 19254 19257 19260 19270 19271 19273 19274 19278 19279 19280 19282 19285 19286 19288 19289""".split())
D1947 = "20ee50e349399e0ae6fc3598ce19b8679dfd4a95512384281a24eab525bdc186"
D2020 = "c7c8b761faaab0b54a648e0d06913583de28bcf6c72732b2d916de58377dc1ba"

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
    hist = [r for r in read(history) if r["TYPECOM"] == "COM" and r["COM"].startswith("19")]
    def snapshot(date):
        rows = [r["COM"] for r in hist if r["DATE_DEBUT"] <= date and
                (not r["DATE_FIN"] or date < r["DATE_FIN"])]
        require(len(rows) == len(set(rows)), "Doublons COG " + date)
        return set(rows)
    initial = snapshot(START)
    require(initial == snapshot("1946-11-19") and len(initial) == 289 and BRIVE <= initial,
            "Univers initial")
    state = {k: {P7 if k in BRIVE else P6} for k in initial}
    require(partition_digest({k: next(iter(v)) for k,v in state.items()}) == D1947, "Parite matrice initiale")
    events = defaultdict(list)
    for r in read(movements):
        d = r["DATE_EFF"]
        if not any(r["COM_"+s].startswith("19") for s in ("AV","AP")):
            continue
        require(not ("1946-11-19" < d <= START), "Mutation fenetre initiale")
        if START < d <= TARGET:
            require(all(r["COM_"+s].startswith("19") for s in ("AV","AP")), "Mutation externe")
            require(r["MOD"] in {"10","21","32","33","34","35"}, "Modalite inattendue")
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
    require(set(state) == snapshot(TARGET) and all(len(v)==1 for v in state.values()), "Partition 2020")
    result = {k:next(iter(v)) for k,v in state.items()}
    require(Counter(result.values()) == {P6:183,P7:97}, "Effectifs 2020")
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
                if str(attrs["INSEE_DEP"]).strip()!="19":
                    continue
                if layer=="COMMUNE":
                    code=str(attrs["INSEE_COM"]).strip()
                    require(attrs["TYPE"]=="COM","Statut inattendu "+code)
                else:
                    code="19"
                require(code not in rows,"Code duplique "+code)
                g=shape(reader.shape(rec.oid).__geo_interface__)
                require(g.is_valid and not g.is_empty and g.geom_type in {"Polygon","MultiPolygon"},"Geometrie invalide "+code)
                rows[code]=g
        require(set(rows)==(set(codes) if layer=="COMMUNE" else {"19"}),"Codes IGN discordants "+layer)
        out[layer]=rows
    return out["COMMUNE"],out["DEPARTEMENT"]["19"]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("archive","historique","mouvements","output"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists(),"Sortie existante")
    require(not a.output.resolve().is_relative_to(Path(__file__).resolve().parents[3]/"docs"),"Sortie publique interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca06.correze.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"archive_sha256":A_SHA,
            "historique_sha256":H_SHA,"mouvements_sha256":M_SHA,
            "source_matrix_sha256":MATRIX_SHA,"partition_1947_sha256":D1947,
            "partition_2020_sha256":D2020,"geometry_reference_date":TARGET,
            "limits":["Matrice historique candidate, quinze lectures a recollationner.",
                      "Pas de preuve independante de stabilite des arrondissements entre les deux dates.",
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
        masks={s:orient_polygons(normalize(union_all([communes[k] for k in sorted(state) if state[k]==s]))) for s in (P6,P7)}
        require(all(g.is_valid and not g.is_empty for g in masks.values()),"Masque invalide")
        combined=union_all(list(masks.values()))
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        area=lambda g:transform(project,g).area
        report["checks"]={"overlap_m2":area(masks[P6].intersection(masks[P7])),
                          "missing_m2":area(dept.difference(combined)),
                          "excess_m2":area(combined.difference(dept)),
                          "department_equals_union":dept.equals(combined)}
        require(masks[P6].intersection(masks[P7]).area==0,"Recouvrement des masques")
        require(dept.equals(combined),"Union differente du departement IGN; examiner le diagnostic")
        features=[]
        for s,g in masks.items():
            geom=mapping(g)
            require(shape(json.loads(json.dumps(geom))).equals(g),"Serialisation")
            features.append({"type":"Feature","id":s,"geometry":geom,"properties":{
                "observation_id":s,"departement":"19","communes":sorted(k for k in state if state[k]==s),
                "surface_reference_m2":area(g),"historical_boundary_certified":False,
                "geometry_status":"CANDIDAT_NON_PUBLIABLE"}})
        data=serial({"type":"FeatureCollection","features":features,"provenance":report})
        name="CA06-4C4-Correze-IGN2020-CANDIDAT.geojson"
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
