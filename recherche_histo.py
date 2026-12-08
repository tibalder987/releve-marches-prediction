#!/usr/bin/env python3
"""Test sur plusieurs années de la règle figée dans recherche/REGLE_TEST.md (lecture seule, aucun compte, aucun ordre).

  python3 recherche_histo.py --dir file/recherche/histo --debut 2023-11-23 --fin 2026-11-23 --max-seconds 3150

Étape 1, liste : marchés fermés de l'API officielle gamma-api.polymarket.com/markets/keyset dont la fin prévue tombe
  dans [debut, fin[, volume d'au moins 10 000 $, deux issues réglées à 0, 0,5 ou 1. Fenêtres de 15 jours.
  Sortie : marches-AAAAMMJJ.jsonl.gz (une ligne par marché), fenetres.jsonl (une ligne par fenêtre lue).
Étape 2, transactions : pour chaque marché de sport dont l'heure de début est connue, et pour chaque autre marché hors
  crypto et météo, transactions publiques (data-api.polymarket.com/v2/trades, sinon /trades) de la plus récente à la
  plus ancienne, jusqu'à 2 h après le début (sport) ou 24 h avant la fin prévue (autres), 10 pages de 1 000 au plus.
  Prix à 0,95 et plus ou à 0,05 et moins gardés. Ordre de lecture tiré au hasard (graine fixe).
  Sortie : trades-AAAAMMJJ-HHMMSS.jsonl.gz, une ligne par marché :
    {"id", "s": "v2" | "v1" | "0" (source, "0" = aucune transaction rendue), "n": transactions lues,
     "x": 1 si les 10 pages n'ont pas suffi, "tr": [[heure (s), indice de l'issue, 1 si le preneur achète, prix, parts]]}
  et fait.txt (marchés lus).
Relecture : si <dir>/relister.json existe ([[début, fin], ...]), ces périodes sont relues jour par jour et les marchés
  manquants ajoutés (marches-R*.jsonl.gz) ; sert quand une première liste s'est arrêtée trop tôt (mars 2026).
Première tranche (pas encore d'etat.jsonl dans --dir) : 240 s d'essai, qui lit aussi les transactions de quelques
marchés déjà listés. Code de sortie : 4 s'il reste du travail, 0 sinon, 5 si les API ne répondent pas.
"""
import argparse
import glob
import gzip
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

GAMMA = "https://gamma-api.polymarket.com/markets/keyset"
DATA = "https://data-api.polymarket.com"
UA = {"User-Agent": "releve-lecture-seule/1.0", "Accept": "application/json"}
STAT = {"ok": 0, "echecs": 0, "429": 0, "4xx": 0, "derniere_erreur": ""}
GAP = [0.05]
GAP_BASE = 0.05
NEXT = [0.0]
LOCK = threading.Lock()
PAGES = 10
FENETRE_J = 15
LIMIT = [500]

SPORT_LIGUES = set("""nba wnba nfl cfb cbb cwbb nhl khl shl ahl mlb kbo npb atp wta ufc mma boxing box f1 nascar golf pga
lpga liv cricket ipl bbl psl t20 odi test cs2 csgo dota2 lol val r6 cod rl ow euroleague nbl bkcba bkkbl epl es2 mls lal
ucl uel uecl ere elc fl1 bun bl2 dfb itsb por tur arg aus kor jap ksa sau den swe sui bel aut sco gre cze pol rou cro srb
usl ecu uru par ven bol mex ligamx bra bra2 chi lib sud col per1 fifwc fif uefa uwcl nwsl afc caf conc gold copa wcq
j1100 j2100 chi1 spl egy1 nor sea cdr fac efl mar1 ind1 tha1 chn1 jpn kor1 isl fin1 rugby nrl afl""".split())
SPORT_TXT = re.compile(r" vs\.? | win on |o/u|over/under|spread|handicap|both teams to score|exact score|\(-?\d+\.5\)|"
                       r"total (?:goals|points|kills|maps|games|sets|runs)|map \d|game \d winner|set \d winner", re.I)
