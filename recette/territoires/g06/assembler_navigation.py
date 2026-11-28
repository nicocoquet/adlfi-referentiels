#!/usr/bin/env python3
"""G06 : navigation croisée avec le JSON 1.65 réel, dans une copie de docs."""
import argparse, json, subprocess, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
RECIPE=ROOT/"recette/territoires"
MASTER_SHA="51fd60b9f0daaf4f93568007ac8c6a8da20b74e1b0e27820683c2238e02989bd"
NEW={f"ORG-{i:04d}" for i in range(757,773)}
VISIBLE=NEW-{"ORG-0772"}
COMMISSIONS={f"ORG-{i:04d}" for i in range(757,770)}
BASE="38cd0c2967943eab31d3401e3777df2237f79aca"

def require(ok,msg):
    if not ok: raise ValueError(msg)
def read(path):
    return json.loads(path.read_text(encoding="utf-8"))
def index(rows):
    by_id={x["id"]:x for x in rows}
    require(len(by_id)==len(rows),"identifiants dupliqués")
    return by_id
def patch(text,anchor,replacement):
    require(text.count(anchor)==1,"point d'intégration absent ou ambigu : "+anchor[:100])
    return text.replace(anchor,replacement,1)

def validate_catalogue(path):
    raw=path.read_bytes()
    after=json.loads(raw)
    before=json.loads(subprocess.check_output(["git","-C",str(ROOT),"show",BASE+":docs/data/organismes.json"]))
    require(after["provenance"]["source_sha256"]==MASTER_SHA,"maître source différent de 1.65")
    old,new=index(before["authorities"]),index(after["authorities"])
    require(set(new)==set(old)|NEW and len(old)==935 and len(new)==951,"effectifs autorités")
    require(all(new[k]==v for k,v in old.items()),"non-régression des 935 autorités")
    require(all(new[k]["kind"]=="ORG" and new[k]["classification"]["type"]=="instance_consultative" for k in NEW),"type")
    require(all(new[k]["presentation"]["visible"] and new[k]["validation"]["established"] for k in VISIBLE),"15 nouvelles autorités visibles et établies")
    require(not new["ORG-0772"]["presentation"]["visible"] and not new["ORG-0772"]["validation"]["established"],"ORG-0772 hors catalogue")
    require(sum(bool(r["presentation"]["visible"]) for r in new.values())==698,"698 autorités visibles")
    oldrel,newrel=index(before["relations"]),index(after["relations"])
    require(set(newrel)==set(oldrel)|{"REL-0345"} and len(newrel)==601,"relations")
    require(all(newrel[k]==v for k,v in oldrel.items()),"relations anciennes")
    rel=newrel["REL-0345"]
    require((rel["source"],rel["target"],rel["type"],rel["start"],rel["validation"])==("ORG-0770","ORG-0771","succession_institutionnelle","1995-03-14","valide"),"REL-0345")
    require(after["locations"]==before["locations"] and after["aliases"]==before["aliases"],"localisations et alias")
    for k,value in {"authorities":951,"organismes":751,"services":200,"catalog_included":698,"catalog_excluded":253}.items():
        require(after["totals"][k]==value,"total "+k)
    return raw

def build_links(reg,qual):
    ts={t["key"]:t for t in reg["territories"]}
    bs={b["version_key"]:b for b in qual["bindings"]}
    require({t["authority_id_candidate"] for t in ts.values()}==COMMISSIONS,"13 liens institutionnels")
    links={}
    for v in reg["versions"]:
        ident=ts[v["territory_key"]]["authority_id_candidate"]
        years=[y for s in qual["annual_states"] if v["key"] in s["versions"] for y in range(s["first_year"],s["last_year"]+1)]
        require(bool(years),"version sans état annuel")
        reference=int(bs[v["key"]]["reference_date"][:4])
        year=reference if reference in years else min(years)
        date=f"{year}-01-01"
        require(v["interval"]["from"]<=date and (not v["interval"]["to_exclusive"] or date<v["interval"]["to_exclusive"]),"date hors validité "+v["key"])
        links.setdefault(ident,[]).append({"version":v["key"],"year":year,"reference":reference,"zoom":"antilles" if v["territory_key"].endswith("-outre-mer") else "metropole"})
    require(set(links)==COMMISSIONS and sum(map(len,links.values()))==14,"couverture liens")
    require(sorted(x["year"] for x in links["ORG-0763"])==[2008,2015],"deux états outre-mer")
    return links

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--products",type=Path,required=True)
    parser.add_argument("--catalogue",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    out=a.output.resolve()
    require(not out.exists() and not out.is_relative_to(ROOT/"docs"),"sortie interdite/existante")
    raw=validate_catalogue(a.catalogue)
    links=build_links(read(RECIPE/"lot01-ressorts-candidates-v01.json"),read(RECIPE/"qualification-geometrique-g04-v01.json"))
    subprocess.run([sys.executable,str(RECIPE/"g05/assembler_prototype.py"),"--products",str(a.products),"--output",str(out)],check=True)
    (out/"data/organismes.json").write_bytes(raw)
    path=out/"data/territoires-prototype/registre.json"
    registry=read(path)
    registry["catalogue_links"]=sorted(links)
    path.write_text(json.dumps(registry,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    path=out/"assets/lieux-multiechelon.js"
    s=patch(path.read_text(encoding="utf-8"),"year,reference:()=>$('reference').checked","year,reference:()=>$('reference').checked,crossLinks:true")
    path.write_text(s,encoding="utf-8")
    path=out/"assets/organismes.js"
    s=path.read_text(encoding="utf-8")
    anchor="  function details(id,shouldUpdateHash=true){"
    code="  const territoireLinks="+json.dumps(links,ensure_ascii=False,separators=(",",":"))+";\n"
    code+="""
  function territoireBlock(r){
    const entries=territoireLinks[r.id];
    if(!r.presentation.visible||!r.validation.established||!entries)return '';
    return '<section class="detail-block"><h3>Ressorts de la recherche archéologique</h3><ul class="subtle-list">'+entries.map(e=>{
      const q=new URLSearchParams({annee:String(e.year),niveau:'region',zoom:e.zoom,ressort:r.id});
      return '<li><a class="organismes-ressort-link" href="../lieux/?'+esc(q.toString())+'">Consulter le ressort au 1er janvier '+esc(e.year)+'</a> <small>(contours de référence '+esc(e.reference)+')</small></li>';
    }).join('')+'</ul><p class="detail-desc">Compétence réglementaire, distincte des mandats et des opérations archéologiques. Le millésime des contours est indiqué dans Lieux.</p></section>';
  }
"""
    s=patch(s,anchor,code+anchor)
    anchor='    <section class="detail-block"><h3>Période d\'existence</h3>'
    s=patch(s,anchor,"    ${territoireBlock(r)}\n"+anchor)
    path.write_text(s,encoding="utf-8")
    print("G06 : catalogue 1.65 contrôlé ; 13 autorités, 14 liens chronologiques ; copie de recette uniquement.")
if __name__=="__main__":main()
