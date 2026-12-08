# Règle figée pour le test sur 3 ans et le test de 30 jours

Figée le 08/12/2026 avant toute lecture de données anciennes, à la demande de Thibault (« lance le test et analyse
ce scénario sur une durée plus ancienne, genre 3 ans »). L'heure du commit fait foi. Lecture seule : API publiques,
aucun compte, aucun ordre.

## Ce que j'avais déjà vu

- Les 14 jours du relevé en direct (23/11 au 07/12/2026) et les transactions de leurs 29 601 marchés. L'idée de cette
  règle vient de là, d'une lecture exploratoire écrite après la validation (`recherche_trades_moment.py`) : aucune
  transaction perdante à 0,996-0,999 trois heures et plus après le début des matchs, ni après la fin prévue des
  marchés « autres ».
- Le rejeu de mai à novembre 2026 : historiques de prix, règles au prix milieu 0,990-0,995. Jamais la règle ci-dessous.
- Rien des transactions de 2023, 2024 et 2025.

## Règles

- **R1, sport terminé.** Marché de sport à deux issues dont l'heure de début annoncée (`gameStartTime`) est connue.
  Achat du favori au premier prix compris entre 0,996 et 0,999 payé par un acheteur réel, trois heures ou plus après
  l'heure de début annoncée. « Payé par un acheteur réel » : transaction où le preneur achète le favori à ce prix, ou
  vend l'issue opposée à 0,001-0,004 (même position économique). Un achat par marché.
- **R2, autres marchés après la fin prévue.** Marché à deux issues hors sport, crypto et météo. Même achat, au premier
  prix entre 0,996 et 0,999 à partir de la fin prévue (`endDate`). Un achat par marché.
- Tranches : « 0,996-0,998 » = prix de 0,9955 à moins de 0,9985 ; « 0,999 » = de 0,9985 à moins de 0,9995.
- Mise : 1 000 $ au plus, plafonnée au montant réellement échangé dans cette transaction, 5 parts au moins.
- Frais : barème publié actuel (lu le 08/12/2026) appliqué à toute la période, ce qui est prudent si ces marchés
  n'avaient pas de frais à l'époque. Le résultat sans frais est donné à côté.
- Perte : le favori ne paie pas 1 (réglé à 0 ou à 0,5).

## Données

- Marchés : API officielle `gamma-api.polymarket.com/markets/keyset`, fermés, à deux issues, réglés à 0, 0,5 ou 1,
  volume d'au moins 10 000 $ (même seuil que le rejeu), fin prévue entre le 23/11/2023 et le 22/11/2026 : trois ans,
  avant les 14 jours déjà vus.
- Transactions : API officielle `data-api.polymarket.com` (`/v2/trades` ; `/trades` si la première ne rend rien), de
  la plus récente à la plus ancienne, jusqu'à 2 heures après le début (sport) ou 24 heures avant la fin prévue
  (autres), 10 pages de 1 000 au plus. Prix à 0,95 et plus ou à 0,05 et moins gardés.
- Ordre de lecture tiré au hasard (graine fixe), pour que des résultats partiels restent représentatifs.

## Critère, fixé maintenant

Pour R1 et R2 séparément, sur toute la période :

- (a) au moins 150 achats ;
- (b) borne haute du taux de perte par marché (Wilson, 97,5 % : deux règles testées) sous le seuil d'équilibre
  g / (1 + g), g étant le gain moyen par dollar d'un achat gagnant, frais déduits ;
- (c) borne basse de l'intervalle à 97,5 % du rendement par dollar engagé (rééchantillonnage des événements,
  2 000 tirages) au-dessus de zéro.

Règle retenue si (a), (b) et (c). Dite « robuste » si, en plus, aucune année n'a un rendement estimé négatif
(décembre 2023 compté avec 2024 ; 2026 jusqu'au 22/11).

Lectures descriptives, sans critère : par année, par tranche de prix, par discipline, par délai après le début
(3-5 h, 5-24 h, plus de 24 h), tranche 2-3 h pour comparaison, sans frais, liste des pertes.

## Test de 30 jours

Mêmes règles, mêmes critères, sur les achats dont la transaction a lieu entre le 08/12/2026 06:30 UTC et le
07/01/2027 06:30 UTC. Lecture unique, quand au moins 95 % des marchés concernés sont réglés, au plus tôt le
10/01/2027. Rien ne tourne en continu : les transactions et les règlements restent publics et seront lus après coup.

## Ce qui reste supposé

- Qu'un acheteur de plus aurait été servi à ce prix : la mise est plafonnée à la transaction réelle, mais la file
  d'attente et la vitesse ne sont pas mesurées.
- Les frais historiques.
- L'heure de début annoncée : un retard ou un report n'est pas toujours reporté dans `gameStartTime`.
