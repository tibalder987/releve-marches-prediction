# Règle figée : suivi de tendance sur contrats à terme

Écrite le 08/12/2026 et poussée **avant tout calcul de rendement**. Avant d'écrire, j'ai seulement regardé : la liste des fichiers, les dates de début et de fin des séries, le dernier prix de chaque série (pour la taille des contrats) et la configuration (taille, commission, coût d'écart). Aucun rendement, aucun graphique.

## Données

- Dépôt public `robcarver17/pysystemtrade`, commit `bbf5cf823e16be1cca27493a94099eb8cf33f6e7` (02/11/2026) :
  - `data/futures/adjusted_prices_csv` : prix quotidiens ajustés des changements d'échéance ;
  - `data/futures/csvconfig/instrumentconfig.csv` : taille du contrat (`Pointsize`), commission par contrat (`PerBlock`) ;
  - `data/futures/csvconfig/spreadcosts.csv` : coût d'écart par contrat traité (`SpreadCost`, en points de prix) ;
  - `data/futures/fx_prices_csv/EURUSD.csv` : change euro-dollar.
- Les séries s'arrêtent le **28/03/2024** : il n'y a rien après dans cette source.
- Un prix par jour : le dernier relevé de chaque date.

## Marchés (critère écrit avant calcul)

**U1, jugé** : les sous-jacents qui ont un contrat micro ou mini dans la configuration, avec un historique qui commence avant le 01/01/2003 (pour que la moyenne lente soit prête en 2004). Crypto exclue (historique trop court). Taille et coûts : ceux du petit contrat. 16 marchés :

`SP500_micro`, `NASDAQ_micro`, `DOW` (micro), `GOLD_micro`, `SILVER` (1 000 onces), `COPPER-micro`, `CRUDE_W_micro`, `GASOILINE_micro`, `EUR_micro`, `GBP_micro`, `AUD_micro`, `CAD_micro`, `CHF_micro`, `CORN_mini`, `SOYBEAN_mini`, `WHEAT_mini`.

**U2, référence non jugée** : U1 plus quatre grands contrats sans version micro, pour comparer avec la littérature : `US2`, `US5`, `US10` (taux américains) et `JPY`.

## Règle

1. **Prévision par marché.** Trois croisements de moyennes mobiles exponentielles du prix : 16/64, 32/128 et 64/256 jours. Chacun vaut (moyenne rapide − moyenne lente) divisé par l'écart type quotidien du prix (moyenne exponentielle sur 35 jours), multiplié par 3,75, 2,65 et 1,87 respectivement (échelles publiées par Robert Carver, *Systematic Trading*, 2015). Prévision = moyenne des trois × 1,1, bornée entre −20 et +20. Positive : on achète ; négative : on vend.
2. **Taille.** Capital 10 000 €, cible de volatilité 20 % par an. Position en contrats = (10 000 € × 20 % / 16) / (risque quotidien d'un contrat en euros) × prévision / 10 × (1 / nombre de marchés) × 2,0.
3. **Décalage.** La position du jour est calculée avec les prix de la veille.
4. **Tampon.** On ne traite que si la position détenue sort d'une bande de ± 10 % de la position moyenne (prévision 10) autour de la cible ; on traite alors jusqu'au bord de la bande.
5. **Coûts.** Par contrat traité : `SpreadCost` × taille + `PerBlock`. Pas d'intérêts sur le capital, pas de marge modélisée.
6. **Version A, idéale** : fractions de contrats permises. **Version B, réelle** : nombres entiers de contrats.
7. Résultats en euros, sans capitalisation : chaque gain est rapporté aux 10 000 € de départ.

## Périodes

- **Test complet** : 01/01/2004 → 28/03/2024.
- **Après publication** : 01/01/2016 → 28/03/2024. Les paramètres ont été publiés en 2015 ; ces années sont donc des données que leur auteur n'avait pas.

## Critère (versions A et B sur U1, correction de Bonferroni pour 2)

- **Retenue** si (a) la borne basse à 98,75 % (quantile 1,25 %) du rendement annuel moyen après coûts est positive sur 2004-2024, par rééchantillonnage des mois (2 000 tirages), et (b) le rendement moyen est positif après publication.
- **Non concluant** si l'estimation est positive mais la borne basse négative.
- **Non retenue** sinon.

Descriptif, sans jugement : résultat par année, pire baisse, part des mois gagnants, taux de réussite des positions et rapport gain moyen / perte moyenne, capital minimum par marché (4 contrats à prévision 10, avec les prix et le risque du 28/03/2024).