CRYPTO_TXT = re.compile(r"bitcoin|\bbtc\b|ethereum|\beth\b|solana|\bsol\b|\bxrp\b|dogecoin|\bdoge\b|\bbnb\b|"
                        r"crypto|\bhype\b|cardano|\bada\b|litecoin|\bltc\b", re.I)
METEO_TXT = re.compile(r"temperature|°|precipitation|rainfall|snowfall|\binches of (?:rain|snow)", re.I)


def http_json(url, tries=3):
    for i in range(tries):
        with LOCK:
            now = time.time()
            wait = NEXT[0] - now
            NEXT[0] = max(now, NEXT[0]) + GAP[0]
        if wait > 0:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                out = json.loads(r.read().decode())
            STAT["ok"] += 1
            if STAT["ok"] % 200 == 0 and GAP[0] > GAP_BASE:
                with LOCK:
                    GAP[0] = max(GAP_BASE, GAP[0] / 1.2)
            return out
        except urllib.error.HTTPError as e:
            STAT["derniere_erreur"] = f"HTTP {e.code} @ {url[:140]}"
            if e.code == 429:
                STAT["429"] += 1
                with LOCK:
                    GAP[0] = min(1.0, GAP[0] * 1.5)
            elif 400 <= e.code < 500:
                STAT["4xx"] += 1
                return None
        except Exception as e:
            STAT["derniere_erreur"] = (type(e).__name__ + " " + str(e))[:160] + " @ " + url[:140]
        if i + 1 < tries:
            time.sleep(2.0 * (i + 1))
    STAT["echecs"] += 1
    return None


def tms(s):
    if not s:
        return 0
    s = str(s).replace(" ", "T")
    if s.endswith("+00"):
        s = s[:-3] + "+00:00"
    s = s.replace("Z", "+00:00")
    try:
        return int(datetime.fromisoformat(s).timestamp() * 1000)
    except Exception:
        return 0


def classe(m):
    """sport, crypto, meteo ou autres, d'après le contenu du marché (règle : « marché de sport » pour R1, « hors sport,
    crypto et météo » pour R2). L'heure de début ne sert pas à classer : l'API en donne aussi à des marchés météo,
    boursiers ou de publications (corrigé le 08/12/2026, voir recherche/REGLE_TEST_correction.md). Les marchés de
    sport sans heure de début (saison, championnat) sont écartés des deux règles."""
    ft = m.get("ft") or ""
    q = m.get("q") or ""
    lg = (m.get("ev") or "").split("-")[0].lower()
    if ft.startswith("sports"):
        return "sport"
    if ft.startswith("weather") or METEO_TXT.search(q):
        return "meteo"
    if ft.startswith("crypto") or CRYPTO_TXT.search(q):
        return "crypto"
    if m.get("smt") or lg in SPORT_LIGUES or SPORT_TXT.search(q):
        return "sport"
    return "autres"


def map_market(m):
    try:
        o = json.loads(m["outcomes"]) if isinstance(m.get("outcomes"), str) else m.get("outcomes")
        pay = [float(x) for x in (json.loads(m["outcomePrices"]) if isinstance(m.get("outcomePrices"), str) else m.get("outcomePrices"))]
    except Exception:
        return None
    if not o or len(o) != 2 or len(pay) != 2 or not m.get("conditionId"):
        return None
    if abs(pay[0] + pay[1] - 1) > 0.01 or pay[0] not in (0.0, 0.5, 1.0):
        return None
    e0 = (m.get("events") or [{}])[0] or {}
    fs = m.get("feeSchedule")
    out = {"id": str(m.get("id")), "cid": m.get("conditionId"), "q": (m.get("question") or "")[:140], "sl": m.get("slug") or "",
           "ev": e0.get("slug") or "", "et": (e0.get("title") or "")[:90], "o": o, "pay": pay, "end": tms(m.get("endDate")),
           "gst": tms(m.get("gameStartTime")), "es": tms(e0.get("startTime")), "cl": tms(m.get("closedTime")),
           "cr": tms(m.get("createdAt")), "ft": m.get("feeType") or "", "fr": fs.get("rate") if isinstance(fs, dict) else None,
           "smt": m.get("sportsMarketType") or "", "v": round(float(m.get("volumeNum") or 0)), "neg": bool(m.get("negRisk")),
           "uma": m.get("umaResolutionStatuses") or ""}
    out["k"] = classe(out)
    return out


