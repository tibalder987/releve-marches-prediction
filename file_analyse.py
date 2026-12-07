#!/usr/bin/env python3
"""Lecture de la mesure de file (file_5m.py) : ordres d'achat en attente à 0,99 ou plus sur l'issue gagnante des
marchés crypto « Up or Down » de 5 minutes, autour de la fin prévue.

  python3 -I file_analyse.py <dossier file du dépôt>

Le relevé garde aussi des marchés de 15 minutes (le filtre « 5m » du relevé les laisse passer) : ils sont comptés à part.
Pour chaque marché : l'issue gagnante est celle de la dernière ligne relevée après la fin. L'état du carnet à un
instant donné est la dernière ligne écrite avant cet instant (une ligne n'est écrite que si le carnet change et si
le meilleur acheteur est à 0,90 ou plus). Un marché n'est compté à un instant donné que s'il a encore une ligne à cet
instant ou après : sans cela on ne sait pas si le carnet est figé ou retiré. Montant en attente = somme prix x taille
des niveaux acheteurs à 0,99 ou plus (six meilleurs niveaux relevés).
Consommation : somme des baisses de ce montant entre l'instant de pose et la dernière ligne. Une baisse vient d'une
vente ou d'une annulation : c'est donc une borne haute de ce qui a été servi. Après la dernière ligne, le carnet est
figé ou retiré : rien n'est servi.
"""
import glob
import gzip
import json
import os
import sys
from collections import defaultdict

d = sys.argv[1]
T = (-10, -5, -1, 0, 1, 2, 5, 10, 30, 60)
by = defaultdict(list)
lines = 0
for p in sorted(glob.glob(os.path.join(d, "file-*.jsonl*"))):
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "rt") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            lines += 1
            by[r["id"]].append(r)


def q99(r):
    return sum(pr * sz for pr, sz in r["b"] if pr >= 0.99 - 1e-9)


