"""Témoin immuable du lot HIST08.22 publié."""
import json
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
HIST08_22 = "ead9389716b5451597cffc3de301519a3cdc4014"

def snapshot_bytes(path):
    return subprocess.check_output(["git", "show", HIST08_22 + ":" + path], cwd=ROOT)

def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
