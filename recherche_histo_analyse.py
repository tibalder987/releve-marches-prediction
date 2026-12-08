#!/usr/bin/env python3
"""Jugement de la règle figée dans recherche/REGLE_TEST.md sur les données de recherche_histo.py.

  python3 -I recherche_histo_analyse.py <dossier histo> [--apres AAAA-MM-JJTHH:MM:SSZ] [--avant ...] [--pertes N]

R1 : marché de sport à heure de début connue ; premier achat réel du favori à 0,996-0,999, d'au moins 5 parts,
     trois heures ou plus après l'heure de début annoncée.
R2 : autre marché (hors sport, crypto et météo) ; même achat à partir de la fin prévue.
Un achat par marché, mise de 1 000 $ au plus plafonnée au montant de la transaction. Frais : barème actuel par type
de marché (polymarket_live.category) ; résultat sans frais à côté. Perte : le favori ne paie pas 1.
Critère : au moins 150 achats ; borne haute de Wilson à 97,5 % du taux de perte sous g / (1 + g) ; borne basse à
97,5 % du rendement (rééchantillonnage des événements, 2 000 tirages) au-dessus de zéro.
--apres / --avant : ne garder que les achats dont la transaction tombe dans cet intervalle (test de 30 jours).
"""
import argparse
import glob
import gzip
import json
import math
import os
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from polymarket_live import category
from recherche_histo import classe, SPORT_LIGUES, SPORT_TXT, METEO_TXT
import re

CRYPTO_ANCIEN = re.compile(r"up or down|bitcoin|\bbtc\b|ethereum|\beth\b|solana|\bsol\b|\bxrp\b|dogecoin|\bdoge\b|\bbnb\b|"
                           r"crypto|\bhype\b|cardano|\bada\b|litecoin|\bltc\b", re.I)


def classe_ancienne(m):
    """Classement fautif du commit 4cc2838 (heure de début => sport), gardé pour comparaison."""
    ft = m.get("ft") or ""
    q = m.get("q") or ""
    lg = (m.get("ev") or "").split("-")[0].lower()
    if ft.startswith("sports") or m.get("gst") or m.get("smt") or lg in SPORT_LIGUES or SPORT_TXT.search(q):
        return "sport"
    if ft.startswith("crypto") or CRYPTO_ANCIEN.search(q):
        return "crypto"
    if ft.startswith("weather") or METEO_TXT.search(q):
        return "meteo"
    return "autres"

Z975 = 2.241403        # quantile bilatéral à 97,5 %
MISE = 1000.0


def wilson(n, k, z=Z975):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - h) / d), (c + h) / d)


def boot(rows, num, den, B=2000, lo=0.0125, hi=0.9875, seed=20261208):
    rnd = random.Random(seed)
    by = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        by[r["ev"]][0] += num(r)
        by[r["ev"]][1] += den(r)
    ev = list(by.values())
    tot = sum(e[1] for e in ev)
    if not ev or tot == 0:
        return None
    est = sum(e[0] for e in ev) / tot
    xs, n = [], len(ev)
    for _ in range(B):
        a = b = 0.0
        for _ in range(n):
            e = ev[rnd.randrange(n)]
            a += e[0]
            b += e[1]
        if b:
            xs.append(a / b)
    xs.sort()
    return est, xs[int(lo * len(xs))], xs[min(len(xs) - 1, int(hi * len(xs)))], n


def milliers(x):
    return f"{x:,.0f}".replace(",", " ")


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M")


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None


def charger(d, ancien=False):
    """Marchés listés (champs utiles seulement). Les transactions sont lues au fil de l'eau par construire()."""
    ms = {}
    for p in sorted(glob.glob(os.path.join(d, "marches-*.jsonl.gz"))):
        with gzip.open(p, "rt") as f:
            for line in f:
                try:
                    m = json.loads(line)
                except Exception:
                    continue
                m["k"] = classe_ancienne(m) if ancien else classe(m)
                if regle(m) is None:
                    continue
                ms[m["id"]] = {k: m.get(k) for k in ("id", "k", "gst", "end", "pay", "q", "ev", "ft", "smt", "sl", "v")}
    return ms


def lignes_trades(d):
    for p in sorted(glob.glob(os.path.join(d, "trades-*.jsonl.gz"))):
        try:
            with gzip.open(p, "rt") as f:
                for line in f:
                    try:
                        yield json.loads(line)
                    except Exception:
                        pass
        except Exception:
            pass


