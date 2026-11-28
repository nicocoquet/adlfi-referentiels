#!/usr/bin/env python3
"""Audit transversal de 24 fonds administratifs Lieux, 2015–2026.
Mesures en degrés carrés pour la topologie, non superficies physiques.
Aucune réparation, aucune modification des fichiers publics.
"""
import argparse, hashlib, json
from pathlib import Path
import shapely
from shapely import union_all, coverage_is_valid, STRtree
from shapely.geometry import shape
from shapely.validation import explain_validity

ROOT=Path(__file__).resolve().parents[2]
SOURCES={
    "docs/data/lieux-historique/departements-2015.geojson": "8ced8804e11a64f56bdbb6e6306cef5dbd87fb2e",
    "docs/data/lieux-historique/departements-2016.geojson": "940484f7e4a063a13530f0b0d4429c18b784a802",
    "docs/data/lieux-historique/departements-2017.geojson": "9ad96a22d548f5695c85ddf9a41dffd4e33b272b",
    "docs/data/lieux-historique/departements-2018.geojson": "a9ae63cc4d8eab06cfe2e4c2ddbc892fb1a0183e",
    "docs/data/lieux-historique/departements-2019.geojson": "fa8e7a85c591cab8f486e57ff846972d6876dd04",
    "docs/data/lieux-historique/departements-2020.geojson": "ab17a35c8abccea62e25dd2753c53553ddabfcf0",
    "docs/data/lieux-historique/departements-2021.geojson": "a969de33fccaa073d2ee456c2e08a520ffc34013",
    "docs/data/lieux-historique/departements-2022.geojson": "7e5c87604111fe83889301b8ca713ff6b9efd779",
    "docs/data/lieux-historique/departements-2023.geojson": "9119796d2ad0387ae551e7c0bd92e1177f06a763",
    "docs/data/lieux-historique/departements-2024.geojson": "9ea89cfe224a73607c1cf51ffe825d38e3e27aa6",
    "docs/data/lieux-historique/departements-2025.geojson": "73c7ea288f31bc633e1e1f30031f876fdbefa88a",
    "docs/data/lieux-historique/departements-2026.geojson": "73cf53870e9ceb6fc16eba1c7ff487837ac144d7",
    "docs/data/lieux-historique/regions-2015.geojson": "715228912b363d0207fe27ca7665b2169ea70b22",
    "docs/data/lieux-historique/regions-2016.geojson": "ac9971a7671a8fbdef9b0fb350439dc4b8f14bb9",
    "docs/data/lieux-historique/regions-2017.geojson": "6db59507ee3ada6d51eaf263f43f07def003eddb",
    "docs/data/lieux-historique/regions-2018.geojson": "f70ae3f22518096ea11d283dcfe99b97d6cf00b1",
    "docs/data/lieux-historique/regions-2019.geojson": "71b4180fe6ad4d34dcc79173a37bacb978af33b4",
    "docs/data/lieux-historique/regions-2020.geojson": "c155f303dd7280b60f125a827c178162c8d09e11",
    "docs/data/lieux-historique/regions-2021.geojson": "5ef771d91d7cd2183172e7cf17af00630d9bd870",
    "docs/data/lieux-historique/regions-2022.geojson": "e37e081c82a9847d61f756c3f45151500cfed0ba",
    "docs/data/lieux-historique/regions-2023.geojson": "0e074f7a2a273e68f86228a64b7e54639f41964f",
    "docs/data/lieux-historique/regions-2024.geojson": "ebbb1840288de34ef9ef98c5b3635d8d44be5ff1",
    "docs/data/lieux-historique/regions-2025.geojson": "b52591dec0d7b08f1a67ecb33ea36460fce904f8",
    "docs/data/lieux-historique/regions-2026.geojson": "2107000d476c95ec0ec56ffab20e29164d49b479"
}
TOL=1e-10
def require(ok,msg):
    if not ok: raise ValueError(msg)
def read(path):
    raw=(ROOT/path).read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==SOURCES[path],"source modifiée : "+path)
    return json.loads(raw),len(raw),hashlib.sha256(raw).hexdigest()
