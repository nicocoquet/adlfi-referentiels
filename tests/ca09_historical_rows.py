import copy
from projeter_personnes_fonctions_ca09 import BNF_CORRECTIONS, DOI_ABSENTS_BASE

def restore_historical_rows(rows):
    result = copy.deepcopy(rows)
    bnf = {pid: (old, new) for pid, _, old, new, _ in BNF_CORRECTIONS}
    for row in result:
        if row.get("id") in bnf:
            old, new = bnf[row["id"]]
            if row["identifiers"]["bnf"] != new:
                raise AssertionError("Correction BnF divergente")
            row["identifiers"]["bnf"] = old
        if row.get("id") in DOI_ABSENTS_BASE:
            if row["doi"] is not None:
                raise AssertionError("Correction DOI divergente")
            row["doi"] = ""
    return result
