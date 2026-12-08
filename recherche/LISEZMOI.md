# Recherche élargie du 08/12/2026

Lecture seule : API publiques, aucun compte, aucun ordre.

| Fichier | Rôle |
|---|---|
| `recherche/HYPOTHESES.md`, `HYPOTHESES_complement.md`, `HYPOTHESES_complement2.md` | Hypothèses H1 à H12, écrites et poussées avant le calcul de leurs résultats. L'heure des commits fait foi. |
| `recherche_trades.py` | Lit les transactions publiques (API officielle `data-api.polymarket.com/v2/trades`) des 29 601 marchés observés par le relevé en direct ; garde les prix à 0,95 et plus ou à 0,05 et moins. Sortie : `file/recherche/trades-*.jsonl.gz`. Exécuté sur GitHub le 08/12/2026 de 04:37 à 05:28 UTC : 826 092 transactions gardées, aucun échec. |
| `recherche.json` | Liste des commandes du mode recherche de `file_5m.py`. Tout est lu : une relance ne refait rien. |
| `recherche_carnets.py` | Une passe sur les carnets relevés (`data/obs-*`) : sorties de zone, durée de présence, niveaux d'acheteur et de vendeur, carnet serré. |
| `recherche_analyse.py` | Hypothèses H3 à H8 et H12 sur ces extractions, en découverte puis en validation. |
| `recherche_trades_analyse.py` | Hypothèses H1, H2, H2b et H10 sur les transactions réelles. |
| `recherche_trades_moment.py` | Lecture exploratoire, écrite après la validation : H10 selon le moment (heures depuis le début du match, avant ou après la fin prévue). Ne prouve rien. |
| `recherche_recompenses.py` | Récompenses de liquidité marché par marché (fichiers `mko-*.json` de la piste 1), choix fait d'après la veille. Exploratoire. |

Coupure : découverte avant le 01/12/2026 00:00 UTC, validation ensuite.

Commandes, depuis la racine du dépôt :

```
python3 -I recherche_carnets.py data file/pistes_polymarket/reglements.jsonl.gz /tmp/carnets.json
python3 -I recherche_analyse.py /tmp/carnets.json decouverte
python3 -I recherche_analyse.py /tmp/carnets.json validation
python3 -I recherche_trades_analyse.py file/recherche data file/pistes_polymarket/reglements.jsonl.gz decouverte
python3 -I recherche_trades_analyse.py file/recherche data file/pistes_polymarket/reglements.jsonl.gz validation
python3 -I recherche_trades_moment.py file/recherche data file/pistes_polymarket/reglements.jsonl.gz
python3 -I recherche_recompenses.py file/pistes_polymarket
```

Le modèle à plusieurs critères (H9) a été calculé en ligne de commande et n'est pas versé ici : il est rejeté (sur-ajustement).

Les résultats et leur lecture sont dans le document, section « Recherche élargie ».
