# Suivi de tendance : résultats sur 20 ans (08/12/2026)

Règle figée dans [`REGLE_TENDANCE.md`](REGLE_TENDANCE.md), poussée le 08/12/2026 à 18:55 UTC (commit `0f99161`) avant tout calcul. Calcul exécuté le 08/12/2026 vers 19:00 UTC avec [`tendance_test.py`](tendance_test.py) ; sortie complète dans [`resultats/tendance_20ans.txt`](resultats/tendance_20ans.txt).

## Verdict

**Non concluant pour les deux versions jugées.** Le suivi de tendance gagne en moyenne sur 2004-2024, mais 20 ans ne suffisent pas à exclure la chance au niveau de confiance fixé. Avec 10 000 €, la stratégie ne peut pas être appliquée telle qu'elle est conçue : les contrats, même micro, sont trop gros.

| 01/01/2004 → 28/03/2024, après coûts | Par an [98,75 %] | Sharpe | Pire baisse | Après publication (2016-2024) | Années négatives |
|---|---|---|---|---|---|
| A, idéale, 16 marchés à petits contrats | +5,4 % [−4,6 / +15,1] | 0,29 | −48,1 % | +1,2 % par an | 8 sur 21 |
| B, 10 000 € en contrats entiers | +2,3 % [−3,6 / +8,2] | 0,19 | −38,0 % | +5,1 % par an | 10 sur 21 |
| Référence A avec taux et yen (20 marchés) | +7,5 % [−1,9 / +16,1] | 0,42 | −34,7 % | +6,3 % par an | 7 sur 21 |

Pourcentages rapportés aux 10 000 € de départ, sans capitalisation.

## Ce que montrent les chiffres

- **Peu de gagnantes, mais de grosses gagnantes.** Version A : 681 positions, 20 % gagnantes, gain moyen 293 €, perte moyenne 52 €, soit un rapport de 5,7. Mois gagnants : 49 %.
- **De longues traversées du désert.** Version A : du 29/01/2018 au 04/12/2019, −48,1 % du capital de départ.
- **Une perte rare et lourde.** Le 16/01/2015, après la fin du cours plancher du franc suisse, une seule position courte sur le franc a coûté 1 717 € en un jour dans la version B (−17 %).
- **Avec 10 000 €, le portefeuille n'est pas diversifié.** Version B : la plupart des marchés restent à zéro contrat presque tout le temps (argent 0 % des jours, essence 0 %, or 3 %) ; la plus grosse position est de 1 à 3 contrats. Le résultat vient surtout de trois indices boursiers. Sans l'année 2017 (+40,2 %), la version B rapporte +0,3 % par an.
- **Capital minimum.** Pour tenir 4 contrats par marché, il faudrait de 53 000 € (dollar canadien) à 910 000 € (argent) par marché ; 277 000 € en moyenne, aux prix et au risque du 28/03/2024.
- **Les taux comptent.** Avec les contrats de taux américains et le yen, le résultat idéal passe de +5,4 % à +7,5 % par an et 2022 de +6,9 % à +32,8 %. Ces contrats n'existent pas en version micro dans les données.

## Exécuté et supposé

- **Exécuté** : tous les chiffres ci-dessus, sur les données publiques de pysystemtrade (commit `bbf5cf8`).
- **Supposé** : les coûts de la configuration de Carver (écart + commission par contrat) ; un prix par jour (le dernier relevé) ; aucun intérêt sur le capital ; aucune contrainte de marge ; un multiplicateur de diversification fixé à 2,0.
- **Non trouvé** : des données gratuites et ajustées après le 28/03/2024 dans cette source. Les années 2024-2026 (forte baisse puis +15,7 % pour l'indice SG CTA sur neuf mois de 2026, selon la presse) ne sont pas testées.
