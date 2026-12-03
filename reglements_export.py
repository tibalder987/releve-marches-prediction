#!/usr/bin/env python3
"""Règlements des marchés observés par le relevé en direct. Lecture seule : API publique, aucun compte, aucun ordre.

  python3 reglements_export.py --dir <dossier de sortie> [--max-seconds 3150] [--data <dossier data>]

Lit data/obs-*.jsonl(.gz) du dépôt, demande à l'API officielle (gamma-api.polymarket.com/markets/<id>) l'état de
chaque marché observé, et écrit <dir>/reglements.jsonl.gz : une ligne par marché réglé,
  {"id": ..., "pay": [paiement de l'issue 0, paiement de l'issue 1], "ct": date de clôture annoncée}.
Reprend d'une tranche à l'autre : un marché déjà réglé n'est pas redemandé. Dix requêtes par seconde au plus.
Lancé par file_5m.py (pistes.json) ; sert à découper par sous-groupe les achats théoriques du relevé en direct.
"""
import argparse
import gzip
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import polymarket_live as PL

PAS = 0.1           # intervalle minimal entre deux requêtes, en secondes
ATTENTE = 300       # délai avant la première requête : laisse les autres relevés lister leur univers


def observed_ids(data):
    ids = set()
    for name in sorted(os.listdir(data)):
        if not name.startswith("obs"):
            continue
        op = gzip.open if name.endswith(".gz") else open
        try:
            with op(os.path.join(data, name), "rt") as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    if not r.get("gone"):
                        ids.add(str(r["id"]))
        except Exception:
            continue
    return ids


def load(path):
    done = {}
    if os.path.exists(path):
        try:
            with gzip.open(path, "rt") as f:
                for line in f:
                    try:
                        r = json.loads(line)
                        done[str(r["id"])] = r
                    except Exception:
                        pass
        except Exception:
            pass
    return done


def save(path, done):
    tmp = path + ".tmp"
    with gzip.open(tmp, "wt") as f:
        for k in sorted(done, key=lambda x: (len(x), x)):
            f.write(json.dumps(done[k]) + "\n")
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--max-seconds", type=float, default=3150)
    ap.add_argument("--data", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
    ap.add_argument("--attente", type=float, default=ATTENTE)
    a = ap.parse_args()
    t0 = time.time()
    deadline = t0 + a.max_seconds - 120
    os.makedirs(a.dir, exist_ok=True)
    path = os.path.join(a.dir, "reglements.jsonl.gz")
    done = load(path)
    ids = observed_ids(a.data)
    todo = sorted(ids - set(done), key=lambda x: (len(x), x))
    time.sleep(max(0.0, min(a.attente, deadline - time.time() - 60)))
    lock = threading.Lock()
    state = {"next": time.time(), "vus": 0, "regles": 0, "echecs": 0, "suite": 0, "stop": False}

    def one(mid):
        if state["stop"] or time.time() > deadline:
            return
        with lock:
            wait = state["next"] - time.time()
            state["next"] = max(state["next"], time.time()) + PAS
        if wait > 0:
            time.sleep(wait)
        j = PL.http_json(PL.GAMMA_ONE + mid, tries=2)
        with lock:
            state["vus"] += 1
            if not isinstance(j, dict):
                state["echecs"] += 1
                state["suite"] += 1
                if state["suite"] >= 25:       # l'API refuse : on s'arrête, la tranche suivante reprendra
                    state["stop"] = True
                return
            state["suite"] = 0
            if j.get("closed"):
                try:
                    pay = [float(x) for x in json.loads(j["outcomePrices"])]
                except Exception:
                    return
                done[mid] = {"id": mid, "pay": pay, "ct": j.get("closedTime") or j.get("umaEndDate") or ""}
                state["regles"] += 1

    last = time.time()
    with ThreadPoolExecutor(4) as ex:
        for i, _ in enumerate(ex.map(one, todo)):
            if time.time() - last > 240:       # sauvegarde intermédiaire
                with lock:
                    save(path, done)
                last = time.time()
    save(path, done)
    etat = {"debut": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)), "fin": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "observes": len(ids), "a_demander": len(todo), "demandes": state["vus"], "nouveaux_regles": state["regles"],
            "regles_total": len(done), "echecs": state["echecs"], "arret_api": state["stop"], "derniere_erreur": PL.STAT.get("derniere_erreur", "")}
    with open(os.path.join(a.dir, "reglements_etat.jsonl"), "a") as f:
        f.write(json.dumps(etat, ensure_ascii=False) + "\n")
    print(json.dumps(etat, ensure_ascii=False))


if __name__ == "__main__":
    main()
