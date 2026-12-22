#!/usr/bin/env python3
"""CA06.4C.6 — projection candidate Drôme, état 1946 sur IGN 2020."""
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

P12, P08 = "CA-S22-P-12", "CA-S22-P-08"
START, TARGET = "1947-01-01", "2020-01-01"
H_SHA = "08c532ed8dade0a048aa4e1d72b8a25852a3aa05ce79c7911276031235d6eeee"
M_SHA = "8b339fad8232e97233af3fd9468715af845e2cf8b14cb67b24d9a301ef8645f1"
A_SHA = "ff7a732872a069cbc31f426b613a751cf990e80f4a98e984ecd81d9adbf0fd08"
# Extraction compacte de la matrice candidate de 379 identités, collation
# du Dénombrement de la population 1946, p. 23 et 275-283.
MATRIX_SHA = "41d5004428d612f4cbd9783b8a94c8f5eaa2b9c2360f5b599bb4ceec88b389cc"
VALENCE = set("""26002 26003 26004 26005 26007 26008 26009 26010 26014 26023 26024 26028 26031 26032 26034 26037 26038 26039 26041 26042 26044 26045 26049 26052 26057 26058 26059 26061 26064 26066 26068 26071 26072 26077 26078 26079 26081 26083 26084 26085 26087 26088 26092 26094 26095 26096 26097 26100 26101 26102 26106 26107 26110 26114 26117 26118 26119 26121 26124 26129 26131 26133 26139 26140 26143 26148 26149 26155 26156 26157 26160 26162 26163 26165 26166 26169 26170 26171 26172 26173 26174 26176 26177 26179 26184 26185 26191 26194 26196 26197 26198 26202 26206 26207 26210 26212 26213 26216 26217 26218 26219 26222 26223 26225 26231 26232 26243 26247 26249 26250 26251 26252 26257 26259 26268 26270 26271 26272 26273 26276 26281 26293 26294 26295 26297 26298 26301 26302 26305 26307 26310 26311 26312 26313 26314 26316 26319 26320 26323 26325 26330 26331 26332 26333 26334 26337 26338 26339 26341 26343 26347 26349 26350 26352 26353 26355 26358 26362 26366 26373 26379""".split())
D1947 = "cceb9746fe4a1488d6d1fe06a52e243f2d1287b1228fb636191435c1c90b7d3a"
D2020 = "a2cdc0b78747106f3b88cb0376ce7641d5c1b04e728c48b8800d3728929dd4a4"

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
    hist = [r for r in read(history) if r["TYPECOM"] == "COM" and r["COM"].startswith("26")]
    def snapshot(date):
        rows = [r["COM"] for r in hist if r["DATE_DEBUT"] <= date and
                (not r["DATE_FIN"] or date < r["DATE_FIN"])]
        require(len(rows) == len(set(rows)), "Doublons COG " + date)
        return set(rows)
    initial = snapshot(START)
    require(initial == snapshot("1946-11-19") and len(initial) == 379 and VALENCE <= initial,
            "Univers initial")
    state = {k: {P08 if k in VALENCE else P12} for k in initial}
    require(partition_digest({k: next(iter(v)) for k,v in state.items()}) == D1947, "Parite matrice initiale")
    events = defaultdict(list)
    for r in read(movements):
        d = r["DATE_EFF"]
        if not any(r["COM_"+s].startswith("26") for s in ("AV","AP")):
            continue
        require(not ("1946-11-19" < d <= START), "Mutation fenetre initiale")
        if START < d <= TARGET:
            require(all(r["COM_"+s].startswith("26") for s in ("AV","AP")), "Mutation externe")
            require(r["MOD"] in {"10","20","31","32"}, "Modalite inattendue")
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
    require(len(journal)==25 and sum(e["lignes"] for e in journal)==56, "Parite mouvements 2020")
    require(set(state) == snapshot(TARGET) and all(len(v)==1 for v in state.values()), "Partition 2020")
    result = {k:next(iter(v)) for k,v in state.items()}
    require(Counter(result.values()) == {P12:204,P08:160}, "Effectifs 2020")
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
                if str(attrs["INSEE_DEP"]).strip()!="26":
                    continue
                if layer=="COMMUNE":
                    code=str(attrs["INSEE_COM"]).strip()
                    require(attrs["TYPE"]=="COM","Statut inattendu "+code)
                else:
                    code="26"
                require(code not in rows,"Code duplique "+code)
                g=shape(reader.shape(rec.oid).__geo_interface__)
                require(g.is_valid and not g.is_empty and g.geom_type in {"Polygon","MultiPolygon"},"Geometrie invalide "+code)
                rows[code]=g
        require(set(rows)==(set(codes) if layer=="COMMUNE" else {"26"}),"Codes IGN discordants "+layer)
        out[layer]=rows
    return out["COMMUNE"],out["DEPARTEMENT"]["26"]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("archive","historique","mouvements","output"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists(),"Sortie existante")
    require(not a.output.resolve().is_relative_to(Path(__file__).resolve().parents[3]/"docs"),"Sortie publique interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca06.drome.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"archive_sha256":A_SHA,
            "historique_sha256":H_SHA,"mouvements_sha256":M_SHA,
            "source_matrix_sha256":MATRIX_SHA,"partition_1947_sha256":D1947,
            "partition_2020_sha256":D2020,"geometry_reference_date":TARGET,
            "limits":["Matrice historique candidate; graphies difficiles rapprochees du COG, collation independante non realisee.",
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
        masks={s:orient_polygons(normalize(union_all([communes[k] for k in sorted(state) if state[k]==s]))) for s in (P12,P08)}
        require(all(g.is_valid and not g.is_empty for g in masks.values()),"Masque invalide")
        combined=union_all(list(masks.values()))
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        area=lambda g:transform(project,g).area
        report["checks"]={"overlap_m2":area(masks[P12].intersection(masks[P08])),
                          "missing_m2":area(dept.difference(combined)),
                          "excess_m2":area(combined.difference(dept)),
                          "department_equals_union":dept.equals(combined)}
        require(masks[P12].intersection(masks[P08]).area==0,"Recouvrement des masques")
        require(dept.equals(combined),"Union differente du departement IGN; examiner le diagnostic")
        features=[]
        for s,g in masks.items():
            geom=mapping(g)
            require(shape(json.loads(json.dumps(geom))).equals(g),"Serialisation")
            features.append({"type":"Feature","id":s,"geometry":geom,"properties":{
                "observation_id":s,"departement":"26","communes":sorted(k for k in state if state[k]==s),
                "surface_reference_m2":area(g),"historical_boundary_certified":False,
                "geometry_status":"CANDIDAT_NON_PUBLIABLE"}})
        data=serial({"type":"FeatureCollection","features":features,"provenance":report})
        name="CA06-4C6-Drome-IGN2020-CANDIDAT.geojson"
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
