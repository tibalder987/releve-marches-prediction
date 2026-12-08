#!/usr/bin/env python3
"""Lecture exploratoire : un ordre d'achat posé de 100 $ aurait-il été servi ? (14 jours de carnets relevés)

  python3 -I recherche_file_pose.py <dossier data du relevé> <dossier des transactions 14 jours> <reglements.jsonl.gz>

Pour chaque marché et chaque règle P1, P2, P3 (recherche/REGLE_POSE.md), première photo du carnet dans la fenêtre où
le meilleur acheteur du favori est dans la tranche de prix. À cet instant, deux façons de poser 100 $ :
  A. au prix du meilleur acheteur, derrière la quantité déjà affichée : servi quand les ventes réelles du favori à ce
     prix ou moins, après la photo, dépassent cette quantité plus la nôtre (sans compter les annulations devant nous,
     ce qui est prudent) ;
  B. un cran au-dessus (prix + 0,001), si le vendeur est au moins deux crans plus haut : seuls en tête, servis dès
     que les ventes réelles à ce prix ou moins couvrent nos parts.
Pour comparaison, C : le modèle des 3 ans (première vente réelle d'au moins 100 $ dans la tranche, après la photo).
Rend, par règle et par façon : tentatives, ordres servis, pertes parmi les servis, résultat par ordre servi.
"""
import sys, os, json, gzip, glob
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from recherche_histo import classe

data, trd, regp = sys.argv[1], sys.argv[2], sys.argv[3]
meta = {}
for line in open(os.path.join(data, "meta.jsonl")):
    m = json.loads(line)
    m["k"] = classe(m)
    meta[m["id"]] = m
pay = {}
with gzip.open(regp, "rt") as f:
    for line in f:
        r = json.loads(line)
        if r.get("pay"):
            pay[str(r["id"])] = r["pay"]
trades = {}
for p in glob.glob(os.path.join(trd, "trades-*.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for line in f:
            x = json.loads(line)
            trades[x["id"]] = sorted(x["tr"])

REGLES = {"P1": ("sport", 0.9955, 0.9995, 3, 24), "P2": ("sport", 0.99, 0.9955, 3, 24), "P3": ("autres", 0.98, 0.99, 0, 24)}
photos = {}
for p in sorted(glob.glob(os.path.join(data, "obs-*.jsonl*"))):
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "rt") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("gone"):
                continue
            m = meta.get(r["id"])
            if m is None:
                continue
            b = r.get("b") or 0
            for nom, (k, lo, hi, dmin, dmax) in REGLES.items():
                if (nom, r["id"]) in photos or m["k"] != k:
                    continue
                ref = m["gst"] if k == "sport" else m["end"]
                if not ref:
                    continue
                dl = (r["t"] - ref) / 3600000
                if dmin <= dl < dmax and lo <= b < hi:
                    photos[(nom, r["id"])] = (r["t"] / 1000, r["s"], b, r.get("bs") or 0, r.get("a") or 1, ref / 1000 + dmax * 3600)

res = defaultdict(lambda: [0, 0, 0, 0.0])       # tentatives, servis, pertes, résultat
for (nom, i), (t0, s, b0, bs0, a0, t_fin) in photos.items():
    if i not in pay or i not in trades:
        continue
    pv = pay[i][s]
    ventes = []
    for t, idx, buy, pr, z in trades[i]:
        if t <= t0 or t >= t_fin:
            continue
        if idx == s and not buy:
            ventes.append((t, pr, z))
        elif idx != s and buy:
            ventes.append((t, round(1 - pr, 4), z))
    lo, hi = REGLES[nom][1], REGLES[nom][2]
    # A : file au prix du meilleur acheteur
    nos = 100.0 / b0
    cum, servi = 0.0, False
    for t, pr, z in ventes:
        if pr <= b0 + 1e-9:
            cum += z
            if cum >= bs0 + nos:
                servi = True
                break
    # B : un cran au-dessus
    pb = round(b0 + 0.001, 4)
    servi_b = False
    if pb <= 0.999 and a0 >= pb + 0.001 - 1e-9:
        nos_b, cum_b = 100.0 / pb, 0.0
        for t, pr, z in ventes:
            if pr <= pb + 1e-9:
                cum_b += z
                if cum_b >= nos_b:
                    servi_b = True
                    break
    # C : première vente d'au moins 100 $ dans la tranche
    pc = None
    for t, pr, z in ventes:
        if lo <= pr < hi and z * pr >= 100:
            pc = pr
            break
    for mode, ok, prix in (("A file", servi, b0), ("B un cran au-dessus", servi_b, pb), ("C première vente", pc is not None, pc)):
        x = res[(nom, mode)]
        x[0] += 1
        if ok:
            x[1] += 1
            x[2] += 1 if pv < 1 else 0
            x[3] += (100.0 / prix) * (pv - prix)
print("règle  façon                  tentatives  servis  (taux)   pertes  résultat par ordre servi")
for (nom, mode), (n, s_, L, pnl) in sorted(res.items()):
    print(f"{nom}    {mode:22s} {n:8d} {s_:8d}  ({100*s_/max(n,1):5.1f} %) {L:6d}   {pnl/max(s_,1):+.3f} $ ({100*pnl/max(s_,1)/100:+.3f} %)")
