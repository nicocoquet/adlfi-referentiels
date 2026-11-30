#!/usr/bin/env python3
"""Importer une livraison qualifiée, sans modifier les références GeoJSON."""
import argparse
import hashlib
import json
import re
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path
from generer import HERE, read, require, sha
from verifier import verify

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True,help="Checkout G14 qualifié, propre")
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--docs",type=Path,required=True,help="Racine docs de la copie ou branche candidate")
    p.add_argument("--config",type=Path,default=HERE/"corpus.json")
    p.add_argument("--proof",type=Path,default=HERE/"rapport-g16-1-synthese.json")
    a=p.parse_args()
    source=a.source.resolve();docs=a.docs.resolve();dest=docs/"data/territoires-diffusion"
    require(docs.is_dir() and (docs/"data").is_dir(),"Racine docs absente")
    require(not dest.resolve().is_relative_to(source),"Destination dans le corpus")
    require(not dest.exists() and not dest.is_symlink(),"Distribution déjà présente")
    proof=read(a.proof)["report"];config=read(a.config)
    require(proof["source_commit"]==config["source_commit"],"Corpus/proof")
    with tempfile.TemporaryDirectory(prefix="g16-import-",dir=docs/"data") as tmp:
        stage=Path(tmp)/"distribution";stage.mkdir()
        with zipfile.ZipFile(a.archive) as z:
            infos=z.infolist();names=[i.filename for i in infos if not i.is_dir()]
            require(len(names)==len(set(names))==proof["distribution"]["files"],"Effectifs ZIP")
            require("manifest.json" in names,"Manifeste absent")
            manifest_raw=z.read("manifest.json")
            require(sha(manifest_raw)==proof["manifest_sha256"],"Empreinte manifeste")
            manifest=json.loads(manifest_raw)
            require(set(names)=={"manifest.json",*manifest["resources"]},"Inventaire ZIP")
            require(sum(i.file_size for i in infos if not i.is_dir())==proof["distribution"]["bytes"],"Volume ZIP")
            for info in infos:
                if info.is_dir():continue
                rel=info.filename
                require(rel=="manifest.json" or re.fullmatch(r"(topologies|metadata)/[a-f0-9]{64}\.json",rel),"Chemin ZIP")
                require(not stat.S_ISLNK(info.external_attr>>16),"Lien symbolique ZIP")
                target=stage/rel;target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(z.read(info))
        report=verify(source,config,stage)
        require(report==proof,"Rapport différent de G16.1")
        require(not dest.exists(),"Destination apparue")
        stage.rename(dest)
    print("G16 import",json.dumps({"archive_sha256":sha(a.archive.read_bytes()),"manifest_sha256":report["manifest_sha256"],"files":report["distribution"]["files"],"bytes":report["distribution"]["bytes"]}),flush=True)
if __name__=="__main__":main()