def fenetres(debut, fin, jours=FENETRE_J):
    a = datetime.fromisoformat(debut).replace(tzinfo=timezone.utc)
    b = datetime.fromisoformat(fin).replace(tzinfo=timezone.utc)
    out = []
    while a < b:
        c = min(b, a + timedelta(days=jours))
        out.append((a.strftime("%Y-%m-%dT%H:%M:%SZ"), c.strftime("%Y-%m-%dT%H:%M:%SZ")))
        a = c
    return out


def lister(w, d, echantillon):
    """Liste une fenêtre ; rend (nombre lu, marchés gardés) ou None si l'API refuse."""
    cur, lus, gardes, pages, vides = None, 0, [], 0, 0
    while True:
        url = f"{GAMMA}?closed=true&limit={LIMIT[0]}&volume_num_min=10000&end_date_min={w[0]}&end_date_max={w[1]}"
        if cur:
            url += "&after_cursor=" + urllib.parse.quote(cur)
        j = http_json(url, tries=4)
        if j is None and LIMIT[0] != 100 and pages == 0:
            LIMIT[0] = 100
            continue
        if j is None:
            return None
        ms = j.get("markets") if isinstance(j, dict) else j
        ms = ms or []
        pages += 1
        for m in ms:
            lus += 1
            if echantillon is not None and len(echantillon) < 3:
                echantillon.append({"fenetre": w[0], "cles": sorted(m.keys()), "gameStartTime": m.get("gameStartTime"),
                                    "feeType": m.get("feeType"), "feeSchedule": m.get("feeSchedule"),
                                    "sportsMarketType": m.get("sportsMarketType"), "endDate": m.get("endDate"),
                                    "closedTime": m.get("closedTime"), "outcomePrices": m.get("outcomePrices"),
                                    "cles_evenement": sorted(((m.get("events") or [{}])[0] or {}).keys()),
                                    "question": (m.get("question") or "")[:120]})
            x = map_market(m)
            if x:
                gardes.append(x)
        cur = j.get("next_cursor") if isinstance(j, dict) else None
        vides = vides + 1 if not ms else 0
        if not cur or vides >= 50 or pages >= 2000:     # une page vide n'arrête pas la lecture si un curseur suit
            return lus, gardes


def debut_lecture(m):
    """Heure (s) jusqu'où remonter, ou None si le marché n'entre dans aucune des deux règles."""
    if m["k"] == "sport" and m["gst"]:
        return m["gst"] / 1000 + 2 * 3600
    if m["k"] == "autres" and m["end"]:
        return m["end"] / 1000 - 24 * 3600
    return None


def garder(t, idx, buy, p, z, t_stop, out):
    if t >= t_stop and (p >= 0.95 or p <= 0.05):
        out.append([t, idx, buy, round(p, 4), round(z, 2)])


def trades_v2(cid, t_stop):
    out, cur, n = [], None, 0
    for _ in range(PAGES):
        j = http_json(f"{DATA}/v2/trades?condition={cid}&limit=1000" + ("&cursor=" + urllib.parse.quote(cur) if cur else ""))
        if not isinstance(j, dict) or "data" not in j:
            return None, n, 0
        data = j["data"] or []
        last_t = None
        for x in data:
            try:
                t, p = int(x["timestamp"]), float(x["price"])
                last_t = t
                n += 1
                garder(t, int(x["outcome_index"]), 1 if x["side"] == "BUY" else 0, p, float(x["size"]), t_stop, out)
            except Exception:
                pass
        cur = (j.get("pagination") or {}).get("next_cursor")
        if not cur or not data or (last_t is not None and last_t < t_stop):
            return out, n, 0
    return out, n, 1


