#!/usr/bin/env python3
"""Découpe par sous-groupe des achats théoriques du relevé en direct (règle T0, mise de 1 000 $).

  python3 -I sousgroupes_analyse.py <table de sousgroupes_table.py> <reglements.jsonl.gz | approx> [n minimal, 150 par défaut]

Les règlements viennent de reglements_export.py ; « approx » les remplace par une issue déduite des observations
(biaisée : elle manque les marchés qui se règlent vite), à ne pas utiliser pour conclure.
Plan fixé le 03/12/2026 à 12:30 UTC, avant de voir un règlement exact :
  - un achat par (marché, issue) : première observation avec milieu 0,990-0,995, acheteur >= 0,95, vendeur <= 0,999 ;
  - marchés réglés seulement ; mise 1 000 $ plafonnée à la taille affichée (jusqu'à 0,995 ou 0,999) ; moins de 5 parts écarté ;
  - perte : paiement < 1 ; rendement net = somme des résultats / somme des coûts, frais de preneur compris ;
  - dimensions : catégorie, type de marché sportif, discipline, fenêtre, prix vendeur, écart acheteur-vendeur,
    taille affichée, volume du marché, côté ; puis catégorie x fenêtre ;
  - un sous-groupe « candidat » : au moins N achats et borne haute à 95 % du taux de perte (Wilson) sous le taux d'équilibre ;
    avec correction de Bonferroni pour le nombre de sous-groupes regardés ;
  - intervalle du rendement : rééchantillonnage par événement (les marchés d'un même match gagnent ou perdent ensemble).
"""
import sys, json, gzip, math, os, random, collections, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from polymarket_live import wilson

D = json.load(open(sys.argv[1]))
R = D["rows"]
NMIN = int(sys.argv[3]) if len(sys.argv) > 3 else 150
STAKE = 1000.0
utc = datetime.timezone.utc
if sys.argv[2] == "approx":
    for r in R:
        co, cs = r["cred_opp"], r["cred_same"]
        r["pay"] = 0.0 if (co and co[0] > r["t"] and co[0] > cs[0]) else 1.0
        r["ct"] = ""
    S = R
else:
    res = {}
    for line in gzip.open(sys.argv[2], "rt"):
        x = json.loads(line)
        res[str(x["id"])] = x
    S = []
    for r in R:
        x = res.get(str(r["id"]))
        if x:
            r["pay"] = x["pay"][r["s"]]
            r["ct"] = x.get("ct") or ""
            S.append(r)
    print(f"achats T0 : {len(R)} ; sur marchés réglés : {len(S)} ; règlements connus : {len(res)}")


def tms(s):
    s = str(s).replace(" ", "T")
    if s.endswith("+00"):
        s += ":00"
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() * 1000
    except Exception:
        return None


rows = []
for r in S:
    p = r["a"]
    cap = r["s995"] if p <= 0.995 else r["s999"]
    sh = min(STAKE / p, cap or 0)
    if sh < 5:
        continue
    fee = r["fee"] * p * (1 - p) * sh
    r["cost"] = sh * p + fee
    r["pnl"] = sh * (r["pay"] - p) - fee
    r["loss"] = r["pay"] < 1
    r["gwin"] = (sh * (1 - p) - fee) / r["cost"]            # gain si gagné, en part du coût
    ct = tms(r["ct"]) if r["ct"] else None
    r["jours"] = max(0.0, (ct - r["t"]) / 86400000) if ct else None
    rows.append(r)
print(f"achats retenus (au moins 5 parts) : {len(rows)} ; pertes : {sum(r['loss'] for r in rows)} ; événements distincts : {len({r['ev'] for r in rows})}")


def band(x, cuts, labels):
    for c, l in zip(cuts, labels):
        if x <= c:
            return l
    return labels[-1]


for r in rows:
    r["d_cat"] = r["cat"]
    r["d_type"] = (r["sub"] if r["cat"] == "sport" else r["cat"] + ":" + r["sub"]) if r["cat"] in ("sport", "politique") else r["cat"]
    r["d_disc"] = r["disc"] or "hors sport"
    r["d_fen"] = r["w"]
    r["d_prix"] = band(r["a"], (0.992, 0.995, 0.997), ("<=0,992", "0,993-0,995", "0,996-0,997", "0,998-0,999"))
    r["d_ecart"] = band(round(r["a"] - r["b"], 4), (0.002, 0.005), ("<=0,002", "0,003-0,005", ">0,005"))
    r["d_taille"] = band((r["s995"] if r["a"] <= 0.995 else r["s999"]) or 0, (100, 1000, 10000), ("<=100", "100-1 000", "1 000-10 000", ">10 000"))
    r["d_volume"] = band(r["v"] or 0, (10000, 100000, 1000000), ("<=10 k$", "10-100 k$", "100 k$-1 M$", ">1 M$"))
    r["d_cote"] = "issue 0 (Oui)" if r["s"] == 0 else "issue 1 (Non)"
    r["d_catfen"] = r["cat"] + " | " + r["w"]
    r["d_discfen"] = (r["disc"] or "hors sport") + " | " + r["w"]
    r["d_typefen"] = r["d_type"] + " | " + r["w"]
    r["d_ft"] = r["ft"] or "(vide)"
