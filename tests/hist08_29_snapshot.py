"""Témoin immuable HIST08.29 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_29="0d8eff01946a4307b9f937078df1094d0ba5c0c1"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_29+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
