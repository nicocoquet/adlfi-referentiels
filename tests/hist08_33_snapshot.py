"""Témoin immuable HIST08.33 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_33="e5e044ce4cb7e7d31bdf35433b60e31bd8be8099"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_33+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
