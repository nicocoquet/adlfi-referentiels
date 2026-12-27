"""Témoin immuable du lot HIST08.23 publié."""
import json
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
HIST08_23 = "f0f742617227ab7e00e14f21d496ae84d1eeb90f"

def snapshot_bytes(path):
    return subprocess.check_output(["git", "show", HIST08_23 + ":" + path], cwd=ROOT)

def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