def quant(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else float("nan")


M = []
skipped = defaultdict(int)
for mid, rs in by.items():
    rs.sort(key=lambda r: r["t"])
    post = [r for r in rs if r["dt"] >= 0]
    if not post:
        skipped["aucune ligne après la fin"] += 1
        continue
    parts = rs[0]["sl"].split("-")
    coin, dur = parts[0], (parts[2] if len(parts) > 2 else "?")
    if min(r["dt"] for r in rs) > -5:
        skipped["relevé commencé moins de 5 s avant la fin"] += 1
        continue
    s = post[-1]["s"]
    w = [r for r in rs if r["s"] == s]
    dmax = w[-1]["dt"]
    st = {}
    for t in T:
        if dmax < t:
            continue                      # plus de ligne à cet instant : carnet figé ou retiré, on ne sait pas
        last = None
        for r in w:
            if r["dt"] <= t:
                last = r
            else:
                break
        st[t] = q99(last) if last else 0.0
    first = next((r["dt"] for r in w if r["dt"] >= 0 and r["b"] and r["b"][0][0] >= 0.99 - 1e-9), None)
    already = any(r["dt"] < 0 and r["dt"] >= -1.5 and r["b"] and r["b"][0][0] >= 0.99 - 1e-9 for r in w)
    # baisses cumulées du montant à 0,99 ou plus après un instant de pose
    cons = {}
    for t0 in (0, 1, 2, 5):
        if t0 not in st:
            continue
        prev, tot = None, 0.0
        for r in w:
            if r["dt"] < t0:
                prev = q99(r)
                continue
            cur = q99(r)
            if prev is not None and cur < prev:
                tot += prev - cur
            prev = cur
        cons[t0] = tot
    flips = len({r["s"] for r in rs if r["dt"] >= -15}) > 1
    M.append({"id": mid, "coin": coin, "dur": dur, "st": st, "first": first, "already": already, "cons": cons, "flip": flips, "t": rs[0]["t"], "dmax": dmax})

print(f"{lines} lignes ; {len(by)} marchés relevés ; {len(M)} retenus ; écartés : {dict(skipped)}")
print("par durée :", {k: sum(1 for m in M if m["dur"] == k) for k in sorted({m["dur"] for m in M})})
ALL = M
M = [m for m in ALL if m["dur"] == "5m"]
print(f"marchés de 5 minutes : {len(M)}")
coins = sorted({m["coin"] for m in M}, key=lambda c: -sum(1 for m in M if m["coin"] == c))
print("par devise :", {c: sum(1 for m in M if m["coin"] == c) for c in coins})
print(f"marchés où l'issue en tête a changé dans les 15 dernières secondes : {sum(m['flip'] for m in M)} ({100 * sum(m['flip'] for m in M) / len(M):.2f} %)")
fs = [m["first"] for m in M if m["first"] is not None]
print(f"acheteur à 0,99 ou plus sur l'issue gagnante : déjà là une seconde avant la fin dans {100 * sum(m['already'] for m in M) / len(M):.1f} % des marchés ; "
      f"jamais vu après la fin dans {100 * (len(M) - len(fs)) / len(M):.1f} % ; sinon délai après la fin : médiane {quant(fs, .5):.1f} s, 90e centile {quant(fs, .9):.1f} s")


def table(ms, name):
    print(f"\n--- {name} : {len(ms)} marchés. Montant en attente à 0,99 ou plus ($) : marchés comptés ; 1er décile / médiane / 9e décile ; part sous 100 $, 1 000 $, 2 000 $, 10 000 $")
    for t in T:
        xs = [m["st"][t] for m in ms if t in m["st"]]
        if len(xs) < 20:
            continue
        print(f"   {t:+4d} s : {len(xs):6d} | {quant(xs, .1):10.0f} / {quant(xs, .5):10.0f} / {quant(xs, .9):10.0f}   | "
              + "  ".join(f"<= {lim:>6} $ : {100 * sum(1 for x in xs if x <= lim) / len(xs):5.1f} %" for lim in (100, 1000, 2000, 10000)))


table(M, "5 minutes, toutes devises")
for c in coins:
    table([m for m in M if m["coin"] == c], "5 minutes, " + c)
table([m for m in ALL if m["dur"] == "15m"], "15 minutes, toutes devises")
print("\n--- Consommation après la pose (borne haute : ventes et annulations confondues), marchés de 5 minutes")
for t0 in (0, 1, 2, 5):
    ms = [m for m in M if t0 in m["cons"]]
    q = [m["st"][t0] for m in ms]
    c = [m["cons"][t0] for m in ms]
    full = sum(1 for m in ms if m["cons"][t0] >= m["st"][t0] + 100)
    part = sum(1 for m in ms if m["cons"][t0] > m["st"][t0])
    print(f"   pose à {t0:+d} s ({len(ms)} marchés) : file médiane {quant(q, .5):.0f} $ ; baisses cumulées ensuite : médiane {quant(c, .5):.0f} $, 9e décile {quant(c, .9):.0f} $ ; "
          f"marchés où les baisses dépassent la file (un ordre de 100 $ a pu être touché) : {100 * part / len(ms):.1f} % ; servi en entier au mieux : {100 * full / len(ms):.1f} %")
    for lim in (100, 1000, 2000):
        g = [m for m in ms if m["st"][t0] <= lim]
        print(f"      dont file <= {lim} $ : {len(g)} marchés ({100 * len(g) / len(ms):.2f} %), ordre de 100 $ servi en entier au mieux dans {sum(1 for m in g if m['cons'][t0] >= m['st'][t0] + 100)}")
dm = sorted(m["dmax"] for m in M)
print(f"\ndernière ligne relevée après la fin (5 minutes) : médiane {quant(dm, .5):.1f} s ; part des marchés encore relevés à +5 s : {100 * sum(1 for x in dm if x >= 5) / len(dm):.1f} %, à +60 s : {100 * sum(1 for x in dm if x >= 60) / len(dm):.1f} %")
# stabilité dans le temps : médiane à +2 s par jour
days = defaultdict(list)
import datetime
d60 = defaultdict(lambda: [0, 0])
for m in M:
    k = datetime.datetime.fromtimestamp(m["t"] / 1000, datetime.timezone.utc).strftime("%d/%m")
    if 2 in m["st"]:
        days[k].append(m["st"][2])
    d60[k][0] += 1
    d60[k][1] += m["dmax"] >= 60
print("médiane à +2 s par jour UTC (marchés comptés ; part encore relevée à +60 s) :")
for k, v in sorted(days.items(), key=lambda x: (x[0][3:], x[0][:2])):
    print(f"   {k} : {quant(v, .5):8.0f} $ ({len(v)} ; {100 * d60[k][1] / d60[k][0]:.0f} %)")