def regle(m):
    if m["k"] == "sport" and m.get("gst"):
        return "R1"
    if m["k"] == "autres" and m.get("end"):
        return "R2"
    return None


def achat(m, x, t_w, apres=None, avant=None):
    """Premier achat réel du favori à 0,996-0,999 (au moins 5 parts) à partir de t_w."""
    for t, idx, buy, p, z in sorted(x["tr"]):
        if t < t_w:
            continue
        if 0.9955 <= p < 0.9995:
            fav, pf, d = idx, p, (1 if buy else -1)
        elif 0.0005 < p <= 0.0045:
            fav, pf, d = 1 - idx, round(1 - p, 4), (-1 if buy else 1)
        else:
            continue
        if d != 1 or z < 5:
            continue
        if apres and t < apres:
            continue
        if avant and t >= avant:
            return None
        return t, fav, pf, z
    return None


def ligue(m):
    return (m.get("ev") or "").split("-")[0].lower() or "?"


def construire(ms, d, apres=None, avant=None):
    """Une passe sur les transactions : achats de la règle et, pour R1, achats entre 2 et 3 h (comparaison)."""
    rows, contraste, couverture, vus = [], [], defaultdict(lambda: defaultdict(int)), set()
    for x in lignes_trades(d):
        i = x["id"]
        m = ms.get(i)
        if m is None or i in vus:
            continue
        vus.add(i)
        r = regle(m)
        an = datetime.fromtimestamp((m["gst"] or m["end"]) / 1000, timezone.utc).year
        couverture[r]["lus_" + x["s"]] += 1
        couverture[r][f"lus_{an}"] += 1
        ref = m["gst"] / 1000 if r == "R1" else m["end"] / 1000
        essais = [(rows, ref + (3 * 3600 if r == "R1" else 0), None)]
        if r == "R1" and not (apres or avant):
            essais.append((contraste, ref + 2 * 3600, ref + 3 * 3600))
        for dest, t_w, t_max in essais:
            a = achat(m, x, t_w, apres, avant)
            if not a:
                continue
            t, fav, pf, z = a
            if t_max and t >= t_max:
                continue
            cat, sub, fee, disc = category(m)
            if r == "R1":
                fee = 0.05
            cost = min(MISE, z * pf)
            sh = cost / pf
            f = fee * pf * (1 - pf) * sh
            pay = m["pay"][fav]
            dest.append({"id": i, "r": r, "ev": m.get("ev") or i, "q": m["q"], "t": t, "an": datetime.fromtimestamp(t, timezone.utc).year,
                         "pf": pf, "cost": cost + f, "pnl": sh * (pay - pf) - f, "cost0": cost, "pnl0": sh * (pay - pf),
                         "gain_w": sh * (1 - pf) - f, "pay": pay, "loss": pay < 1, "delai": (t - ref) / 3600, "lg": ligue(m),
                         "cat": cat, "fee": fee, "v": m.get("v", 0), "src": x["s"]})
    for i, m in ms.items():
        r = regle(m)
        couverture[r]["eligibles"] += 1
        if i not in vus:
            couverture[r]["non_lus"] += 1
    return rows, contraste, couverture


