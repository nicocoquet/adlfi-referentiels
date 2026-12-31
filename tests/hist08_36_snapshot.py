"""Témoin immuable HIST08.36 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_36="fed985cbd86d69f16984fd2a9ec9fb02ba271198"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_36+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
