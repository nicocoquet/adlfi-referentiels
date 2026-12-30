"""Témoin immuable HIST08.31 publié."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HIST08_31="da6ccdea76255acdf246705d2aa4397582712e96"
def snapshot_bytes(path):
    return subprocess.check_output(["git","show",HIST08_31+":"+path],cwd=ROOT)
def snapshot_json(path):
    return json.loads(snapshot_bytes(path))


def historical_contributions():
    """Ordre et rangs historiques des contributions, non ceux du catalogue courant."""
    return snapshot_json("docs/data/personnes-articles.json")["contributions"]
