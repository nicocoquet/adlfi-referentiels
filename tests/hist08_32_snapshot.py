"""Témoin immuable HIST08.32 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_32="73a055dc823cb187f763afd62f176cc88dfef903"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_32+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
