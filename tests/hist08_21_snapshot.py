"""Témoin immuable précédant l'enrichissement HIST08.22.
Les garanties de structure, unicité et intégrité du catalogue courant restent
testées sur les données courantes. Les empreintes de jalons sont historiques.
"""
import json
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
HIST08_21 = "a950da1b565c3221ea6447984b160161fa2f816d"

def snapshot_bytes(path):
    return subprocess.check_output(["git", "show", HIST08_21 + ":" + path], cwd=ROOT)

def snapshot_json(path):
    return json.loads(snapshot_bytes(path))

def historical_authorities():
    return snapshot_json("docs/data/personnes.json")["authorities"]
