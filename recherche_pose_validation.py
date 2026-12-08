#!/usr/bin/env python3
"""Jugement des règles P1, P2, P3 (recherche/REGLE_POSE.md) sur la validation.

  python3 -I recherche_pose_validation.py <dossier histo> [--decouverte] [--apres ISO --avant ISO]

Validation : marchés absents des trois fichiers de découverte (trades-20261208-062026, -065200, -071244).
--decouverte : la même mesure sur la découverte seulement (contrôle du script, rien d'autre).
--apres / --avant : achats dont la vente tombe dans l'intervalle (test de 30 jours).
Critère : au moins 150 achats ; borne haute de Wilson à 98,33 % sous g / (1 + g) ; borne basse à 98,33 % du
rendement par mise (rééchantillonnage des événements, 2 000 tirages) au-dessus de zéro.
Descriptif : par année, rendement si l'on paie un cran de plus (0,001), durée entre l'achat et la clôture du marché.
"""
import sys, os, json, gzip, glob, math, random, argparse
from collections import defaultdict
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from recherche_histo import classe

DECOUVERTE = ("trades-20261208-062026.jsonl.gz", "trades-20261208-065200.jsonl.gz", "trades-20261208-071244.jsonl.gz")
REGLES = {"P1": ("sport", 0.9955, 0.9995, 3, 24), "P2": ("sport", 0.99, 0.9955, 3, 24), "P3": ("autres", 0.98, 0.99, 0, 24)}
Z = 2.394                      # quantile bilatéral à 98,33 %
NIV = (0.00833, 0.99167)


