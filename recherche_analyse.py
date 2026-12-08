#!/usr/bin/env python3
"""Recherche élargie : lecture des extractions de recherche_carnets.py (H3 à H8).

  python3 -I recherche_analyse.py <carnets.json> decouverte|validation|tout

Coupure : découverte avant le 01/12/2026 00:00 UTC, validation ensuite. Intervalles par rééchantillonnage des
événements (2 000 tirages). Critère des achats au prix affiché : borne haute de Wilson sous le seuil d'équilibre.
"""
import sys, json, math, random, re
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

SPLIT = 1796083200000
D = json.load(open(sys.argv[1]))
phase = sys.argv[2]
keep = (lambda t: t < SPLIT) if phase == "decouverte" else (lambda t: t >= SPLIT) if phase == "validation" else (lambda t: True)
random.seed(20261208)


def wilson(n, k, z=1.959964):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def boot(rows, num, den, B=2000):
    """Rapport somme(num)/somme(den) et intervalle à 95 % par rééchantillonnage des événements."""
    by = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        by[r["ev"]][0] += num(r)
        by[r["ev"]][1] += den(r)
    ev = list(by.values())
    if not ev or sum(e[1] for e in ev) == 0:
        return None
    est = sum(e[0] for e in ev) / sum(e[1] for e in ev)
    xs = []
    n = len(ev)
    for _ in range(B):
        a = b = 0.0
        for _ in range(n):
            e = ev[random.randrange(n)]
            a += e[0]
            b += e[1]
        if b:
            xs.append(a / b)
    xs.sort()
    return est, xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1], n


def pct(x):
    return f"{100 * x:+.2f} %"


def achats(rows, stake=1000):
    """Achats au prix affiché : mise plafonnée à la taille offerte, au moins 5 parts ; ajoute cost, pnl, gw."""
    out = []
    for r in rows:
        if r["pay"] is None or not keep(r["t"]):
            continue
        p = r["a"]
        cap = r["s995"] if p <= 0.995 else r["s999"]
        sh = min(stake / p, cap or 0)
        if sh < 5:
            continue
        f = r["fee"] * p * (1 - p) * sh
        out.append(dict(r, cost=sh * p + f, pnl=sh * (r["pay"] - p) - f, gw=sh * (1 - p) - f, loss=r["pay"] < 1))
    return out


def ligne(name, rows, nmin=150):
    n = len(rows)
    if n == 0:
        return None
    L = sum(r["loss"] for r in rows)
    lo, hi = wilson(n, L)
    g = sum(r["gw"] for r in rows) / sum(r["cost"] for r in rows)
    eq = g / (1 + g)
    bt = boot(rows, lambda r: r["pnl"], lambda r: r["cost"])
    cand = n >= nmin and hi < eq
    print(f"  {name:44s} {n:6d} achats {L:4d} pertes  {100*L/n:5.2f} % [{100*lo:.2f}-{100*hi:.2f}] | équilibre {100*eq:.2f} % | rendement {pct(bt[0])} [{pct(bt[1])} / {pct(bt[2])}] | {bt[3]} évén." + ("   <== CANDIDAT" if cand else ""))
    return cand


print(f"=== phase : {phase}")
# ---------------------------------------------------------------- H3 rebond
print("\n--- H3 rebond : achat au vendeur affiché à la première photo hors zone (écart <= 0,05), rendement par dollar misé")
dips = [r for r in D["dips"] if r["pay"] is not None and keep(r["t"]) and r["a"] >= 0.5 and r["a"] - r["b"] <= 0.05 + 1e-9]
nr = sum(1 for r in D["dips"] if r["pay"] is None and keep(r["t"]))
print(f"  sorties vers le bas réglées et retenues : {len(dips)} (non réglées, toutes conditions confondues : {nr})")
for r in dips:
    r["cost"] = r["a"] + r["fee"] * r["a"] * (1 - r["a"])
    r["ret"] = r["pay"] / r["cost"] - 1
