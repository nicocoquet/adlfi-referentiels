"""Témoin immuable HIST08.28 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_28="3c88b21aa808c9e6d1d57a1ea7d5d14a8251b148"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_28+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
