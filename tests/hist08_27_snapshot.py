"""Témoin immuable HIST08.27 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_27="64c240ff777fc9c4dfdaf2ebcfed206acc0fc2e5"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_27+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
