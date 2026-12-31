"""Témoin immuable HIST08.37 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_37="ef0264d51adc1ae61c05efe956ae7324f781001f"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_37+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))
