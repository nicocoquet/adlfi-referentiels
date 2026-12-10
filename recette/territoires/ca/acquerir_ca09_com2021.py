#!/usr/bin/env python3
"""Acquisition candidate, sans publication ni restitution historique."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import quote

HOSTS = ["files.opendatarchives.fr","mirror1.opendatarchives.fr","mirror2.opendatarchives.fr"]
BASE = "/professionnels.ign.fr/bdtopo/"
EDITION = "BDTOPO_3-0_2021-03-15"
def open_url(url):
    return urlopen(Request(url,headers={"User-Agent":"AdlFI-source-inventory/1.0"}),timeout=45)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    report={"status":"DIAGNOSTIC_NON_PUBLIABLE","edition":EDITION,"attempts":[],"sources":{}}
    try:
        for host in HOSTS:
            try:
                url="https://"+host+BASE+"all.md5"
                with open_url(url) as f: raw=f.read()
                entries=[]
                for line in raw.decode("utf-8-sig").splitlines():
                    m=re.match(r"^([0-9a-fA-F]{32})\s+\*?(.+)$",line)
                    if m and EDITION in m[2]: entries.append((m[1].lower(),m[2].removeprefix("./")))
                if not entries: raise ValueError("No matching edition in checksum catalogue")
                (a.output/"all.md5").write_bytes(raw)
                report["catalogue"]={"url":url,"sha256":hashlib.sha256(raw).hexdigest()}
                break
            except Exception as e: report["attempts"].append({"host":host,"stage":"catalogue","error":str(e)})
        else:
            report["acquisition_status"]="CATALOGUE_UNAVAILABLE"
            return
        for code in ("977","978"):
            candidates=sorted({(md5,path) for md5,path in entries if re.search(r"D"+code+r"(?![0-9])",path,re.I) and path.lower().endswith(".7z") and "SHP" in path.upper()})
            report["sources"][code]={"candidates":candidates,"status":"UNRESOLVED"}
            if len(candidates)!=1: continue
            md5,path=candidates[0]
            relative=path[path.index(EDITION):]
            if ".." in Path(relative).parts: raise ValueError("Unsafe path")
            target=a.output/Path(relative).name
            for host in HOSTS:
                url="https://"+host+BASE+quote(relative,safe="/")
                try:
                    h=hashlib.md5(usedforsecurity=False); s=hashlib.sha256()
                    with open_url(url) as f,target.open("wb") as out:
                        while chunk:=f.read(1024*1024):
                            h.update(chunk);s.update(chunk);out.write(chunk)
                    if h.hexdigest()!=md5: raise ValueError("MD5 mismatch")
                    report["sources"][code].update(status="ACQUIRED_MD5_MATCH",url=url,sha256=s.hexdigest(),md5=md5,bytes=target.stat().st_size,file=target.name)
                    break
                except Exception as e:
                    target.unlink(missing_ok=True)
                    report["attempts"].append({"url":url,"error":str(e)})
        if any(report["sources"].get(c,{}).get("status")!="ACQUIRED_MD5_MATCH" for c in ("977","978")):
            report["acquisition_status"]="INCOMPLETE"
        else:
            report["acquisition_status"]="COMPLETE"
    finally:
        (a.output/"rapport_CA09_4B_2B.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
        print(json.dumps(report,indent=2,ensure_ascii=False))
if __name__=="__main__": main()
