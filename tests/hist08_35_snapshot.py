"""Témoin immuable HIST08.35 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_35="61f167c569573afd3e2e4d5c25bab8ff249f0cbe"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_35+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
