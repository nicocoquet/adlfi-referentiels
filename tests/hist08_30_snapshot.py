"""Témoin immuable HIST08.30 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_30="8ed869974e00c6740548df96f6a2764ae04f5f25"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_30+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
