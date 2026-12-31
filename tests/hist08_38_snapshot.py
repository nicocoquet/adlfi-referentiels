"""Témoin immuable HIST08.38 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_38="ad263d755e957dcc06ac27896759a3a52bd62903"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_38+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
