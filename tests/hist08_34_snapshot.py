"""Témoin immuable HIST08.34 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_34="caf75f9804abf011c56c28dbd769eef14bc17d21"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_34+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
