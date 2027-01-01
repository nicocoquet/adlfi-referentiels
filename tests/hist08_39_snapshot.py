"""Témoin immuable HIST08.39 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_39="d6b428bb08c419ff6417f3dbcac261aa357553fe"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_39+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
