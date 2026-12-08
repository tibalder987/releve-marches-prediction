#!/usr/bin/env python3
"""Recherche élargie : récompenses de liquidité marché par marché, choix fait d'après la veille.

  python3 -I recherche_recompenses.py <dossier file/pistes_polymarket>

Lit les fichiers mko-AAAAMMJJ.json de la piste 1 (un par jour : pour chaque marché tiré, récompenses par jour `r`,
capital posé dans l'écart `cap`, prix milieu `mid`, nombre de transactions `n`, volume `vol`, résultat des ordres
servis valorisé à 60 minutes `mk60`). Strate A seulement : marchés à 100 $ par jour de récompenses ou plus.

Solde d'un jour = (somme des récompenses + somme des résultats à 60 minutes) / somme du capital posé.
« Jour même » : tous les marchés du jour. « D'après la veille » : marchés présents deux jours de suite, choisis sur
les seules données de la veille, soldes mesurés le lendemain (aucune information du jour mesuré dans le choix).
"""
import sys, json, glob, os, math

d = sys.argv[1]
jours = []
for p in sorted(glob.glob(os.path.join(d, "mko-*.json"))):
    x = json.load(open(p))
    jours.append((os.path.basename(p)[4:12], {m["c"]: m for m in x["marches"] if m.get("strate") == "A" and (m.get("cap") or 0) > 0}))


def stat(vals):
    n = len(vals)
    if n < 2:
        return float("nan"), float("nan")
    mu = sum(vals) / n
    sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (n - 1))
    return mu, (mu / (sd / math.sqrt(n)) if sd else float("nan"))


def ligne(nom, par_jour):
    """par_jour : liste de listes de marchés (un par jour mesuré)."""
    soldes, recs, nm, cap, pire = [], [], [], [], 0.0
    for ms in par_jour:
        c = sum(m["cap"] for m in ms)
        if not ms or c <= 0:
            continue
        soldes.append((sum(m["r"] for m in ms) + sum(m.get("mk60") or 0 for m in ms)) / c)
        recs.append(sum(m["r"] for m in ms) / c)
        nm.append(len(ms)); cap.append(c)
        pire = min([pire] + [(m["r"] + (m.get("mk60") or 0)) / m["cap"] for m in ms])
    if not soldes:
        print(f"  {nom:58s} (rien)")
        return
    mu, t = stat(soldes)
    print(f"  {nom:58s} {len(soldes):2d} jours | solde {100*mu:+.3f} %/j (t {t:.1f}) | positifs {sum(s > 0 for s in soldes)}/{len(soldes)} | pire jour {100*min(soldes):+.2f} % | récompenses {100*sum(recs)/len(recs):.3f} %/j"
          f" | {sum(nm)/len(nm):.0f} marchés/j, {sum(cap)/len(cap)/1e6:.2f} M$ posés | pire marché-jour {100*pire:+.1f} %")


calme = lambda m: (m.get("n") or 0) == 0 or (m.get("vol") or 0) < 0.10 * m["cap"]
extreme = lambda m: m["mid"] is not None and (m["mid"] < 0.10 or m["mid"] > 0.90)
taux = lambda m: m["r"] / m["cap"]

print("=== Jour même (le tri par activité du jour même est fait a posteriori : biaisé)")
ligne("strate A, tous les marchés", [list(j.values()) for _, j in jours])
ligne("volume du jour sous 10 % du capital (a posteriori)", [[m for m in j.values() if (m.get("vol") or 0) < 0.10 * m["cap"]] for _, j in jours])
ligne("aucune transaction du jour (a posteriori)", [[m for m in j.values() if (m.get("n") or 0) == 0] for _, j in jours])

print("\n=== Choix fait d'après la veille, solde mesuré le lendemain")
paires = [(jours[k - 1][1], jours[k][1]) for k in range(1, len(jours))]
def sel(f):
    return [[auj[c] for c, hier in veille.items() if c in auj and f(hier)] for veille, auj in paires]
ligne("tous les marchés présents deux jours de suite", sel(lambda h: True))
ligne("veille calme", sel(calme))
ligne("veille calme et prix extrême (< 0,10 ou > 0,90)", sel(lambda h: calme(h) and extreme(h)))
ligne("veille calme et récompenses >= 0,5 % du capital par jour", sel(lambda h: calme(h) and taux(h) >= 0.005))
ligne("récompenses >= 1 % du capital par jour la veille", sel(lambda h: taux(h) >= 0.01))

print("\n=== Queue de distribution, marchés-jours « veille calme » (solde du lendemain, par marché)")
xs = sorted((m["r"] + (m.get("mk60") or 0)) / m["cap"] for ms in sel(calme) for m in ms)
if xs:
    print(f"  {len(xs)} marchés-jours ; négatifs {sum(x < 0 for x in xs)} ; sous -5 % : {sum(x < -0.05 for x in xs)} ; pire {100*xs[0]:+.0f} % ; médiane {100*xs[len(xs)//2]:+.2f} %/j")

print("\n=== Marchés calmes au moins 8 jours (aucune transaction ou volume sous 10 % du capital)")
compte = {}
for _, j in jours:
    for c, m in j.items():
        if calme(m):
            compte.setdefault(c, []).append(m)
longs = {c: ms for c, ms in compte.items() if len(ms) >= 8}
print(f"  {len(longs)} marchés")
