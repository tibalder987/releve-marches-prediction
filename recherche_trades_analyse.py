#!/usr/bin/env python3
"""Recherche élargie : hypothèses H1, H2, H2b et H10 sur les transactions réelles à 0,98 et plus.

  python3 -I recherche_trades_analyse.py <dossier file/recherche> <dossier data> <reglements.jsonl.gz> [decouverte|validation|tout] [agregats.json]

Une transaction à un prix p >= 0,95 porte sur le favori ; à p <= 0,05, sur l'issue opposée (favori à 1 - p).
H1  : le preneur achète le favori ; le poseur gagne p - paiement par part, capital risqué 1 - p.
H2  : le preneur vend le favori ; le poseur gagne paiement - p, capital p.
H2b : ordre de 100 parts en fin de file au meilleur acheteur ; servi seulement si une vente dépasse la taille du
      meilleur acheteur relevée dans les 3 minutes précédentes (relevés obs-*), à 0,98 ou plus.
H10 : le preneur achète le favori à 0,996-0,999 ; rendement du preneur, frais du type de marché déduits ; délai
      jusqu'au règlement.
Pondérations : toutes les parts, et une version plafonnée (PLAF parts au plus par marché et par cellule pour le
poseur ; PLAF parts au plus par transaction pour le preneur). Intervalles : rééchantillonnage des événements.
"""
import sys, json, gzip, glob, os, random, bisect
from collections import defaultdict
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from polymarket_live import category

rd, dd, regp = sys.argv[1], sys.argv[2], sys.argv[3]
phase = sys.argv[4] if len(sys.argv) > 4 else "tout"
dump = sys.argv[5] if len(sys.argv) > 5 else None          # fichier JSON : agrégats par événement, pour d'autres intervalles
SPLIT = 1796083200
keep = (lambda t: t < SPLIT) if phase == "decouverte" else (lambda t: t >= SPLIT) if phase == "validation" else (lambda t: True)
PLAF = 1000
random.seed(20261208)
meta = {}
for line in open(os.path.join(dd, "meta.jsonl")):
    m = json.loads(line)
    meta[m["id"]] = m
reg, close = {}, {}
with gzip.open(regp, "rt") as f:
    for line in f:
        r = json.loads(line)
        if r.get("pay"):
            reg[str(r["id"])] = r["pay"]
            try:
                s = str(r.get("ct") or "").replace(" ", "T")
                if s.endswith("+00"):
                    s += ":00"
                close[str(r["id"])] = datetime.fromisoformat(s).timestamp()
            except Exception:
                pass
# meilleur acheteur relevé (prix, taille) par issue, pour H2b
book = defaultdict(lambda: ([], []))
for p in sorted(glob.glob(os.path.join(dd, "obs-*.jsonl*"))):
    f = gzip.open(p, "rt") if p.endswith(".gz") else open(p)
    with f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("gone") or (r.get("b") or 0) < 0.98:
                continue
            ts, vs = book[(r["id"], r["s"])]
            ts.append(r["t"] / 1000)
            vs.append((r["b"], r.get("bs") or 0))
CELLS = (("0,980-0,989", 0.98, 0.9895), ("0,990-0,995", 0.9895, 0.9955), ("0,996-0,998", 0.9955, 0.9985), ("0,999", 0.9985, 1.0))
CATS = {"sport": "sport", "crypto": "crypto", "meteo": "météo"}


def cell(pf):
    for lab, lo, hi in CELLS:
        if lo <= pf < hi:
            return lab
    return None


new = lambda: defaultdict(lambda: [0.0, 0.0, 0.0, 0, 0.0])     # événement -> [gain, capital, parts, n, pertes ou capital x délai]
agg, cap = defaultdict(new), defaultdict(new)
tk, tkc = defaultdict(new), defaultdict(new)                    # H10 preneur : toutes parts, plafonné par transaction
swp = defaultdict(new)                                          # H2b
waits = defaultdict(list)
nm = nr = ntr = tronq = 0
for p in sorted(glob.glob(os.path.join(rd, "trades-*.jsonl.gz"))):
    with gzip.open(p, "rt") as f:
        for line in f:
            try:
                x = json.loads(line)
            except Exception:
                continue
            nm += 1
            tronq += 1 if x.get("tronque") else 0
            i = x["id"]
            if i not in meta or str(i) not in reg:
                nr += 1
                continue
            pay = reg[str(i)]
            m = meta[i]
            cat, _, fee, _ = category(m)
            c2 = CATS.get(cat, "autres")
            ev = m.get("ev") or i
            ct = close.get(str(i))
            used = defaultdict(float)
            seen_obs = set()
            for t, idx, buy, pr, z in sorted(x["tr"]):
                if not keep(t):
                    continue
                if pr >= 0.95:
                    fav, pf, d = idx, pr, (1 if buy else -1)
                elif pr <= 0.05:
                    fav, pf, d = 1 - idx, 1 - pr, (-1 if buy else 1)
                else:
                    continue
                c = cell(pf)
                if c is None:
                    continue
                ntr += 1
                pv = pay[fav]
                if d == 1:
                    h, gain, k = "H1", pf - pv, 1 - pf
                else:
                    h, gain, k = "H2", pv - pf, pf
                for key in ((h, c, "tous"), (h, "tous prix", "tous"), (h, c, c2), (h, "tous prix", c2)):
                    a = agg[key][ev]
                    a[0] += z * gain; a[1] += z * k; a[2] += z; a[3] += 1
                    u = min(z, max(0.0, PLAF - used[key]))
                    if u > 0:
                        used[key] += u
                        b = cap[key][ev]
                        b[0] += u * gain; b[1] += u * k; b[2] += u; b[3] += 1
                if d == 1 and pf >= 0.9955:
                    f1 = fee * pf * (1 - pf)
                    w = max(0.0, (ct - t)) / 86400 if ct else None
                    for key in ((c, "tous"), ("0,996-0,999", "tous"), (c, c2), ("0,996-0,999", c2)):
                        for dst, q in ((tk, z), (tkc, min(z, PLAF))):
                            a = dst[key][ev]
                            a[0] += q * (pv - pf - f1); a[1] += q * (pf + f1); a[2] += q; a[3] += 1
                            if w is not None:
                                a[4] += q * (pf + f1) * w
                        if w is not None and key[1] == "tous":
                            waits[key[0]].append(w)
                if d == -1:
                    ts, vs = book.get((i, fav), ((), ()))
                    j = bisect.bisect_right(ts, t) - 1
                    if j >= 0 and t - ts[j] <= 180 and (i, fav, j) not in seen_obs:
                        b0, s0 = vs[j]
                        if pf <= b0 + 1e-9 and z > s0:
                            seen_obs.add((i, fav, j))
                            q = min(100.0, z - s0)
                            for key in (("tous prix", "tous"), ("tous prix", c2), (cell(b0) or "?", "tous")):
                                a = swp[key][ev]
                                a[0] += q * (pv - b0); a[1] += q * b0; a[2] += q; a[3] += 1; a[4] += 1 if pv < 1 else 0


