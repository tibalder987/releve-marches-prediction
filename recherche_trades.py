#!/usr/bin/env python3
"""Transactions publiques des marchés observés par le relevé en direct (lecture seule, aucun compte).

  python3 recherche_trades.py --dir file/recherche --data data --max-seconds 3150

Pour chaque marché de data/meta.jsonl vu au moins une fois dans la zone 0,98-0,999 par polymarket_live.py, lit
les transactions publiques (data-api.polymarket.com/v2/trades, API officielle) de la plus récente à la plus
ancienne, jusqu'à deux heures avant sa première photo dans la zone (40 pages de 1 000 au plus), et garde celles
dont le prix est à 0,95 ou plus, ou à 0,05 ou moins.

Une ligne par marché dans trades-*.jsonl.gz :
  {"id", "n": transactions lues, "tronque": 1 si les 40 pages n'ont pas suffi,
   "tr": [[heure (s), indice de l'issue, 1 si le preneur achète sinon 0, prix, parts], ...]}
Reprend où il s'est arrêté (trades_fait.txt). Code de sortie : 4 s'il reste des marchés à lire, 0 sinon,
5 si l'API ne répond pas. Les hypothèses que ces données servent à tester sont dans recherche/HYPOTHESES.md.
"""
import argparse
import glob
import gzip
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

DATA = os.environ.get("RECHERCHE_DATA", "https://data-api.polymarket.com")
UA = {"User-Agent": "releve-lecture-seule/1.0", "Accept": "application/json"}
STAT = {"ok": 0, "echecs": 0, "429": 0, "derniere_erreur": ""}
GAP = [0.1]
NEXT = [0.0]
LOCK = threading.Lock()
MARGE = 2 * 3600
PAGES = 40


def http_json(url, tries=3):
    for i in range(tries):
        with LOCK:
            now = time.time()
            wait = NEXT[0] - now
            NEXT[0] = max(now, NEXT[0]) + GAP[0]
        if wait > 0:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                out = json.loads(r.read().decode())
            STAT["ok"] += 1
            return out
        except urllib.error.HTTPError as e:
            if e.code == 429:
                STAT["429"] += 1
                GAP[0] = min(1.0, GAP[0] * 1.5)
            STAT["derniere_erreur"] = f"HTTP {e.code} @ {url[:120]}"
        except Exception as e:
            STAT["derniere_erreur"] = (type(e).__name__ + " " + str(e))[:160] + " @ " + url[:120]
        if i + 1 < tries:
            time.sleep(1.5 * (i + 1))
    STAT["echecs"] += 1
    return None


def premieres_photos(data, cache):
    """Première photo de chaque marché dans la zone (ms), d'après les relevés obs-*."""
    if os.path.exists(cache):
        try:
            return json.load(open(cache))
        except Exception:
            pass
    first = {}
    for p in sorted(glob.glob(os.path.join(data, "obs-*.jsonl*"))):
        f = gzip.open(p, "rt") if p.endswith(".gz") else open(p)
        with f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("gone"):
                    continue
                i = r["id"]
                if i not in first or r["t"] < first[i]:
                    first[i] = r["t"]
    json.dump(first, open(cache, "w"))
    return first


def trades(cid, t_stop):
    """Transactions du marché, de la plus récente à la plus ancienne, jusqu'à t_stop (secondes)."""
    out, cur, n = [], None, 0
    for _ in range(PAGES):
        j = http_json(f"{DATA}/v2/trades?condition={cid}&limit=1000" + ("&cursor=" + urllib.parse.quote(cur) if cur else ""))
        if not j or "data" not in j:
            return None, n, None
        data = j["data"] or []
        last_t = None
        for x in data:
            try:
                t, p = int(x["timestamp"]), float(x["price"])
                last_t = t
                if t < t_stop:
                    continue
                n += 1
                if p >= 0.95 or p <= 0.05:
                    out.append([t, int(x["outcome_index"]), 1 if x["side"] == "BUY" else 0, round(p, 4), round(float(x["size"]), 2)])
            except Exception:
                pass
        cur = (j.get("pagination") or {}).get("next_cursor")
        if not cur or not data or (last_t is not None and last_t < t_stop):
            return out, n, 0
    return out, n, 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="file/recherche")
    ap.add_argument("--data", default="data")
    ap.add_argument("--max-seconds", type=float, default=3150)
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.dir, exist_ok=True)
    cid = {}
    for line in open(os.path.join(a.data, "meta.jsonl")):
        try:
            m = json.loads(line)
            if m.get("cid"):
                cid[m["id"]] = m["cid"]
        except Exception:
            pass
    first = premieres_photos(a.data, os.path.join(a.dir, "premieres_photos.json"))
    fait_path = os.path.join(a.dir, "trades_fait.txt")
    fait = set(open(fait_path).read().split()) if os.path.exists(fait_path) else set()
    todo = sorted((i for i in first if i in cid and i not in fait), key=lambda i: first[i])
    total = len(todo)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_path = os.path.join(a.dir, f"trades-{stamp}.jsonl.gz")
    wlock = threading.Lock()
    done = [0, 0, 0]          # marchés écrits, transactions gardées, échecs de marché

    def work(i):
        if time.time() - t0 > a.max_seconds - 45:
            return
        tr, n, trunc = trades(cid[i], first[i] / 1000 - MARGE)
        if tr is None:
            with wlock:
                done[2] += 1
            return
        with wlock:
            out.write(json.dumps({"id": i, "n": n, "tronque": trunc, "tr": tr}, separators=(",", ":")) + "\n")
            ff.write(i + "\n")
            done[0] += 1
            done[1] += len(tr)

    with gzip.open(out_path, "at") as out, open(fait_path, "a") as ff:
        with ThreadPoolExecutor(6) as ex:
            for k in range(0, len(todo), 120):
                if time.time() - t0 > a.max_seconds - 45:
                    break
                if done[2] >= 40 and done[0] == 0:
                    break
                list(ex.map(work, todo[k:k + 120]))
                ff.flush()
    reste = total - done[0]
    etat = {"debut": datetime.fromtimestamp(t0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "fin": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "marches_lus": done[0], "transactions_gardees": done[1],
            "marches_en_echec": done[2], "restants": reste, "deja_faits": len(fait), "delai": round(GAP[0], 3), "http": STAT}
    with open(os.path.join(a.dir, "etat.jsonl"), "a") as f:
        f.write(json.dumps(etat, ensure_ascii=False) + "\n")
    print(json.dumps(etat, ensure_ascii=False))
    if done[0] == 0 and os.path.exists(out_path) and os.path.getsize(out_path) < 100:
        os.remove(out_path)
    if done[0] == 0 and reste > 0:
        sys.exit(5)
    sys.exit(4 if reste > 0 else 0)


if __name__ == "__main__":
    main()