def ligne(nom, rows, critere=False):
    n = len(rows)
    if n == 0:
        print(f"  {nom:44s} aucun achat")
        return None
    L = sum(r["loss"] for r in rows)
    ne = len({r["ev"] for r in rows})
    Le = len({r["ev"] for r in rows if r["loss"]})
    lo, hi = wilson(n, L)
    win = [r for r in rows if not r["loss"]]
    g = sum(r["gain_w"] for r in win) / sum(r["cost"] for r in win) if win else 0.0
    eq = g / (1 + g)
    bt = boot(rows, lambda r: r["pnl"], lambda r: r["cost"])
    b0 = boot(rows, lambda r: r["pnl0"], lambda r: r["cost0"])
    eng = sum(r["cost"] for r in rows)
    pnl = sum(r["pnl"] for r in rows)
    pm = sum(r["pf"] for r in rows) / n
    s = (f"  {nom:44s} {n:6d} achats ({ne:5d} évén.), {L:3d} pertes ({Le} évén.) : taux {100*L/n:.3f} % [{100*lo:.3f}-{100*hi:.3f}]"
         f" | seuil {100*eq:.3f} % | prix moyen {pm:.4f} | rendement {100*bt[0]:+.3f} % [{100*bt[1]:+.3f} / {100*bt[2]:+.3f}]"
         f" | sans frais {100*b0[0]:+.3f} % | engagé {milliers(eng)} $, résultat {'+' if pnl >= 0 else '-'}{milliers(abs(pnl))} $")
    if critere:
        a, b, c = n >= 150, hi < eq, bt[1] > 0
        s += f"\n      critère : (a) {'oui' if a else 'non'}  (b) {'oui' if b else 'non'}  (c) {'oui' if c else 'non'}  =>  {'RETENUE' if a and b and c else 'NON RETENUE'}"
    print(s)
    return {"n": n, "L": L, "hi": hi, "eq": eq, "ret": bt, "ret0": b0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--apres")
    ap.add_argument("--avant")
    ap.add_argument("--pertes", type=int, default=60)
    ap.add_argument("--ancien", action="store_true", help="classement fautif du 08/12 06:18 UTC, pour comparaison")
    a = ap.parse_args()
    ms = charger(a.dir, a.ancien)
    apres, avant = ts(a.apres), ts(a.avant)
    rows, contraste, cov = construire(ms, a.dir, apres, avant)
    nlus = sum(v for r in cov for k, v in cov[r].items() if k.startswith("lus_v") or k == "lus_0")
    print(f"=== {len(ms)} marchés éligibles, {nlus} lus" + (" ; classement fautif du 08/12 06:18 UTC" if a.ancien else "")
          + (f" ; achats du {a.apres} au {a.avant}" if apres or avant else ""))
    for r in ("R1", "R2"):
        print(f"  couverture {r} : " + ", ".join(f"{k} {v}" for k, v in sorted(cov[r].items())))
    res = {}
    for r, nom in (("R1", "R1 sport, 3 h et plus après le début"), ("R2", "R2 autres marchés, après la fin prévue")):
        rr = [x for x in rows if x["r"] == r]
        print(f"\n=== {nom}")
        res[r] = ligne("toute la période", rr, critere=True)
        ans = sorted({x["an"] for x in rr})
        negatif = False
        for an in ans:
            sub = [x for x in rr if x["an"] == an]
            o = ligne(f"année {an}", sub)
            if o and o["ret"][0] < 0:
                negatif = True
        if res[r]:
            print(f"      robustesse (aucune année négative) : {'oui' if not negatif else 'non'}")
        for lab, f in (("0,996-0,998", lambda x: x["pf"] < 0.9985), ("0,999", lambda x: x["pf"] >= 0.9985)):
            ligne("prix " + lab, [x for x in rr if f(x)])
        bornes = ((3, 5, "3-5 h"), (5, 24, "5-24 h"), (24, 1e9, "plus de 24 h")) if r == "R1" else ((0, 1, "0-1 h après la fin"), (1, 24, "1-24 h"), (24, 1e9, "plus de 24 h"))
        for lo, hi, lab in bornes:
            ligne("délai " + lab, [x for x in rr if lo <= x["delai"] < hi])
        if r == "R1":
            cnt = defaultdict(list)
            for x in rr:
                cnt[x["lg"]].append(x)
            for lg, sub in sorted(cnt.items(), key=lambda kv: -len(kv[1]))[:20]:
                ligne("ligue " + lg, sub)
        else:
            cnt = defaultdict(list)
            for x in rr:
                cnt[x["cat"]].append(x)
            for c, sub in sorted(cnt.items(), key=lambda kv: -len(kv[1])):
                ligne("catégorie " + c, sub)
        pertes = sorted((x for x in rr if x["loss"]), key=lambda x: x["t"])
        print(f"  pertes ({len(pertes)}) :")
        for x in pertes[:a.pertes]:
            print(f"    {iso(x['t'])} UTC  {x['pf']:.4f}  délai {x['delai']:6.1f} h  paie {x['pay']}  mise {x['cost']:7.0f} $  {x['lg']:8s} {x['q'][:90]}")
    if not (apres or avant):
        print("\n=== Comparaison : sport, achat entre 2 et 3 h après le début (hors règle)")
        ligne("2-3 h", contraste)
    json.dump({k: v for k, v in res.items() if v}, open(os.path.join("/tmp", "histo_resultat.json"), "w"), default=str)


if __name__ == "__main__":
    main()
