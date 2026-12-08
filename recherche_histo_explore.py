#!/usr/bin/env python3
"""Exploration (découverte seulement) de variantes des règles R1 / R2 sur les données de recherche_histo.py.

  python3 -I recherche_histo_explore.py <dossier histo> <ids.txt> <sortie.json>

ids.txt : marchés de la découverte (lus au 08/12/2026 08:04 UTC, commit 95459c6). Rien d'autre n'est lu.
Pour chaque marché éligible, garde les transactions normalisées sur le favori après début + 2 h (sport) ou après la
fin prévue (autres) : [heure, prix du favori, +1 si le preneur achète le favori / -1 s'il le vend, parts].
Écrit un tableau compact par marché ; les variantes sont évaluées par recherche_histo_variantes.py.
"""
import sys, os, json, gzip, glob, re
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from recherche_histo import classe
from polymarket_live import category

d, ids_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
ids = set(open(ids_path).read().split())


def type_marche(m):
    smt = (m.get("smt") or "").lower()
    q = (m.get("q") or "").lower()
    if "draw" in q:
        return "nul"
    if smt in ("totals",) or "o/u" in q or "over/under" in q or re.search(r"total (goals|points|kills|maps|games|sets|runs)", q):
        return "total"
    if smt in ("spreads",) or "spread" in q or "handicap" in q or re.search(r"\(-?\d+\.5\)", q):
        return "handicap"
    if smt == "moneyline" or (" vs" in q and "?" not in q) or " win on " in q:
        return "vainqueur"
    return "autre"


GROUPES = {"nfl": "US", "nba": "US", "mlb": "US", "nhl": "US", "wnba": "US", "cfb": "college", "cbb": "college", "cwbb": "college",
           "atp": "tennis", "wta": "tennis", "itf": "tennis", "cs2": "esport", "dota2": "esport", "lol": "esport", "val": "esport",
           "r6": "esport", "cod": "esport", "rl": "esport", "ow": "esport", "ufc": "combat", "mma": "combat", "box": "combat"}

ms = {}
for p in glob.glob(os.path.join(d, "marches-*.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for line in f:
            m = json.loads(line)
            if m["id"] not in ids:
                continue
            m["k"] = classe(m)
            if m["k"] == "sport" and m["gst"]:
                m["r"] = "R1"
            elif m["k"] == "autres" and m["end"]:
                m["r"] = "R2"
            else:
                continue
            ms[m["id"]] = m

rows = []
for p in sorted(glob.glob(os.path.join(d, "trades-*.jsonl.gz"))):
    with gzip.open(p, "rt") as f:
        for line in f:
            x = json.loads(line)
            m = ms.get(x["id"])
            if m is None:
                continue
            ref = (m["gst"] if m["r"] == "R1" else m["end"]) / 1000
            t0 = ref + (2 * 3600 if m["r"] == "R1" else 0)
            tr = []
            for t, idx, buy, p_, z in sorted(x["tr"]):
                if t < t0:
                    continue
                if p_ >= 0.95:
                    fav, pf, dr = idx, p_, (1 if buy else -1)
                elif p_ <= 0.05:
                    fav, pf, dr = 1 - idx, round(1 - p_, 4), (-1 if buy else 1)
                else:
                    continue
                tr.append([t, fav, pf, dr, z])
            if not tr:
                continue
            cat, sub, fee, disc = category(m)
            lg = (m.get("ev") or "").split("-")[0].lower()
            rows.append({"id": m["id"], "r": m["r"], "ev": m.get("ev") or m["id"], "q": m["q"][:90], "ref": ref, "pay": m["pay"],
                         "v": m.get("v", 0), "lg": lg, "grp": GROUPES.get(lg, "football" if disc == "soccer" else "autre_sport") if m["r"] == "R1" else cat,
                         "type": type_marche(m) if m["r"] == "R1" else cat, "fee": 0.05 if m["r"] == "R1" else fee, "tr": tr,
                         "an": datetime.fromtimestamp(ref, timezone.utc).year})
json.dump(rows, open(out_path, "w"))
print(len(ms), "marchés éligibles en découverte ;", len(rows), "avec au moins une transaction normalisée dans la fenêtre")
