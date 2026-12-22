#!/usr/bin/env python3
"""CA07.2D : compléter le corridor amont et le secteur de bifurcation.
Réemploi du moteur CA07.2A, sans modification de ses paramètres historiques.
Les fenêtres sont des emprises de prospection, non des limites attestées.
"""
import argparse
from pathlib import Path
import sys
import acquerir_ca07_gier as base

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--mode",choices=("amont","bifurcation"),required=True)
    a=p.parse_args()
    if a.mode=="amont":
        base.WINDOWS={"amont-sud":(4.63,45.53,4.70,45.557),"amont-nord":(4.63,45.55,4.70,45.58)}
        base.PIXEL=3
    else:
        base.WINDOWS={"bifurcation":(4.704,45.565,4.711,45.570)}
        base.PIXEL=1
    base.GENERAL=(min(b[0] for b in base.WINDOWS.values()),min(b[1] for b in base.WINDOWS.values()),max(b[2] for b in base.WINDOWS.values()),max(b[3] for b in base.WINDOWS.values()))
    sys.argv=[sys.argv[0],"--output",str(a.output)]
    base.main()

if __name__=="__main__":
    main()