for lo, hi, lab in ((0.90, 0.98, "vendeur 0,90-0,979"), (0.80, 0.90, "vendeur 0,80-0,899"), (0.50, 0.80, "vendeur 0,50-0,799")):
    for cn, cf in (("tous", lambda c: True), ("sport", lambda c: c == "sport"), ("crypto", lambda c: c == "crypto"), ("météo", lambda c: c == "meteo"),
                   ("autres", lambda c: c not in ("sport", "crypto", "meteo"))):
        rows = [r for r in dips if lo - 1e-9 <= r["a"] < hi - 1e-9 and cf(r["cat"])]
        if not rows:
            continue
        w = sum(r["pay"] >= 1 for r in rows)
        bt = boot(rows, lambda r: r["ret"], lambda r: 1.0)
        pm = sum(r["a"] for r in rows) / len(rows)
        flag = "   <== passe" if (len(rows) >= 100 and bt[1] > 0) else ""
        print(f"  {lab:20s} {cn:7s} {len(rows):5d} achats, gagnés {100*w/len(rows):5.1f} % (prix moyen {pm:.3f}) | rendement {pct(bt[0])} [{pct(bt[1])} / {pct(bt[2])}] | {bt[3]} évén.{flag}")

# ---------------------------------------------------------------- H4 persistance
print("\n--- H4 persistance : achat du témoin après 30 min ou 2 h de présence continue (mise 1 000 $ plafonnée)")
ligne("témoin, premier achat", achats(D["t0"]))
ligne("après 30 min de présence", achats(D["p30"]))
ligne("après 2 h de présence", achats(D["p120"]))

# ---------------------------------------------------------------- H12 carnet serré
print("\n--- H12 carnet serré : achat au vendeur affiché (0,998 ou 0,999) quand le meilleur acheteur est à 0,997 ou plus (mise 1 000 $ plafonnée)")
for lab, nom in (("a", "première photo"), ("b", "tenu 30 min"), ("c", "tenu 2 h")):
    base = achats([r for r in D.get("serre", []) if r["lab"] == lab])
    for cn, cf in (("tous", lambda c: True), ("sport", lambda c: c == "sport"), ("crypto", lambda c: c == "crypto"), ("météo", lambda c: c == "meteo"),
                   ("autres", lambda c: c not in ("sport", "crypto", "meteo"))):
        ligne(f"{nom} | {cn}", [r for r in base if cf(r["cat"])])

# ---------------------------------------------------------------- H5 / H8 prix de l'acheteur
print("\n--- H5 / H8 : première photo par niveau du meilleur acheteur ; favori perdant, et achat de l'issue opposée à 1 - acheteur (frais déduits)")
for lab in ("0,95-0,979", "0,98-0,989", "0,990-0,994", "0,995-0,998"):
    rows = [r for r in D["bids"] if r["lab"] == lab and r["pay"] is not None and keep(r["t"])]
    if not rows:
        continue
    L = sum(r["pay"] < 1 for r in rows)
    lo, hi = wilson(len(rows), L)
    for r in rows:
        c = 1 - r["b"]
        r["c"] = c + r["fee"] * c * (1 - c)
        r["ro"] = (r["pay_opp"] or 0) / r["c"] - 1
    bt = boot(rows, lambda r: r["ro"], lambda r: 1.0)
    cm = sum(1 - r["b"] for r in rows) / len(rows)
    print(f"  acheteur {lab:12s} {len(rows):6d} issues, favori perdant {100*L/len(rows):5.2f} % [{100*lo:.2f}-{100*hi:.2f}] | issue opposée : coût moyen {cm:.4f}, rendement {pct(bt[0])} [{pct(bt[1])} / {pct(bt[2])}] | {bt[3]} évén.")

# ---------------------------------------------------------------- repère H1 : vendeur affiché
print("\n--- Repère pour H1 (prix affichés, pas des transactions) : première photo par niveau du vendeur, acheteur >= 0,95 ; gain de celui qui vend le favori, par dollar risqué")
for lab in ("0,980-0,989", "0,990-0,995", "0,996-0,998", "0,999", None):
    rows = [r for r in D["asks"] if (lab is None or r["lab"] == lab) and r["pay"] is not None and keep(r["t"])]
    if not rows:
        continue
    L = sum(r["pay"] < 1 for r in rows)
    lo, hi = wilson(len(rows), L)
    bt = boot(rows, lambda r: r["a"] - r["pay"], lambda r: 1 - r["a"])
    am = sum(1 - r["a"] for r in rows) / len(rows)
    print(f"  vendeur {lab or 'tous niveaux':12s} {len(rows):6d} issues, favori perdant {100*L/len(rows):5.2f} % [{100*lo:.2f}-{100*hi:.2f}] pour un prix de l'issue opposée de {100*am:.2f} % | gain du vendeur par dollar risqué {pct(bt[0])} [{pct(bt[1])} / {pct(bt[2])}] | {bt[3]} évén.")

