#!/usr/bin/env python3
"""CA06.5 — projection nationale candidate de CA-S22 sur IGN 2020."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import shapefile
from py7zr import SevenZipFile
from pyproj import CRS, Transformer
from shapely import union_all, normalize, orient_polygons
from shapely.geometry import shape, mapping
from shapely.ops import transform
from projeter_ca02_f05a import (
    ROOT, SOURCE_COMMIT, SOURCE_PATH, SOURCE_BLOB, CORPUS_COMMIT, CORPUS_PATH,
    CORPUS_BLOB, METRO, PARIS, ALIASES, ARCHIVE_SHA, read_pinned, require,
    serial, check_partition, valid,
)
import projeter_ca06_correze as correze
import projeter_ca06_drome as drome
import projeter_ca06_landes as landes

MODULES = {"19": correze, "26": drome, "40": landes}
PARTIAL = {
    ("CA-S22-P-06", "partie de la Corrèze"): "19",
    ("CA-S22-P-07", "partie de la Corrèze"): "19",
    ("CA-S22-P-07", "partie des Landes"): "40",
    ("CA-S22-P-08", "partie de la Drôme, formant l'arrondissement de Valence"): "26",
    ("CA-S22-P-10", "partie des Landes"): "40",
    ("CA-S22-P-12", "partie de la Drôme"): "26",
}
LIMITS = [
    "Projection sur emprise IGN 2020, et non sur la frontière nationale de novembre 1946.",
    "CA-DIV-001 et CA-DIV-002 : restitutions d'après la transcription de Gallia CA-S24a; rectificatifs réglementaires non acquis.",
    "CA-DIV-005 : interprétation candidate de Saint-Sever; 47 communes concernées par cette réserve.",
    "Matrices communales candidates; collation indépendante et transferts parcellaires non achevés.",
    "Mutations interdépartementales et frontière de 1947 non corrigées.",
    "Date d'effet de CA-A22 non établie; date de signature et publication conservées séparément.",
    "Séries indépendantes; aucune continuité institutionnelle déduite.",
    "Aucune réparation, simplification ou tolérance de raccord appliquée.",
]
def clean(g):
    return orient_polygons(normalize(g))

def build(rows, names):
    aliases = {**ALIASES, "Seine-Inférieure": "Seine-Maritime"}
    universe = {aliases.get(n,n) for r in rows if r["source_id"]=="CA-S08" and r["serie"]=="P"
                for n in r["composition_source"].split(", ")}
    # Keep historical spellings other than the two comparison aliases.
    require(len(universe)==90,"Univers historique")
    selected = [r for r in rows if r["source_id"]=="CA-S22"]
    require(len(selected)==len({r["id"] for r in selected})==31,"31 observations")
    groups={}; literal={}; parts={}
    for s,count in (("P",12),("H",19)):
        rs=[r for r in selected if r["serie"]==s]
        require(len(rs)==count,"Effectif série "+s)
        groups[s]={}; lit=Counter(); seen=[]
        for r in sorted(rs,key=lambda r:r["id"]):
            k=r["id"]
            original=r["composition_source"].split(" ; ")
            whole=[]; partial=[]
            for token in original:
                key=(k,token)
                if key in PARTIAL:
                    partial.append(PARTIAL[key]); seen.append(key)
                else:
                    n=aliases.get(token,token)
                    require(n in universe,"Clause inconnue "+token)
                    whole.append(n)
            lit.update(whole)
            adjusted=list(whole)
            if k=="CA-S22-P-12":
                adjusted.append("Hautes-Alpes")
            if k=="CA-S22-H-16":
                adjusted.remove("Nièvre")
            codes=[]
            paired={"Seine","Seine-et-Oise"}.intersection(adjusted)
            if paired:
                require(paired=={"Seine","Seine-et-Oise"},"Projection parisienne non autorisée")
                codes.extend(sorted(PARIS))
            for n in adjusted:
                if n in paired:continue
                if n=="Corse":codes.extend(["2A","2B"])
                else:
                    require(n in names,"Département inconnu "+n)
                    codes.append(names[n])
            require(len(codes)==len(set(codes)),"Doublon intra-ressort "+k)
            groups[s][k]={"composition_source":r["composition_source"],"label":r["label"],
                           "codes":sorted(codes),"partial_departments":sorted(partial)}
        literal[s]={"missing":sorted(universe-set(lit)),
                    "duplicates":{n:v for n,v in lit.items() if v>1}}
        require(set(seen)==(set(PARTIAL) if s=="P" else set()),"Clauses partielles")
        whole_codes=Counter(c for v in groups[s].values() for c in v["codes"])
        require(whole_codes==Counter(METRO-set(MODULES) if s=="P" else METRO),"Partition entière "+s)
        parts[s]=Counter((c,k) for k,v in groups[s].items() for c in v["partial_departments"])
    require(literal["P"]=={"missing":["Corrèze","Drôme","Hautes-Alpes","Landes"],"duplicates":{}},
            "Parité état littéral P")
    require(literal["H"]=={"missing":[],"duplicates":{"Nièvre":2}},"Parité état littéral H")
    require(parts["P"]==Counter((dep,k) for (k,_),dep in PARTIAL.items()),"Parité des fractions")
    return groups,literal

def load_geometry(archive, root, states):
    with SevenZipFile(archive,"r") as arc:
        files=arc.getnames(); lookup={n.casefold():n for n in files}; paths={}; targets=[]
        for layer in ("COMMUNE","DEPARTEMENT"):
            found=[n for n in files if PurePosixPath(n).name.upper()==layer+".SHP"]
            require(len(found)==1,"Couche non unique "+layer)
            s=found[0]; paths[layer]=root/s
            for ext in (".shp",".shx",".dbf",".prj",".cpg"):
                p=lookup.get((s[:-4]+ext).casefold())
                if p is None:
                    require(ext==".cpg","Composant manquant "+s+ext);continue
                require(not PurePosixPath(p).is_absolute() and ".." not in PurePosixPath(p).parts,"Chemin interdit")
                targets.append(p)
        arc.extract(path=root,targets=sorted(set(targets)))
    ds={}; cs={dep:{} for dep in states}
    for layer,path in paths.items():
        require(CRS.from_wkt(path.with_suffix(".prj").read_text(encoding="utf-8")).to_epsg()==4326,"CRS "+layer)
        cpg=path.with_suffix(".cpg")
        enc=cpg.read_text(errors="replace").strip() if cpg.exists() else "cp1252"
        enc={"1252":"cp1252","ANSI 1252":"cp1252","UTF8":"utf-8","65001":"utf-8"}.get(enc.upper(),enc)
        with shapefile.Reader(str(path),encoding=enc) as reader:
            for rec in reader.iterRecords():
                attrs=rec.as_dict(); dep=str(attrs["INSEE_DEP"]).strip()
                if layer=="DEPARTEMENT":
                    if dep not in METRO:continue
                    code=dep; target=ds
                else:
                    if dep not in states:continue
                    code=str(attrs["INSEE_COM"]).strip()
                    require(attrs["TYPE"]=="COM","Type communal "+code)
                    target=cs[dep]
                require(code not in target,"Code géométrique dupliqué "+code)
                g=shape(reader.shape(rec.oid).__geo_interface__)
                require(valid(g),"Géométrie invalide "+code)
                target[code]=g
    require(set(ds)==METRO,"96 départements IGN")
    for dep,state in states.items():
        require(set(cs[dep])==set(state),"Univers communal IGN "+dep)
    return ds,cs

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("archive","historique","mouvements","output"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    require(not a.output.exists() and not a.output.resolve().is_relative_to(ROOT/"docs"),"Sortie interdite")
    a.output.mkdir(parents=True)
    report={"schema":"adlfi.recette.ca06.national1946.v1","status":"DIAGNOSTIC_NON_PUBLIABLE",
            "historical_boundary_certified":False,"limits":LIMITS,"checks":{},"products":{},
            "corrections_documentaires":[
                {"id":"CA-DIV-001","source":"CA-S24a","operation":"ajout","observation":"CA-S22-P-12","departement":"Hautes-Alpes"},
                {"id":"CA-DIV-002","source":"CA-S24a","operation":"retrait","observation":"CA-S22-H-16","departement":"Nièvre"}]}
    try:
        require(correze.sha(a.archive)==ARCHIVE_SHA and correze.sha(a.historique)==correze.H_SHA
                and correze.sha(a.mouvements)==correze.M_SHA,"Empreintes des sources")
        src,ssha=read_pinned(SOURCE_COMMIT,SOURCE_PATH,SOURCE_BLOB)
        rows,rsha=read_pinned(CORPUS_COMMIT,CORPUS_PATH,CORPUS_BLOB)
        names={f["properties"]["nom"]:f["properties"]["code"] for f in src["features"] if f["properties"]["code"] in METRO}
        require(len(names)==96,"Libellés départementaux")
        groups,report["literal"]=build(rows,names)
        report["groups"]=groups
        states={}; report["filiations"]={}
        for dep,mod in MODULES.items():
            state,journal=mod.propagate(a.historique,a.mouvements)
            states[dep]=state
            report["filiations"][dep]={"counts":dict(Counter(state.values())),"journal":journal,
                                       "partition_1947_sha256":mod.D1947,"partition_2020_sha256":mod.D2020,
                                       "source_matrix_sha256":mod.MATRIX_SHA}
        require(sum(map(len,states.values()))==971,"971 communes")
        with TemporaryDirectory() as t:
            ds,cs=load_geometry(a.archive,Path(t),states)
        ref,report["checks"]["departements"]=check_partition(ds)
        masks={}
        for dep,state in states.items():
            _,report["checks"]["communes_"+dep]=check_partition(cs[dep],ds[dep])
            expected={k for (k,_),d in PARTIAL.items() if d==dep}
            require(set(state.values())==expected,"Ressorts des fractions "+dep)
            ms={k:clean(union_all([cs[dep][c] for c in sorted(state) if state[c]==k])) for k in sorted(expected)}
            _,report["checks"]["masques_"+dep]=check_partition(ms,ds[dep])
            masks.update({(dep,k):g for k,g in ms.items()})
        require(len(masks)==6,"Six masques")
        prov={"schema":report["schema"],"status":"NON_VALIDE_NON_PUBLIABLE","corpus_source":"CA-S22",
              "date_acte":"1946-11-19","date_publication":"1946-12-07","date_effet":None,
              "geometry_reference_date":"2020-01-01","geometry_edition":"2020-11-20",
              "archive_sha256":ARCHIVE_SHA,"historique_sha256":correze.H_SHA,"mouvements_sha256":correze.M_SHA,
              "corpus_commit":CORPUS_COMMIT,"corpus_blob":CORPUS_BLOB,"corpus_sha256":rsha,
              "names_source_sha256":ssha,"historical_boundary_certified":False,
              "corrections_documentaires":report["corrections_documentaires"],"limits":LIMITS}
        project=Transformer.from_crs(4326,2154,always_xy=True).transform
        products={}
        for s,group in groups.items():
            gs={k:clean(union_all([ds[c] for c in v["codes"]]+[masks[(c,k)] for c in v["partial_departments"]]))
                for k,v in group.items()}
            _,report["checks"][s]=check_partition(gs,ref)
            features=[]
            for k,g in gs.items():
                geom=mapping(g)
                require(shape(json.loads(json.dumps(geom))).equals(g),"Sérialisation "+k)
                features.append({"type":"Feature","id":k,"geometry":geom,"properties":{
                    **group[k],"observation_id":k,"serie":s,"geometry_status":"CANDIDAT_NON_PUBLIABLE",
                    "historical_boundary_certified":False,"surface_reference_m2":transform(project,g).area}})
            name=f"CA06-5-1946-{s}-IGN2020-CANDIDAT.geojson"
            products[name]=serial({"type":"FeatureCollection","provenance":prov,"features":features})
            report["products"][s]={"file":name,"features":len(features),"sha256":hashlib.sha256(products[name]).hexdigest()}
        for name,data in products.items():
            (a.output/name).write_bytes(data)
        report["status"]="RECETTE_ACHEVEE_NON_VALIDE_NON_PUBLIABLE"
    except Exception as e:
        report["error"]=str(e);raise
    finally:
        (a.output/"rapport_CA06_5.json").write_bytes(serial(report))
        print(json.dumps({"status":report["status"],"checks":report["checks"],"products":report["products"],
                          "error":report.get("error")},ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