def trades_v1(cid, t_stop):
    out, n = [], 0
    for k in range(PAGES):
        j = http_json(f"{DATA}/trades?market={cid}&limit=1000&offset={1000 * k}&takerOnly=true")
        if not isinstance(j, list):
            return (None, n, 0) if k == 0 else (out, n, 1)
        last_t = None
        for x in j:
            try:
                t, p = int(x["timestamp"]), float(x["price"])
                last_t = t
                n += 1
                garder(t, int(x["outcomeIndex"]), 1 if x["side"] == "BUY" else 0, p, float(x["size"]), t_stop, out)
            except Exception:
                pass
        if len(j) < 1000 or (last_t is not None and last_t < t_stop):
            return out, n, 0
    return out, n, 1


def lire(m):
    t_stop = debut_lecture(m)
    tr, n, x = trades_v2(m["cid"], t_stop)
    src = "v2"
    if tr is None or n == 0:
        tr1, n1, x1 = trades_v1(m["cid"], t_stop)
        if tr1 is not None and n1 > 0:
            tr, n, x, src = tr1, n1, x1, "v1"
        elif tr is not None or tr1 is not None:
            tr, n, x, src = [], 0, 0, "0"
    if tr is None:
        return None
    return {"id": m["id"], "s": src, "n": n, "x": x, "tr": tr}


