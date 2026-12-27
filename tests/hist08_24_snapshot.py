"""Témoin immuable du lot HIST08.24 publié."""
import json
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
HIST08_24 = "aae70f96782841398e6c63d91d481e863dda27f3"

def snapshot_bytes(path):
    return subprocess.check_output(["git", "show", HIST08_24 + ":" + path], cwd=ROOT)

def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