def wilson_hi(n, k, z=Z):
    if n == 0:
        return 1.0
    p = k / n
    d = 1 + z * z / n
    return (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d


def boot(rows, key="pnl", B=2000):
    by = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        by[r["ev"]][0] += r[key]
        by[r["ev"]][1] += 100.0
    ev = list(by.values())
    est = sum(e[0] for e in ev) / sum(e[1] for e in ev)
    rnd, xs, n = random.Random(20261208), [], len(ev)
    for _ in range(B):
        a = b = 0.0
        for _ in range(n):
            e = ev[rnd.randrange(n)]
            a += e[0]
            b += e[1]
        xs.append(a / b)
    xs.sort()
    return est, xs[int(NIV[0] * B)], xs[int(NIV[1] * B) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--decouverte", action="store_true")
    ap.add_argument("--apres")
    ap.add_argument("--avant")
    a = ap.parse_args()
    apres = datetime.fromisoformat(a.apres.replace("Z", "+00:00")).timestamp() if a.apres else None
    avant = datetime.fromisoformat(a.avant.replace("Z", "+00:00")).timestamp() if a.avant else None
    ms = {}
    for p in glob.glob(os.path.join(a.dir, "marches-*.jsonl.gz")):
        with gzip.open(p, "rt") as f:
            for line in f:
                m = json.loads(line)
                k = classe(m)
                if (k == "sport" and m["gst"]) or (k == "autres" and m["end"]):
                    ms[m["id"]] = {"k": k, "gst": m["gst"], "end": m["end"], "pay": m["pay"], "ev": m.get("ev") or m["id"],
                                   "cl": m.get("cl") or 0, "q": m["q"][:90], "lg": (m.get("ev") or "").split("-")[0]}
    fichiers = sorted(glob.glob(os.path.join(a.dir, "trades-*.jsonl.gz")))
    fichiers = [p for p in fichiers if (os.path.basename(p) in DECOUVERTE) == a.decouverte]
    rows, vus, lus = defaultdict(list), set(), 0
    for p in fichiers:
        with gzip.open(p, "rt") as f:
            for line in f:
                x = json.loads(line)
                m = ms.get(x["id"])
                if m is None or x["id"] in vus:
                    continue
                vus.add(x["id"])
                lus += 1
                tr = sorted(x["tr"])
                for nom, (k, lo, hi, dmin, dmax) in REGLES.items():
                    if m["k"] != k:
                        continue
                    ref = (m["gst"] if k == "sport" else m["end"]) / 1000
                    for t, idx, buy, pr, z in tr:
                        dl = (t - ref) / 3600
                        if dl < dmin:
                            continue
                        if dl >= dmax:
                            break
                        if pr >= 0.95:
                            fav, pf, d_ = idx, pr, (1 if buy else -1)
                        elif pr <= 0.05:
                            fav, pf, d_ = 1 - idx, round(1 - pr, 4), (-1 if buy else 1)
                        else:
                            continue
                        if d_ != -1 or not (lo <= pf < hi) or z * pf < 100:
                            continue
                        if apres and t < apres:
                            continue
                        if avant and t >= avant:
                            break
                        pv = m["pay"][fav]
                        sh, sh1 = 100.0 / pf, 100.0 / (pf + 0.001)
                        rows[nom].append({"ev": m["ev"], "an": datetime.fromtimestamp(t, timezone.utc).year, "pf": pf, "loss": pv < 1,
                                          "pnl": sh * (pv - pf), "pnl1": sh1 * (pv - pf - 0.001), "gw": sh * (1 - pf),
                                          "h": (m["cl"] / 1000 - t) / 3600 if m["cl"] else None, "t": t, "q": m["q"], "lg": m["lg"], "pay": pv})
                        break
    print(f"=== {'DÉCOUVERTE (contrôle)' if a.decouverte else 'VALIDATION'} : {lus} marchés lus, {len(fichiers)} fichiers"
          + (f" ; ventes du {a.apres} au {a.avant}" if apres or avant else ""))
    for nom in ("P1", "P2", "P3"):
        rs = rows[nom]
        n = len(rs)
        if n == 0:
            print(f"\n{nom} : aucun achat")
            continue
        L = sum(r["loss"] for r in rs)
        win = [r for r in rs if not r["loss"]]
        g = sum(r["gw"] for r in win) / (100.0 * len(win)) if win else 0.0
        eq = g / (1 + g)
        wh = wilson_hi(n, L)
        est, lo, hi = boot(rs)
        e1, l1, h1 = boot(rs, "pnl1")
        ok = n >= 150 and wh < eq and lo > 0
        ans = sorted({r["an"] for r in rs})
        par_an = {an: sum(r["pnl"] for r in rs if r["an"] == an) / (100.0 * sum(1 for r in rs if r["an"] == an)) for an in ans}
        hs = sorted(r["h"] for r in rs if r["h"] is not None and r["h"] >= 0)
        hmed = hs[len(hs) // 2] if hs else float("nan")
        h9 = hs[int(0.9 * len(hs))] if hs else float("nan")
        hmoy = sum(hs) / len(hs) if hs else float("nan")
        eng = f"{100 * n:,}".replace(",", " ")
        print(f"\n{nom} : {n} achats ({len({r['ev'] for r in rs})} événements), {L} pertes : taux {100*L/n:.3f} %, borne haute (98,33 %) {100*wh:.3f} %,"
              f" seuil {100*eq:.3f} % | rendement par mise {100*est:+.3f} % [{100*lo:+.3f} / {100*hi:+.3f}] | résultat {sum(r['pnl'] for r in rs):+.0f} $"
              f" pour {eng} $ engagés")
        print(f"    critère : (a) {'oui' if n >= 150 else 'non'} (b) {'oui' if wh < eq else 'non'} (c) {'oui' if lo > 0 else 'non'} => {'RETENUE' if ok else 'NON RETENUE'}"
              f" ; robuste (aucune année négative) : {'oui' if all(v >= 0 for v in par_an.values()) else 'non'}")
        print("    par année : " + " ; ".join(f"{an} {sum(1 for r in rs if r['an'] == an)} achats, {sum(r['loss'] for r in rs if r['an'] == an)} pertes, {100*v:+.3f} %" for an, v in par_an.items()))
        print(f"    en payant un cran de plus (0,001) : {100*e1:+.3f} % [{100*l1:+.3f} / {100*h1:+.3f}]")
        print(f"    durée achat -> clôture : médiane {hmed:.1f} h, 9e décile {h9:.1f} h, moyenne {hmoy:.1f} h"
              + (f" ; rendement par jour immobilisé ≈ {100*est*24/hmoy:+.3f} %" if hs and hmoy > 0 else ""))
        pertes = sorted((r for r in rs if r["loss"]), key=lambda r: r["t"])
        for r in pertes[:30]:
            print(f"      perte {datetime.fromtimestamp(r['t'], timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC  {r['pf']:.4f}  paie {r['pay']}  {r['lg']:8s} {r['q']}")


if __name__ == "__main__":
    main()