if dump:
    json.dump({name: {"|".join(k): list(v.values()) for k, v in d.items()} for name, d in (("agg", agg), ("cap", cap), ("tk", tk), ("tkc", tkc), ("swp", swp))}, open(dump, "w"))


def boot(by, B=2000, num=0, den=1):
    ev = list(by.values())
    tot = sum(e[den] for e in ev)
    if not ev or tot == 0:
        return None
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


def s3(bt, d=2):
    return f"{100*bt[0]:+.{d}f} % [{100*bt[1]:+.{d}f} / {100*bt[2]:+.{d}f}]"


print(f"=== phase : {phase} ; marchés lus {nm} (dont non réglés ou inconnus {nr}, tronqués {tronq}) ; transactions retenues {ntr}")
for h, titre in (("H1", "H1, le preneur achète le favori : gain du poseur par dollar risqué (capital 1 - p)"), ("H2", "H2, le preneur vend le favori : gain du poseur par dollar engagé (capital p)")):
    print("\n--- " + titre)
    for c2 in ("tous", "sport", "crypto", "météo", "autres"):
        for c in ("tous prix",) + tuple(x[0] for x in CELLS):
            by = agg.get((h, c, c2))
            if not by:
                continue
            n = sum(e[3] for e in by.values())
            if c2 != "tous" and c != "tous prix" and n < 500:
                continue
            bc = cap[(h, c, c2)]
            print(f"  {c2:7s} {c:12s} {n:8d} transactions, {len(by):5d} évén. | toutes parts : capital {sum(e[1] for e in by.values()):12.0f} $, gain {sum(e[0] for e in by.values()):+10.0f} $, {s3(boot(by))}"
                  f" | {PLAF} premières parts par marché : capital {sum(e[1] for e in bc.values()):10.0f} $, {s3(boot(bc))}")
print("\n--- H2b, ordre de 100 parts en fin de file au meilleur acheteur (servi seulement quand une vente dépasse la taille affichée)")
for key in (("tous prix", "tous"), ("tous prix", "sport"), ("tous prix", "crypto"), ("tous prix", "météo"), ("tous prix", "autres")) + tuple((x[0], "tous") for x in CELLS):
    by = swp.get(key)
    if not by:
        continue
    n = sum(e[3] for e in by.values()); L = sum(e[4] for e in by.values())
    print(f"  {key[1]:7s} {key[0]:12s} {n:6d} exécutions, {len(by):5d} évén., favori perdant {int(L)} fois ({100*L/n:.2f} %) | capital {sum(e[1] for e in by.values()):10.0f} $, gain {sum(e[0] for e in by.values()):+8.0f} $, {s3(boot(by))}")
print("\n--- H10, le preneur achète le favori à 0,996-0,999 : rendement du preneur par dollar engagé, frais déduits")
for c2 in ("tous", "sport", "crypto", "météo", "autres"):
    for c in ("0,996-0,999", "0,996-0,998", "0,999"):
        by = tk.get((c, c2))
        if not by:
            continue
        n = sum(e[3] for e in by.values()); capi = sum(e[1] for e in by.values())
        bc = tkc[(c, c2)]
        dj = sum(e[4] for e in by.values()) / capi if capi else float("nan")
        an = boot(by, num=0, den=4)
        print(f"  {c2:7s} {c:12s} {n:8d} transactions, {len(by):5d} évén. | toutes parts : engagé {capi:13.0f} $, gain {sum(e[0] for e in by.values()):+9.0f} $, {s3(boot(by), 3)}"
              f" | {PLAF} parts au plus par transaction : engagé {sum(e[1] for e in bc.values()):12.0f} $, {s3(boot(bc), 3)} | délai moyen pondéré {dj:.2f} j"
              + (f" | par jour de capital immobilisé {100*an[0]:+.3f} % [{100*an[1]:+.3f} / {100*an[2]:+.3f}]" if an else ""))
for c in ("0,996-0,998", "0,999"):
    w = sorted(waits.get(c, []))
    if w:
        print(f"  délai transaction -> règlement, {c} : médiane {24*w[len(w)//2]:.1f} h ; 9e décile {24*w[9*len(w)//10]:.1f} h ; plus de 2 jours : {100*sum(x > 2 for x in w)/len(w):.1f} % des transactions")