def charger_marches(d):
    ms = {}
    for p in sorted(glob.glob(os.path.join(d, "marches-*.jsonl.gz"))):
        with gzip.open(p, "rt") as f:
            for line in f:
                try:
                    m = json.loads(line)
                    m["k"] = classe(m)          # classement recalculé avec la version en vigueur
                    ms[m["id"]] = m
                except Exception:
                    pass
    return ms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--debut", required=True)
    ap.add_argument("--fin", required=True)
    ap.add_argument("--max-seconds", type=float, default=3150)
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.dir, exist_ok=True)
    essai = not os.path.exists(os.path.join(a.dir, "etat.jsonl"))
    duree = min(a.max_seconds, 240.0) if essai else a.max_seconds
    stop = lambda marge=45: time.time() - t0 > duree - marge

    # ---- étape 1 : liste
    fen_path = os.path.join(a.dir, "fenetres.jsonl")
    faites = set()
    if os.path.exists(fen_path):
        for line in open(fen_path):
            try:
                faites.add(json.loads(line)["w"][0])
            except Exception:
                pass
    toutes = fenetres(a.debut, a.fin)
    echantillon = [] if essai else None
    liste_echecs = 0
    for w in toutes:
        if w[0] in faites:
            continue
        if stop(120 if essai else 300):
            break
        r = lister(w, a.dir, echantillon)
        if r is None:
            liste_echecs += 1
            if liste_echecs >= 3:
                break
            continue
        lus, gardes = r
        with gzip.open(os.path.join(a.dir, "marches-" + w[0][:10].replace("-", "") + ".jsonl.gz"), "wt") as f:
            for m in gardes:
                f.write(json.dumps(m, separators=(",", ":"), ensure_ascii=False) + "\n")
        compte = {}
        for m in gardes:
            k = m["k"] + ("_heure" if m["k"] == "sport" and m["gst"] else "")
            compte[k] = compte.get(k, 0) + 1
        with open(fen_path, "a") as f:
            f.write(json.dumps({"w": w, "lus": lus, "gardes": len(gardes), "classes": compte}) + "\n")
        faites.add(w[0])
    if echantillon:
        json.dump(echantillon, open(os.path.join(a.dir, "echantillon.json"), "w"), ensure_ascii=False, indent=1)
    liste_finie = all(w[0] in faites for w in toutes)

    # ---- étape 1 bis : relecture jour par jour des périodes listées dans relister.json (liste incomplète la 1re fois)
    rel_path = os.path.join(a.dir, "relister.json")
    rel_fait_path = os.path.join(a.dir, "relister_fait.txt")
    if liste_finie and os.path.exists(rel_path):
        rel_fait = set(open(rel_fait_path).read().split()) if os.path.exists(rel_fait_path) else set()
        jours = []
        for deb, fin in json.load(open(rel_path)):
            jours += fenetres(deb, fin, 1)
        connus = set()
        for p in glob.glob(os.path.join(a.dir, "marches-*.jsonl.gz")):
            with gzip.open(p, "rt") as f:
                for line in f:
                    try:
                        connus.add(json.loads(line)["id"])
                    except Exception:
                        pass
        for w in jours:
            if w[0] in rel_fait or stop(600):
                continue
            r = lister(w, a.dir, None)
            if r is None:
                continue
            lus, gardes = r
            neufs = [m for m in gardes if m["id"] not in connus]
            with gzip.open(os.path.join(a.dir, "marches-R" + w[0][:10].replace("-", "") + ".jsonl.gz"), "wt") as f:
                for m in neufs:
                    f.write(json.dumps(m, separators=(",", ":"), ensure_ascii=False) + "\n")
            connus.update(m["id"] for m in neufs)
            with open(fen_path, "a") as f:
                f.write(json.dumps({"w": w, "relecture": 1, "lus": lus, "gardes": len(gardes), "nouveaux": len(neufs)}) + "\n")
            with open(rel_fait_path, "a") as f:
                f.write(w[0] + "\n")
            rel_fait.add(w[0])
        if any(w[0] not in rel_fait for w in jours):
            liste_finie = False

    # ---- étape 2 : transactions
    ms = charger_marches(a.dir)
    fait_path = os.path.join(a.dir, "fait.txt")
    fait = set(open(fait_path).read().split()) if os.path.exists(fait_path) else set()
    elig = sorted((i for i, m in ms.items() if debut_lecture(m) is not None), key=lambda i: (len(i), i))
    if liste_finie:
        random.Random(20261208).shuffle(elig)
    else:
        elig = elig[:150] if essai else []          # liste pas finie : seulement l'essai
    todo = [i for i in elig if i not in fait]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_path = os.path.join(a.dir, f"trades-{stamp}.jsonl.gz")
    wlock = threading.Lock()
    done = [0, 0, 0, {"v2": 0, "v1": 0, "0": 0}]

    def work(i):
        if stop():
            return
        r = lire(ms[i])
        with wlock:
            if r is None:
                done[2] += 1
                return
            out.write(json.dumps(r, separators=(",", ":")) + "\n")
            ff.write(i + "\n")
            done[0] += 1
            done[1] += len(r["tr"])
            done[3][r["s"]] += 1

    if todo:
        with gzip.open(out_path, "at") as out, open(fait_path, "a") as ff:
            with ThreadPoolExecutor(10) as ex:
                for k in range(0, len(todo), 200):
                    if stop():
                        break
                    if done[2] >= 60 and done[0] == 0:
                        break
                    list(ex.map(work, todo[k:k + 200]))
                    ff.flush()
    if done[0] == 0 and os.path.exists(out_path) and os.path.getsize(out_path) < 100:
        os.remove(out_path)
    total_elig = sum(1 for m in ms.values() if debut_lecture(m) is not None)
    reste = total_elig - len(fait & {i for i, m in ms.items() if debut_lecture(m) is not None}) - done[0]
    etat = {"debut": datetime.fromtimestamp(t0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "fin": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "essai": essai,
            "fenetres_lues": len(faites), "fenetres_total": len(toutes), "marches_listes": len(ms), "marches_eligibles": total_elig,
            "marches_lus_tranche": done[0], "sources": done[3], "transactions_gardees": done[1], "marches_en_echec": done[2],
            "restants": reste if liste_finie else None, "delai": round(GAP[0], 3), "limite_liste": LIMIT[0], "http": STAT}
    with open(os.path.join(a.dir, "etat.jsonl"), "a") as f:
        f.write(json.dumps(etat, ensure_ascii=False) + "\n")
    print(json.dumps(etat, ensure_ascii=False))
    if STAT["ok"] == 0:
        sys.exit(5)
    sys.exit(0 if (liste_finie and reste <= 0) else 4)


if __name__ == "__main__":
    main()