DIMS = ["d_cat", "d_type", "d_disc", "d_fen", "d_prix", "d_ecart", "d_taille", "d_volume", "d_cote", "d_ft", "d_catfen", "d_discfen", "d_typefen"]
rnd = random.Random(7)


def stat(g, B=400):
    n = len(g)
    L = sum(r["loss"] for r in g)
    cost = sum(r["cost"] for r in g)
    ret = sum(r["pnl"] for r in g) / cost
    lo, hi = wilson(n, L)
    lo = max(0.0, lo)
    gw = sum(r["gwin"] * r["cost"] for r in g) / cost
    be = gw / (1 + gw)                                      # taux de perte d'équilibre (en coût)
    by = collections.defaultdict(lambda: [0.0, 0.0])
    for r in g:
        by[r["ev"] or r["id"]][0] += r["pnl"]
        by[r["ev"] or r["id"]][1] += r["cost"]
    ev = list(by.values())
    bs = []
    for _ in range(B):
        a = b = 0.0
        for _ in ev:
            x = ev[rnd.randrange(len(ev))]
            a += x[0]
            b += x[1]
        bs.append(a / b)
    bs.sort()
    evL = len({r["ev"] or r["id"] for r in g if r["loss"]})
    j = sorted(r["jours"] for r in g if r["jours"] is not None)
    return {"n": n, "ev": len(ev), "L": L, "evL": evL, "p": L / n, "lo": lo, "hi": hi, "ret": ret, "rlo": bs[int(B * .025)], "rhi": bs[int(B * .975) - 1],
            "gw": gw, "be": be, "cost": cost, "jmed": j[len(j) // 2] if j else None, "jp90": j[int(.9 * len(j))] if j else None}


def line(name, s):
    j = f"{24 * s['jmed']:.1f} h / {24 * s['jp90']:.1f} h" if s["jmed"] is not None else "n.d."
    return (f"  {name[:34]:34s} {s['n']:6d} achats ({s['ev']:5d} évén.) {s['L']:4d} pertes ({s['evL']:3d} évén.) {100 * s['p']:5.2f} % [{100 * s['lo']:.2f}-{100 * s['hi']:.2f}]"
            f" | équilibre {100 * s['be']:.2f} % | rendement {100 * s['ret']:+.2f} % [{100 * s['rlo']:+.2f} / {100 * s['rhi']:+.2f}] | gain si gagné {100 * s['gw']:.2f} % | attente médiane / p90 {j}")


tot = stat(rows, 1000)
print(line("TOUS", tot))
tests = []
for d in DIMS:
    print(f"\n--- {d[2:]}")
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r[d]].append(r)
    for k, g in sorted(groups.items(), key=lambda x: -len(x[1])):
        if len(g) < NMIN:
            continue
        s = stat(g)
        tests.append((d[2:], k, s))
        print(line(str(k), s))
    small = [k for k, g in groups.items() if len(g) < NMIN]
    if small:
        print(f"  (moins de {NMIN} achats, non affichés : {len(small)} sous-groupes, {sum(len(groups[k]) for k in small)} achats, {sum(r['loss'] for k in small for r in groups[k])} pertes)")
m = len(tests)
z = 1.959964
# quantile normal pour Bonferroni unilatéral : alpha = 0,05 / m
def zq(alpha):
    lo, hi = 0.0, 10.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if 0.5 * math.erfc(mid / math.sqrt(2)) > alpha:
            lo = mid
        else:
            hi = mid
    return hi
zb = zq(0.05 / max(1, m))
def upper(n, L, zz):
    p = L / n
    den = 1 + zz * zz / n
    return (p + zz * zz / (2 * n) + zz * math.sqrt(p * (1 - p) / n + zz * zz / (4 * n * n))) / den
print(f"\n=== {m} sous-groupes d'au moins {NMIN} achats regardés. Candidat : borne haute du taux de perte sous le taux d'équilibre.")
c1 = [(d, k, s) for d, k, s in tests if s["hi"] < s["be"]]
c2 = [(d, k, s) for d, k, s in tests if upper(s["n"], s["L"], zb) < s["be"]]
c3 = [(d, k, s) for d, k, s in tests if s["rlo"] > 0]
print(f"sans correction (95 %) : {len(c1)} ; avec Bonferroni (z = {zb:.2f}) : {len(c2)} ; rendement dont l'intervalle par événement est au-dessus de zéro : {len(c3)} "
      f"(critère sans valeur pour un sous-groupe sans perte : son intervalle est positif par construction)")
for lab, c in (("sans correction", c1), ("Bonferroni", c2), ("rendement > 0", c3)):
    for d, k, s in c:
        print(f"  [{lab}] {d} = {k}")
        print(line("", s))
print("\nmeilleurs rendements (au moins", NMIN, "achats) :")
for d, k, s in sorted(tests, key=lambda x: -x[2]["ret"])[:12]:
    print(f"  {d} = {k}"); print(line("", s))
print("\npertes, par catégorie et fenêtre :", collections.Counter((r["cat"], r["w"]) for r in rows if r["loss"]).most_common())
print("paiements des pertes :", collections.Counter(r["pay"] for r in rows if r["loss"]).most_common())
