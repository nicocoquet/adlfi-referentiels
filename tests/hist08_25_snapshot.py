"""Témoin immuable du lot HIST08.25 publié."""
import json
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
HIST08_25 = "78ea7106f34b3b75d866ab227c21c8b98f75ac5f"

def snapshot_bytes(path):
    return subprocess.check_output(["git", "show", HIST08_25 + ":" + path], cwd=ROOT)

def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
