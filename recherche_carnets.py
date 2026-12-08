#!/usr/bin/env python3
"""Recherche élargie sur les carnets relevés : extraction pour H3 à H9 (recherche/HYPOTHESES.md).

  python3 -I recherche_carnets.py <dossier data> <reglements.jsonl.gz> <sortie.json>

Lecture seule, aucun appel réseau. Une passe sur les relevés obs-* dans l'ordre du temps. Sorties :
  dips   : première sortie de zone vers le bas d'une issue déjà vue avec un acheteur à 0,95 ou plus (H3)
  t0     : achats du témoin, avec durée de présence, sorties passées, marchés du même événement dans la zone (H6, H7, H9)
  p30, p120 : achats du témoin retardés jusqu'à 30 min ou 2 h de présence continue (H4)
  bids   : première photo de chaque issue pour chaque niveau du meilleur acheteur (H5, H8)
  serre  : carnet serré, meilleur acheteur à 0,997 ou plus : première photo (a), après 30 min (b), après 2 h (c) (H12)
  asks   : première photo de chaque issue pour chaque niveau du meilleur vendeur, acheteur à 0,95 ou plus (repère pour H1)
"""
import sys, json, gzip, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from polymarket_live import category

d, regp, outp = sys.argv[1], sys.argv[2], sys.argv[3]
meta = {}
for line in open(os.path.join(d, "meta.jsonl")):
    m = json.loads(line)
    meta[m["id"]] = m
reg = {}
with gzip.open(regp, "rt") as f:
    for line in f:
        r = json.loads(line)
        if r.get("pay"):
            reg[str(r["id"])] = r["pay"]

BIDS = ((0.95, 0.98, "0,95-0,979"), (0.98, 0.99, "0,98-0,989"), (0.99, 0.995, "0,990-0,994"), (0.995, 1.0, "0,995-0,998"))
ASKS = ((0.98, 0.99, "0,980-0,989"), (0.99, 0.9955, "0,990-0,995"), (0.9955, 0.9985, "0,996-0,998"), (0.9985, 1.0, "0,999"))
st = {}
ev_last = {}
dips, t0, p30, p120, bids, asks, serre = [], [], [], [], [], [], []
n = 0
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
            i = r["id"]
            if i not in meta:
                continue
            k = (i, r["s"])
            s = st.get(k)
            if s is None:
                s = st[k] = {"cred": False, "dip": False, "run": None, "last": 0, "exits": 0, "t0": False, "p30": False, "p120": False, "bid": set(), "ask": set(), "srun": None, "slast": 0, "sdone": set()}
            t = r["t"]
            if r.get("gone"):
                a = r.get("a")
                if a is not None and a < 0.98 and s["cred"] and not s["dip"]:
                    s["dip"] = True
                    dips.append({"id": i, "s": r["s"], "t": t, "a": a, "b": r.get("b") or 0, "h": r.get("h"), "exits": s["exits"]})
                s["exits"] += 1
                s["run"] = None
                s["srun"] = None
                continue
            n += 1
            a, b = r["a"], r.get("b") or 0
            ev = meta[i].get("ev") or i
            ev_last.setdefault(ev, {})[i] = t
            if b >= 0.95:
                s["cred"] = True
                if s["run"] is None or t - s["last"] > 15 * 60000:
                    s["run"] = t
                s["last"] = t
            else:
                s["run"] = None
            for lo, hi, lab in BIDS:
                if lo - 1e-9 <= b < hi - 1e-9 and lab not in s["bid"]:
                    s["bid"].add(lab)
                    bids.append({"id": i, "s": r["s"], "t": t, "a": a, "b": b, "bs": r.get("bs"), "lab": lab})
            if b >= 0.997 - 1e-9:
                if s["srun"] is None or t - s["slast"] > 15 * 60000:
                    s["srun"] = t
                s["slast"] = t
                sd = (t - s["srun"]) / 60000
                for lab, need in (("a", 0), ("b", 30), ("c", 120)):
                    if sd >= need and lab not in s["sdone"]:
                        s["sdone"].add(lab)
                        serre.append({"id": i, "s": r["s"], "t": t, "a": a, "b": b, "as": r.get("as"), "s995": r.get("s995"), "s999": r.get("s999"), "lab": lab, "dur": round(sd, 1)})
            else:
                s["srun"] = None
            if b >= 0.95:
                for lo, hi, lab in ASKS:
                    if lo - 1e-9 <= a < hi and lab not in s["ask"]:
                        s["ask"].add(lab)
                        asks.append({"id": i, "s": r["s"], "t": t, "a": a, "b": b, "as": r.get("as"), "s995": r.get("s995"), "s999": r.get("s999"), "lab": lab})
            if b >= 0.95 and a <= 0.999 and 0.990 - 1e-9 <= (a + b) / 2 <= 0.995 + 1e-9:
                base = {"id": i, "s": r["s"], "t": t, "a": a, "b": b, "as": r.get("as"), "bs": r.get("bs"), "s995": r.get("s995"), "s999": r.get("s999"), "h": r.get("h")}
                dur = (t - s["run"]) / 60000 if s["run"] else 0
                if not s["t0"]:
                    s["t0"] = True
                    nev = sum(1 for j, tj in ev_last[ev].items() if j != i and t - tj <= 600000)
                    t0.append(dict(base, dur=round(dur, 1), exits=s["exits"], nev=nev))
                if dur >= 30 and not s["p30"]:
                    s["p30"] = True
                    p30.append(dict(base, dur=round(dur, 1)))
                if dur >= 120 and not s["p120"]:
                    s["p120"] = True
                    p120.append(dict(base, dur=round(dur, 1)))


def enrich(rows):
    out = []
    for r in rows:
        m = meta[r["id"]]
        cat, sub, fee, disc = category(m)
        pay = reg.get(str(r["id"]))
        r.update(cat=cat, sub=sub, fee=fee, disc=disc, ev=m.get("ev") or r["id"], gst=m.get("gst"), end=m.get("end"), v=m.get("v"), q=m.get("q"),
                 pay=None if pay is None else pay[r["s"]], pay_opp=None if pay is None else pay[1 - r["s"]])
        out.append(r)
    return out


json.dump({"n_obs": n, "dips": enrich(dips), "t0": enrich(t0), "p30": enrich(p30), "p120": enrich(p120), "bids": enrich(bids), "asks": enrich(asks), "serre": enrich(serre)}, open(outp, "w"))
print(n, "observations ;", len(dips), "sorties vers le bas ;", len(t0), "achats du témoin ;", len(p30), "à 30 min ;", len(p120), "à 2 h ;", len(bids), "premières photos par niveau d'acheteur ;", len(asks), "par niveau de vendeur ;", len(serre), "états de carnet serré")