def audit(path,level,year):
    fc,size,sha=read(path)
    require(fc["type"]=="FeatureCollection" and fc["provenance"]["cog_au_premier_janvier"]==str(year),"provenance "+path)
    rows={}
    invalid=[]
    for f in fc["features"]:
        p=f["properties"]
        c=p["code"]
        require(c not in rows and p["annee"]==year and p["niveau"]==level,"identité "+path)
        g=shape(f["geometry"])
        rows[c]=(p,g)
        if g.is_empty or not g.is_valid or g.geom_type not in ("Polygon","MultiPolygon") or g.area<=0:
            invalid.append({"code":c,"reason":explain_validity(g),"type":g.geom_type})
    expected=(22 if year==2015 else 13) if level=="region" and year<=2016 else 96 if level=="departement" and year<=2016 else 18 if level=="region" else 101
    require(len(rows)==expected,"effectif "+path)
    overlaps=[]
    edge_valid=None
    if not invalid:
        codes=sorted(rows)
        gs=[rows[c][1] for c in codes]
        tree=STRtree(gs)
        for i,g in enumerate(gs):
            for j in sorted(map(int,tree.query(g,predicate="intersects"))):
                if j<=i: continue
                a=g.intersection(gs[j]).area
                if a>0: overlaps.append({"a":codes[i],"b":codes[j],"area_deg2":a})
        edge_valid=bool(coverage_is_valid(gs))
    return rows,{"path":path,"sha256":sha,"bytes":size,"feature_count":len(rows),"invalid":invalid,"overlaps":overlaps,"overlaps_above_tolerance":sum(x["area_deg2"]>TOL for x in overlaps),"max_overlap_deg2":max((x["area_deg2"] for x in overlaps),default=0),"coverage_edges_valid":edge_valid,"provenance":fc["provenance"]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    dest=parser.parse_args().output.resolve()
    require(not dest.is_relative_to((ROOT/"docs").resolve()) and not dest.exists(),"sortie interdite/existante")
    require(shapely.__version__=="2.1.2","version Shapely")
    years=[]
    for y in range(2015,2027):
        dep,dr=audit(f"docs/data/lieux-historique/departements-{y}.geojson","departement",y)
        reg,rr=audit(f"docs/data/lieux-historique/regions-{y}.geojson","region",y)
        issues=[]
        for c,(p,g) in sorted(dep.items()):
            if p.get("code_region_parent") is not None and p["code_region_parent"] not in reg:
                issues.append({"department":c,"parent":p["code_region_parent"]})
        # Composition documentaire de la région : ne pas inférer les rattachements depuis les intersections.
        regional_members={}
        for c,(p,g) in sorted(reg.items()):
            members=p.get("departements")
            if not isinstance(members,list) or not members or not set(members)<=set(dep) or len(members)!=len(set(members)):
                issues.append({"region":c,"invalid_members":members})
            else: regional_members[c]=members
        flat=[c for members in regional_members.values() for c in members]
        if len(flat)!=len(set(flat)) or set(flat)!=set(dep):
            issues.append({"region_members_partition":False})
        differences=[]
        if not (dr["invalid"] or rr["invalid"] or issues):
            for c,members in regional_members.items():
                ref=union_all([dep[k][1] for k in sorted(members)])
                difference=reg[c][1].symmetric_difference(ref).area
                differences.append({"region":c,"difference_deg2":difference})
        years.append({"year":y,"departements":dr,"regions":rr,"membership_issues":issues,"region_vs_department_unions":differences})
        print(json.dumps({"year":y,"dep_invalid":len(dr["invalid"]),"reg_invalid":len(rr["invalid"]),"dep_pairs_positive":len(dr["overlaps"]),"reg_pairs_positive":len(rr["overlaps"]),"dep_pairs_above_tol":dr["overlaps_above_tolerance"],"reg_pairs_above_tol":rr["overlaps_above_tolerance"],"dep_coverage_edges_valid":dr["coverage_edges_valid"],"reg_coverage_edges_valid":rr["coverage_edges_valid"],"membership_issues":len(issues),"max_union_difference_deg2":max((d["difference_deg2"] for d in differences),default=None)},ensure_ascii=False))
    dest.mkdir(parents=True)
    report={"status":"DIAGNOSTIC_NON_PUBLIABLE","note":"Les anomalies sont signalées, pas corrigées ; réussite du job = diagnostic exécuté, non validation des fonds.","tolerance_deg2":TOL,"shapely":shapely.__version__,"geos":shapely.geos_version_string,"years":years}
    (dest/"rapport-g04-fonds-annuels.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":
    main()
