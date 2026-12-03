#!/usr/bin/env python3
"""Table des achats théoriques du relevé en direct (règle T0 : tous marchés, milieu 0,990-0,995), avec leurs
caractéristiques et une issue approchée d'après les observations elles-mêmes (sans appel réseau).

  python3 -I sousgroupes_table.py <dossier data du dépôt> <sortie.json>

Issue approchée : pour un achat du côté s d'un marché, « perdu » si le dernier passage du marché dans la zone
0,98-0,999 est du côté opposé ; « gagné » si c'est du même côté ; le règlement exact n'est pas dans le dépôt.
"""
import sys, json, gzip, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from polymarket_live import category, RULES

d, out = sys.argv[1], sys.argv[2]
meta = {}
for line in open(os.path.join(d, "meta.jsonl")):
    m = json.loads(line)
    meta[m["id"]] = m
T0 = RULES[3]
buy = {}            # (id, s) -> observation d'achat
first_in = {}       # (id, s) -> première observation dans la zone
last_in = {}        # (id, s) -> dernière observation dans la zone (t, a, b)
last_gone = {}      # (id, s) -> dernière sortie de zone (t, a, b)
last_cred = {}      # (id, s) -> dernière observation dans la zone avec un acheteur à 0,90 ou plus (t, a, b)
first_cred = {}     # (id, s) -> première observation de ce type
win = {}            # (id, s, fenêtre) -> première observation qui vérifie la règle T0 dans cette fenêtre
n_obs = 0
tmax = 0
for name in sorted(os.listdir(d)):
    if not name.startswith("obs"):
        continue
    op = gzip.open if name.endswith(".gz") else open
    with op(os.path.join(d, name), "rt") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            k = (r["id"], r["s"])
            tmax = max(tmax, r["t"])
            if r.get("gone"):
                last_gone[k] = (r["t"], r.get("a"), r.get("b"))
                continue
            n_obs += 1
            if k not in first_in:
                first_in[k] = r["t"]
            last_in[k] = (r["t"], r["a"], r.get("b") or 0)
            bid = r.get("b") or 0
            if bid >= 0.90:
                last_cred[k] = (r["t"], r["a"], bid)
                if k not in first_cred:
                    first_cred[k] = r["t"]
            if bid < T0["b_min"] or r["a"] > T0["p_max"]:
                continue
            mid = (r["a"] + bid) / 2
            if not (T0["m_min"] - 1e-9 <= mid <= T0["m_max"] + 1e-9):
                continue
            if r["id"] not in meta:
                continue
            m = meta[r["id"]]
            if m.get("gst"):
                dt = (r["t"] - m["gst"]) / 3600000
                w = "S:avant" if dt < 0 else "S:0-2h" if dt < 2 else "S:2-4h" if dt < 4 else "S:4h+"
            else:
                dt = ((m.get("end") or 0) - r["t"]) / 3600000
                w = "E:apres" if dt <= 0 else "E:<1h" if dt < 1 else "E:1-24h" if dt < 24 else "E:>24h"
            if (k[0], k[1], w) not in win:
                win[(k[0], k[1], w)] = r
            if k not in buy:
                r["w"] = w
                buy[k] = r
rows = []
for (mid_, s), r in buy.items():
    m = meta[mid_]
    cat, sub, fee, disc = category(m)
    opp = (mid_, 1 - s)
    li, lo = last_in[(mid_, s)], last_in.get(opp)
    lg = last_gone.get((mid_, s))
    rows.append({"id": mid_, "s": s, "t": r["t"], "a": r["a"], "b": r.get("b") or 0, "as": r.get("as"), "bs": r.get("bs"), "s995": r.get("s995"),
                 "s999": r.get("s999"), "h": r.get("h"), "cat": cat, "sub": sub, "fee": fee, "disc": disc, "gst": m.get("gst"), "end": m.get("end"),
                 "v": m.get("v"), "ft": m.get("ft"), "smt": m.get("smt"), "q": m.get("q"), "ev": m.get("ev"), "sl": m.get("sl"),
                 "first_in": first_in[(mid_, s)], "last_same": li, "last_opp": lo, "gone": lg, "w": r["w"],
                 "cred_same": last_cred.get((mid_, s)), "cred_opp": last_cred.get(opp), "first_cred_opp": first_cred.get(opp)})
byk = {}
for (i2, s2, w), x in win.items():
    byk.setdefault((i2, s2), {})[w] = [x["t"], x["a"], x.get("b") or 0, x.get("s995"), x.get("s999"), x.get("as")]
for row in rows:
    row["wins"] = byk.get((row["id"], row["s"]), {})
json.dump({"n_obs": n_obs, "tmax": tmax, "marches": len({k[0] for k in last_in}), "rows": rows}, open(out, "w"))
print(n_obs, "observations hors sorties ;", len({k[0] for k in last_in}), "marchés observés ;", len(rows), "achats T0 (réglés ou non)")
