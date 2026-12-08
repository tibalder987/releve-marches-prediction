#!/usr/bin/env python3
"""Évalue des variantes des règles R1 / R2 sur la table de découverte (recherche_histo_explore.py).

  python3 -I recherche_histo_variantes.py <table.json> <sortie.tsv>

Variante = mode (achat : premier achat réel du favori ; pose : première vente réelle du favori, que l'on aurait
achetée avec un ordre posé, sans frais) x tranche de prix x fenêtre de délai x montant minimal de la transaction
déclencheuse x rang (1re ou 3e transaction admissible). Mise fixe de 100 $ par marché. Tranches : groupe (ligue ou
catégorie), type de marché, volume du marché.
Pour chaque case : achats, pertes, taux, borne haute de Wilson à 95 %, seuil d'équilibre, rendement à mise fixe.
"""
import sys, json, math
from collections import defaultdict

rows = json.load(open(sys.argv[1]))
out = sys.argv[2]


def wilson_hi(n, k, z=1.959964):
    if n == 0:
        return 1.0
    p = k / n
    d = 1 + z * z / n
    return (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d


PRIX = {"0,95-0,979": (0.95, 0.98), "0,98-0,989": (0.98, 0.99), "0,990-0,995": (0.99, 0.9955), "0,996-0,998": (0.9955, 0.9985),
        "0,999": (0.9985, 0.9995), "0,990-0,999": (0.99, 0.9995), "0,996-0,999": (0.9955, 0.9995)}
DELAIS = {"R1": {"2-3 h": (2, 3), "3-5 h": (3, 5), "5-24 h": (5, 24), "3-24 h": (3, 24), "3 h et plus": (3, 1e9)},
          "R2": {"0-1 h": (0, 1), "1-24 h": (1, 24), "0-24 h": (0, 24), "0 h et plus": (0, 1e9)}}
MONTANTS = (0, 100, 1000, 10000)
RANGS = (1, 3)

res = []
for r in ("R1", "R2"):
    rr = [x for x in rows if x["r"] == r]
    for mode, dr in (("achat", 1), ("pose", -1)):
        for plab, (lo, hi) in PRIX.items():
            for dlab, (dmin, dmax) in DELAIS[r].items():
                for usd in MONTANTS:
                    for rang in RANGS:
                        tranches = defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0, set()])   # n, pertes, gain gagnants, résultat, engagé, événements
                        for x in rr:
                            c = 0
                            achat = None
                            for t, fav, pf, d_, z in x["tr"]:
                                dl = (t - x["ref"]) / 3600
                                if dl < dmin:
                                    continue
                                if dl >= dmax:
                                    break
                                if d_ != dr or not (lo <= pf < hi) or z * pf < max(usd, 5 * pf):
                                    continue
                                c += 1
                                if c == rang:
                                    achat = (fav, pf)
                                    break
                            if not achat:
                                continue
                            fav, pf = achat
                            pay = x["pay"][fav]
                            fee = x["fee"] if mode == "achat" else 0.0
                            sh = 100.0 / pf
                            f = fee * pf * (1 - pf) * sh
                            pnl = sh * (pay - pf) - f
                            gw = sh * (1 - pf) - f
                            keys = ["tous", "groupe:" + x["grp"], "type:" + x["type"]]
                            if x["v"] >= 100000:
                                keys.append("volume>=100k")
                            if r == "R1":
                                keys.append("groupe×type:" + x["grp"] + "/" + x["type"])
                            for k in keys:
                                s = tranches[k]
                                s[0] += 1
                                if pay < 1:
                                    s[1] += 1
                                else:
                                    s[2] += gw
                                s[3] += pnl
                                s[4] += 100.0 + f
                                s[5].add(x["ev"])
                        for k, (n, L, gw, pnl, eng, evs) in tranches.items():
                            g = gw / ((n - L) * 100.0) if n > L else 0.0
                            eq = g / (1 + g)
                            wh = wilson_hi(n, L)
                            res.append([r, mode, plab, dlab, usd, rang, k, n, len(evs), L, L / n, wh, eq, pnl / eng])
with open(out, "w") as f:
    f.write("regle\tmode\tprix\tdelai\tmontant_min\trang\ttranche\tachats\tevenements\tpertes\ttaux\twilson95_haut\tseuil\trendement\n")
    for x in res:
        f.write("\t".join(str(round(v, 6)) if isinstance(v, float) else str(v) for v in x) + "\n")
print(len(res), "cases")
