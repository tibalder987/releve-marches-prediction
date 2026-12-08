#!/usr/bin/env python3
"""Test de la règle figée dans tendance/REGLE_TENDANCE.md (commit 0f99161, 08/12/2026 18:55 UTC).

  python3 -I tendance_test.py <dossier data/futures de pysystemtrade> [--sortie fichier.txt]

Version A : fractions de contrats. Version B : contrats entiers. Capital 10 000 €, cible 20 % par an,
sans capitalisation. Jugement sur U1 ; U2 donné pour référence.
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

U1 = ["SP500_micro", "NASDAQ_micro", "DOW", "GOLD_micro", "SILVER", "COPPER-micro", "CRUDE_W_micro",
      "GASOILINE_micro", "EUR_micro", "GBP_micro", "AUD_micro", "CAD_micro", "CHF_micro", "CORN_mini",
      "SOYBEAN_mini", "WHEAT_mini"]
U2 = U1 + ["US2", "US5", "US10", "JPY"]
CAPITAL = 10_000.0
CIBLE = 0.20
IDM = 2.0
FDM = 1.1
REGLES = ((16, 64, 3.75), (32, 128, 2.65), (64, 256, 1.87))
DEBUT, FIN, PUBLI = "2004-01-01", "2024-03-28", "2016-01-01"
Q_BAS, Q_HAUT = 0.0125, 0.9875
GRAINE = 20261208


def quotidien(chemin, col):
    d = pd.read_csv(chemin)
    d["DATETIME"] = pd.to_datetime(d["DATETIME"])
    d["date"] = d["DATETIME"].dt.normalize()
    return d.sort_values("DATETIME").groupby("date")[col].last()


def charger(base, noms):
    conf = pd.read_csv(os.path.join(base, "csvconfig", "instrumentconfig.csv")).set_index("Instrument")
    spread = pd.read_csv(os.path.join(base, "csvconfig", "spreadcosts.csv")).set_index("Instrument")["SpreadCost"]
    prix = {n: quotidien(os.path.join(base, "adjusted_prices_csv", n + ".csv"), "price") for n in noms}
    fx = quotidien(os.path.join(base, "fx_prices_csv", "EURUSD.csv"), "PRICE")
    jours = sorted(set().union(*[set(p.index) for p in prix.values()]))
    jours = pd.DatetimeIndex([j for j in jours if j.weekday() < 5 and j >= pd.Timestamp("2001-01-01")])
    prix = pd.DataFrame({n: p.reindex(jours, method="ffill", limit=5) for n, p in prix.items()})
    fx = fx.reindex(jours, method="ffill")
    info = {}
    for n in noms:
        c = conf.loc[n]
        if c["Currency"] != "USD":
            sys.exit(f"{n} : devise {c['Currency']} non prévue")
        info[n] = {"taille": float(c["Pointsize"]), "commission": float(c["PerBlock"]), "ecart": float(spread.get(n, np.nan))}
        if np.isnan(info[n]["ecart"]):
            sys.exit(f"{n} : coût d'écart absent")
    return prix, fx, info


def simuler(prix, fx, info, noms, entiers):
    n_m = len(noms)
    jours = prix.index
    pnl = pd.DataFrame(0.0, index=jours, columns=noms)
    couts = pd.DataFrame(0.0, index=jours, columns=noms)
    tenu = pd.DataFrame(0.0, index=jours, columns=noms)
    prevs = pd.DataFrame(index=jours, columns=noms, dtype=float)
    for n in noms:
        p = prix[n]
        dp = p.diff()
        sig = dp.ewm(span=35, min_periods=30).std()
        fc = sum(e * ((p.ewm(span=f, min_periods=s).mean() - p.ewm(span=s, min_periods=s).mean()) / sig) for f, s, e in REGLES) / 3
        fc = (fc * FDM).clip(-20, 20)
        prevs[n] = fc
        t = info[n]["taille"]
        risque = sig * t / fx                       # risque quotidien d'un contrat, en euros
        moyenne = (CAPITAL * CIBLE / 16) / risque / n_m * IDM
        cible = moyenne * fc / 10
        cout_u = info[n]["ecart"] * t + info[n]["commission"]   # dollars par contrat traité
        h = 0.0
        hv = np.zeros(len(jours))
        cv = np.zeros(len(jours))
        cb, mb = cible.values, moyenne.values
        for i in range(len(jours)):
            if np.isnan(cb[i]) or np.isnan(mb[i]):
                hv[i] = h
                continue
            b = 0.1 * abs(mb[i])
            lo, hi = cb[i] - b, cb[i] + b
            if entiers:
                lo, hi = round(lo), round(hi)
            nh = lo if h < lo else hi if h > hi else h
            cv[i] = abs(nh - h) * cout_u / fx.values[i]
            h = nh
            hv[i] = h
        tenu[n] = hv
        couts[n] = cv
        pnl[n] = tenu[n].shift(1) * dp * t / fx
    pnl = pnl.fillna(0.0)
    return pnl, couts, tenu, prevs


def stats(net, debut, fin):
    s = net.loc[debut:fin]
    annees = (s.index[-1] - s.index[0]).days / 365.25
    an = s.sum() / annees
    vol = s.std() * np.sqrt(len(s) / annees)
    cum = s.cumsum()
    baisse = (cum - cum.cummax()).min()
    m = s.resample("ME").sum()
    return {"annees": annees, "an": an, "vol": vol, "sharpe": an / vol if vol else np.nan, "baisse": baisse,
            "mois": m, "part_mois": (m > 0).mean(), "moy_g": m[m > 0].mean(), "moy_p": m[m < 0].mean()}


def boot(mois, B=2000):
    rnd = np.random.default_rng(GRAINE)
    v = mois.values
    xs = np.sort([rnd.choice(v, len(v)).mean() * 12 for _ in range(B)])
    return xs[int(Q_BAS * B)], xs[int(Q_HAUT * B) - 1]


def positions(pnl_net, tenu, noms, debut, fin):
    """Une « position » = période où le signe de la position détenue ne change pas (hors zéro)."""
    res = []
    for n in noms:
        sg = np.sign(tenu[n].shift(1).loc[debut:fin])
        x = pnl_net[n].loc[debut:fin]
        cle = (sg != sg.shift()).cumsum()
        for _, g in x.groupby(cle):
            if sg.loc[g.index[0]] != 0:
                res.append(g.sum())
    r = np.array(res)
    g, p = r[r > 0], r[r < 0]
    return len(r), len(g) / len(r) if len(r) else np.nan, g.mean() if len(g) else np.nan, p.mean() if len(p) else np.nan


def mil(x):
    return f"{x:,.0f}".replace(",", " ")


def pc(x):
    return f"{100 * x / CAPITAL:+.1f} %"


def rapport(nom, noms, prix, fx, info, entiers, juge, out):
    pnl, couts, tenu, prevs = simuler(prix, fx, info, noms, entiers)
    net = pnl.sum(axis=1) - couts.sum(axis=1)
    brut = pnl.sum(axis=1)
    pnl_net = pnl - couts
    S = stats(net, DEBUT, FIN)
    P = stats(net, PUBLI, FIN)
    lo, hi = boot(S["mois"])
    sb = stats(brut, DEBUT, FIN)
    w = out.write
    w(f"\n=== {nom} : {len(noms)} marchés, {'contrats entiers' if entiers else 'fractions de contrats'}\n")
    w(f"  2004-01-01 → 2024-03-28 ({S['annees']:.1f} ans) : {pc(S['an'])} par an après coûts "
      f"[{pc(lo)} / {pc(hi)}] | avant coûts {pc(sb['an'])} | volatilité {pc(S['vol'])} | Sharpe {S['sharpe']:.2f} "
      f"| pire baisse {pc(S['baisse'])} ({mil(S['baisse'])} €)\n")
    w(f"  après publication 2016-01-01 → 2024-03-28 : {pc(P['an'])} par an | Sharpe {P['sharpe']:.2f} | pire baisse {pc(P['baisse'])}\n")
    w(f"  mois gagnants : {100 * S['part_mois']:.0f} % ; mois gagnant moyen {pc(S['moy_g'])}, mois perdant moyen {pc(S['moy_p'])}\n")
    n, taux, mg, mp = positions(pnl_net, tenu, noms, DEBUT, FIN)
    w(f"  positions (périodes sans changement de sens) : {n}, gagnantes {100 * taux:.0f} %, gain moyen {mil(mg)} €, "
      f"perte moyenne {mil(mp)} €, rapport {abs(mg / mp):.2f}\n")
    w(f"  coûts totaux : {mil(couts.loc[DEBUT:FIN].sum().sum())} € sur la période\n")
    if juge:
        a, b = lo > 0, P["an"] > 0
        verdict = "RETENUE" if a and b else ("NON CONCLUANT" if S["an"] > 0 else "NON RETENUE")
        w(f"  critère : (a) borne basse > 0 : {'oui' if a else 'non'} ; (b) positif après publication : {'oui' if b else 'non'} => {verdict}\n")
    par_an = net.loc[DEBUT:FIN].groupby(net.loc[DEBUT:FIN].index.year).sum()
    w("  par année : " + " ; ".join(f"{a} {100 * v / CAPITAL:+.1f} %" for a, v in par_an.items()) + "\n")
    w(f"  années négatives : {(par_an < 0).sum()} sur {len(par_an)}\n")
    if entiers:
        t = tenu.loc[DEBUT:FIN]
        w("  part des jours avec une position, par marché : " + ", ".join(f"{n} {100 * (t[n] != 0).mean():.0f} %" for n in noms) + "\n")
        w("  plus grosse position détenue (contrats) : " + ", ".join(f"{n} {int(abs(t[n]).max())}" for n in noms) + "\n")
    return net, tenu


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--sortie")
    a = ap.parse_args()
    out = open(a.sortie, "w") if a.sortie else sys.stdout
    prix, fx, info = charger(a.base, U2)
    out.write(f"Données : pysystemtrade commit bbf5cf8, séries du {prix.index[0].date()} au {prix.index[-1].date()} ; "
              f"règle tendance/REGLE_TENDANCE.md (commit 0f99161).\n")
    out.write("Débuts des séries : " + ", ".join(f"{n} {prix[n].first_valid_index().date()}" for n in U2) + "\n")
    rapport("Version A (idéale), U1", U1, prix, fx, info, False, True, out)
    rapport("Version B (10 000 € réels), U1", U1, prix, fx, info, True, True, out)
    rapport("Référence : version A, U2 (avec taux et yen)", U2, prix, fx, info, False, False, out)
    rapport("Référence : version B, U2", U2, prix, fx, info, True, False, out)
    # capital minimum : 4 contrats à prévision 10, risque et prix du dernier jour
    out.write("\n=== Capital minimum pour tenir 4 contrats à prévision 10 (U1, 16 marchés, au dernier jour des données)\n")
    j = prix.index[-1]
    lignes = []
    for n in U1:
        sig = prix[n].diff().ewm(span=35, min_periods=30).std().loc[j]
        risque_eur = sig * info[n]["taille"] / fx.loc[j]
        cap = 4 * risque_eur * 16 / (CIBLE * (1 / len(U1)) * IDM)
        lignes.append((cap, n, prix[n].loc[j] * info[n]["taille"]))
    for cap, n, notion in sorted(lignes):
        out.write(f"  {n:16s} {mil(cap):>12s} €   (valeur d'un contrat {mil(notion)} $)\n")
    tot = sum(c for c, _, _ in lignes) / len(lignes)
    out.write(f"  moyenne : {mil(tot)} €\n")


if __name__ == "__main__":
    main()