# ---------------------------------------------------------------- H6 sport par discipline et minute
print("\n--- H6 sport : achats du témoin par discipline et minutes après le début")
BASKET = {"nba", "cbb", "cwbb", "euroleague", "wnba", "nbl", "bkcba", "bkkbl"}
FOOTUS = {"nfl", "cfb"}
HOCKEY = {"nhl", "khl", "shl", "ahl"}
ESPORT = {"cs2", "dota2", "val", "lol", "r6", "cod", "rl", "ow"}
TENNIS = {"atp", "wta"}
BASEBALL = {"mlb", "kbo", "npb"}


def discipline(r):
    lg = (r["ev"] or "").split("-")[0]
    if lg in BASKET:
        return "basket"
    if lg in FOOTUS:
        return "football américain"
    if lg in HOCKEY:
        return "hockey"
    if lg in ESPORT:
        return "e-sport"
    if lg in TENNIS:
        return "tennis"
    if lg in BASEBALL:
        return "baseball"
    return "football" if r["disc"] == "soccer" else "autres sports"


T0 = achats(D["t0"])
sp = [r for r in T0 if r["cat"] == "sport" and r["gst"]]
MIN = ((-1e9, 0, "avant le début"), (0, 60, "0-60 min"), (60, 105, "60-105"), (105, 120, "105-120"), (120, 135, "120-135"), (135, 180, "135-180"), (180, 240, "180-240"), (240, 1e9, "240 et plus"))
for r in sp:
    r["dsc"] = discipline(r)
    dt = (r["t"] - r["gst"]) / 60000
    r["mn"] = next(lab for lo, hi, lab in MIN if lo <= dt < hi)
for dsc in ("football", "basket", "football américain", "hockey", "e-sport", "tennis", "baseball", "autres sports"):
    rows = [r for r in sp if r["dsc"] == dsc]
    if not rows:
        continue
    ligne(dsc + " | toutes minutes", rows)
    for lo, hi, lab in MIN:
        sub = [r for r in rows if r["mn"] == lab]
        if len(sub) >= 30:
            ligne(dsc + " | " + lab, sub)

