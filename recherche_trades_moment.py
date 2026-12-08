#!/usr/bin/env python3
"""Recherche élargie, lecture exploratoire (écrite APRÈS la lecture de la validation) : H10 selon le moment.

  python3 -I recherche_trades_moment.py <dossier file/recherche> <dossier data> <reglements.jsonl.gz>

Achats du favori par un preneur à 0,996-0,999, rendement par dollar engagé, frais déduits, selon le moment :
sport, heures écoulées depuis le début annoncé ; autres marchés, avant ou après la fin prévue.
Deux pondérations : toutes les parts ; 1 000 parts au plus par transaction. Découverte | validation.
"""
import sys, json, gzip, glob, os, random
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from polymarket_live import category

rd, dd, regp = sys.argv[1], sys.argv[2], sys.argv[3]
SPLIT = 1796083200
random.seed(20261208)
meta = {}
for line in open(os.path.join(dd, "meta.jsonl")):
    m = json.loads(line)
    meta[m["id"]] = m
reg = {}
with gzip.open(regp, "rt") as f:
    for line in f:
        r = json.loads(line)
        if r.get("pay"):
            reg[str(r["id"])] = r["pay"]
new = lambda: defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0, 0])   # gain, engagé, gain plafonné, engagé plafonné, n, n perdants
A = defaultdict(new)
for p in sorted(glob.glob(os.path.join(rd, "trades-*.jsonl.gz"))):
    with gzip.open(p, "rt") as f:
        for line in f:
            x = json.loads(line)
            i = x["id"]
            if i not in meta or str(i) not in reg:
                continue
            pay, m = reg[str(i)], meta[i]
            cat, _, fee, _ = category(m)
            ev = m.get("ev") or i
            for t, idx, buy, pr, z in x["tr"]:
                if pr >= 0.9955:
                    fav, pf, d = idx, pr, (1 if buy else -1)
                elif pr <= 0.0045:
                    fav, pf, d = 1 - idx, 1 - pr, (-1 if buy else 1)
                else:
                    continue
                if d != 1:
                    continue
                if cat == "sport" and m.get("gst"):
                    h = (t - m["gst"] / 1000) / 3600
                    mom = "sport, moins de 2 h après le début" if h < 2 else "sport, 2 à 3 h" if h < 3 else "sport, 3 à 5 h" if h < 5 else "sport, plus de 5 h"
                elif cat == "sport":
                    mom = "sport, sans heure de début"
                else:
                    g = "crypto" if cat == "crypto" else "météo" if cat == "meteo" else "autres"
                    h = (t - (m.get("end") or 0) / 1000) / 3600
                    mom = g + (", avant la fin prévue" if h < 0 else ", moins d'1 h après la fin" if h < 1 else ", 1 à 24 h après" if h < 24 else ", plus de 24 h après")
                ph = "D" if t < SPLIT else "V"
                f1 = fee * pf * (1 - pf)
                pv = pay[fav]
                q = min(z, 1000.0)
                for key in ((ph, mom, "0,996-0,998" if pf < 0.9985 else "0,999"), (ph, mom, "0,996-0,999")):
                    a = A[key][ev]
                    a[0] += z * (pv - pf - f1); a[1] += z * (pf + f1); a[2] += q * (pv - pf - f1); a[3] += q * (pf + f1); a[4] += 1; a[5] += 1 if pv < 1 else 0


def boot(by, num, den, B=1500):
    ev = list(by.values())
    tot = sum(e[den] for e in ev)
    if not ev or tot == 0:
        return (float("nan"),) * 3
    est = sum(e[num] for e in ev) / tot
    xs, n = [], len(ev)
    for _ in range(B):
        a = b = 0.0
        for _ in range(n):
            e = ev[random.randrange(n)]
            a += e[num]; b += e[den]
        if b:
            xs.append(a / b)
    xs.sort()
    return est, xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1]


moms = sorted({k[1] for k in A})
for cell in ("0,996-0,999", "0,996-0,998", "0,999"):
    print(f"\n--- preneur, favori acheté à {cell} : transactions (dont favori perdant), événements, engagé, rendement toutes parts [IC 95 %] ; rendement à 1 000 parts au plus par transaction [IC]")
    for mom in moms:
        out = []
        for ph in ("D", "V"):
            by = A.get((ph, mom, cell))
            if not by:
                out.append("(rien)")
                continue
            n = sum(e[4] for e in by.values()); L = sum(e[5] for e in by.values()); eng = sum(e[1] for e in by.values())
            b1, b2 = boot(by, 0, 1), boot(by, 2, 3)
            out.append(f"{n:6d} ({L:4d}) {len(by):5d} évén. {eng/1e3:8.0f} k$ {100*b1[0]:+.3f} % [{100*b1[1]:+.3f}/{100*b1[2]:+.3f}] ; {100*b2[0]:+.3f} % [{100*b2[1]:+.3f}/{100*b2[2]:+.3f}]")
        print(f"  {mom:36s} découverte {out[0]}  |  validation {out[1]}")
