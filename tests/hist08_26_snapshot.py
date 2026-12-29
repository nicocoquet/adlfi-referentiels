"""Témoin immuable du lot HIST08.26 publié."""
import json
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
HIST08_26 = "43c5d72a85cd6e4671cf277cdb21a4d4d51f7e0b"

def snapshot_bytes(path):
    return subprocess.check_output(["git", "show", HIST08_26 + ":" + path], cwd=ROOT)

def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