# ---------------------------------------------------------------- H7 météo, heure locale
print("\n--- H7 météo : achats du témoin selon l'heure locale de la ville (fin du jour local = minuit local)")
TZ = {"Tokyo": "Asia/Tokyo", "Singapore": "Asia/Singapore", "Munich": "Europe/Berlin", "Kuala Lumpur": "Asia/Kuala_Lumpur", "Lucknow": "Asia/Kolkata",
      "Madrid": "Europe/Madrid", "Wellington": "Pacific/Auckland", "Chengdu": "Asia/Shanghai", "Busan": "Asia/Seoul", "Karachi": "Asia/Karachi",
      "Seoul (Incheon)": "Asia/Seoul", "Seoul": "Asia/Seoul", "Chongqing": "Asia/Shanghai", "Beijing": "Asia/Shanghai", "Hong Kong": "Asia/Hong_Kong",
      "San Francisco": "America/Los_Angeles", "Paris": "Europe/Paris", "Shenzhen": "Asia/Shanghai", "Jeddah": "Asia/Riyadh", "Atlanta": "America/New_York",
      "Buenos Aires": "America/Argentina/Buenos_Aires", "Milan": "Europe/Rome", "Manila": "Asia/Manila", "Moscow": "Europe/Moscow", "Shanghai": "Asia/Shanghai",
      "Seattle": "America/Los_Angeles", "London": "Europe/London", "New York City": "America/New_York", "NYC": "America/New_York", "New York": "America/New_York",
      "Chicago": "America/Chicago", "Los Angeles": "America/Los_Angeles", "Miami": "America/New_York", "Dallas": "America/Chicago", "Houston": "America/Chicago",
      "Austin": "America/Chicago", "Denver": "America/Denver", "Phoenix": "America/Phoenix", "Toronto": "America/Toronto", "Mexico City": "America/Mexico_City",
      "Sao Paulo": "America/Sao_Paulo", "São Paulo": "America/Sao_Paulo", "Istanbul": "Europe/Istanbul", "Ankara": "Europe/Istanbul", "Dubai": "Asia/Dubai",
      "Tel Aviv": "Asia/Jerusalem", "Warsaw": "Europe/Warsaw", "Helsinki": "Europe/Helsinki", "Sydney": "Australia/Sydney", "Lagos": "Africa/Lagos",
      "Cape Town": "Africa/Johannesburg", "Panama City": "America/Panama", "Jakarta": "Asia/Jakarta", "Bangkok": "Asia/Bangkok", "Taipei": "Asia/Taipei",
      "Amsterdam": "Europe/Amsterdam", "Berlin": "Europe/Berlin", "Rome": "Europe/Rome", "Vienna": "Europe/Vienna", "Stockholm": "Europe/Stockholm",
      "Wuhan": "Asia/Shanghai", "Guangzhou": "Asia/Shanghai", "Delhi": "Asia/Kolkata", "New Delhi": "Asia/Kolkata", "Mumbai": "Asia/Kolkata", "Lahore": "Asia/Karachi",
      "Boston": "America/New_York", "Washington": "America/New_York", "Philadelphia": "America/New_York", "Las Vegas": "America/Los_Angeles",
      "Minneapolis": "America/Chicago", "Detroit": "America/Detroit", "Cairo": "Africa/Cairo", "Riyadh": "Asia/Riyadh", "Doha": "Asia/Qatar", "Lima": "America/Lima",
      "Bogota": "America/Bogota", "Bogotá": "America/Bogota", "Santiago": "America/Santiago", "Athens": "Europe/Athens", "Lisbon": "Europe/Lisbon",
      "Dublin": "Europe/Dublin", "Zurich": "Europe/Zurich", "Brussels": "Europe/Brussels", "Prague": "Europe/Prague", "Budapest": "Europe/Budapest",
      "Hanoi": "Asia/Bangkok", "Ho Chi Minh City": "Asia/Ho_Chi_Minh", "Osaka": "Asia/Tokyo", "Melbourne": "Australia/Melbourne", "Auckland": "Pacific/Auckland",
      "Nairobi": "Africa/Nairobi", "Johannesburg": "Africa/Johannesburg", "Dhaka": "Asia/Dhaka", "Tehran": "Asia/Tehran", "Baghdad": "Asia/Baghdad"}
MONTH = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}
met = [r for r in T0 if r["cat"] == "meteo"]
unk = defaultdict(int)
ok = []
for r in met:
    m = re.search(r"temperature in (.+?) be .* on (\w+) (\d+)", r["q"] or "")
    if not m or m.group(1) not in TZ or m.group(2) not in MONTH:
        unk[m.group(1) if m else "?"] += 1
        continue
    tz = ZoneInfo(TZ[m.group(1)])
    mo, day = MONTH[m.group(2)], int(m.group(3))
    year = 2026 if mo >= 6 else 2027
    start = datetime(year, mo, day, tzinfo=tz).timestamp() * 1000
    r["hl"] = (r["t"] - start) / 3600000          # heures depuis le début du jour local visé
    ok.append(r)
print(f"  achats météo réglés : {len(met)} ; ville et date reconnues : {len(ok)} ; non reconnus : {dict(sorted(unk.items(), key=lambda x: -x[1])[:8])}")
ligne("météo | tous", ok)
for lo, hi, lab in ((-1e9, 0, "avant le jour local"), (0, 12, "jour local, 0 h-12 h"), (12, 16, "12 h-16 h"), (16, 20, "16 h-20 h"), (20, 24, "20 h-24 h"), (24, 30, "après minuit, 0-6 h"), (30, 1e9, "après minuit, 6 h et plus")):
    sub = [r for r in ok if lo <= r["hl"] < hi]
    if sub:
        ligne("météo | " + lab, sub)
