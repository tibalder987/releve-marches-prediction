# Règles figées « ordre d'achat posé après la fin de l'événement » (P1, P2, P3)

Figées le 08/12/2026 avant toute lecture des données de validation. L'heure du commit fait foi. Lecture seule : API
publiques, aucun compte, aucun ordre.

## D'où elles viennent

Recherche demandée par Thibault le 08/12/2026 (« creuse-toi la tête pour trouver quelque chose de gagnant »). Elle a
porté sur la seule **découverte** : les 59 322 marchés dont les transactions étaient lues au commit 95459c6
(08/12/2026 08:04 UTC), tirés au hasard parmi les marchés de 3 ans (`recherche_histo.py`) : ce sont les marchés
des fichiers `file/recherche/histo/trades-20261208-062026`, `-065200` et `-071244` (`.jsonl.gz`). Environ 25 200 variantes ont été comparées (`recherche_histo_variantes.py`) :
acheter comme un preneur, ou acheter avec un ordre posé ; tranche de prix ; délai ; taille de la transaction ;
groupe de marchés. Ce grand nombre d'essais est la raison de la validation ci-dessous.

Ce que la découverte montre : acheter le favori en preneur perd à tous les prix, mais l'acheter **avec un ordre posé,
servi par quelqu'un qui vend** gagne, une fois l'événement terminé. Exemple : P1 sur la découverte, 15 267 achats,
5 pertes, +0,076 % par mise de 100 $ [+0,040 / +0,102].

## Règles

Toutes : un achat par marché, mise de 100 $, ordre d'achat posé (sans frais de preneur). L'achat est réputé servi
au prix de la **première vente réelle du favori** d'au moins 100 $ dans la fenêtre (transaction où le preneur vend
le favori, ou achète l'issue opposée au prix complémentaire). Perte : le favori ne paie pas 1.

- **P1, sport terminé, 0,996-0,999.** Marché de sport à heure de début connue ; vente au prix de 0,9955 à moins de
  0,9995 ; entre 3 h et 24 h après l'heure de début annoncée.
- **P2, sport terminé, 0,990-0,995.** Même chose, prix de 0,99 à moins de 0,9955.
- **P3, autres marchés après la fin prévue, 0,980-0,989.** Marché hors sport, crypto et météo ; vente au prix de
  0,98 à moins de 0,99 ; entre 0 et 24 h après la fin prévue.

Classement des marchés : celui de `recherche_histo.py` corrigé (`REGLE_TEST_correction.md`).

## Validation

Données : tous les marchés éligibles lus **après** le commit 95459c6, c'est-à-dire absents de ces trois fichiers
(environ 79 % des 3 ans, du 23/11/2023 au 22/11/2026). Lecture unique, quand
`recherche_histo.py` a fini.

Critère, pour chaque règle séparément (trois règles : niveau 98,33 %, correction de Bonferroni) :

- (a) au moins 150 achats ;
- (b) borne haute du taux de perte (Wilson, 98,33 %) sous le seuil d'équilibre g / (1 + g), g étant le gain moyen
  par dollar d'un achat gagnant ;
- (c) borne basse de l'intervalle à 98,33 % du rendement par mise (rééchantillonnage des événements, 2 000 tirages)
  au-dessus de zéro.

Règle retenue si (a), (b) et (c) ; dite « robuste » si, en plus, aucune année n'a un rendement estimé négatif.
Descriptif : durée entre l'achat et la clôture du marché (`closedTime`), rendement par jour de capital immobilisé.

Les mêmes règles entrent dans le test de 30 jours (achats du 08/12/2026 06:30 UTC au 07/01/2027 06:30 UTC).

## Ce qui reste supposé, et c'est le point faible

- **Être servi.** Le calcul suppose que notre ordre de 100 $ est en tête de file et servi par la première vente. Sur
  Polymarket, un ordre posé est servi dans l'ordre d'arrivée à un même prix : derrière d'autres ordres, il peut
  n'être servi que plus tard, ou pas du tout, et plutôt quand de gros vendeurs arrivent, ce qui n'est pas forcément
  bon signe. L'historique des carnets n'est pas publié : ce point ne se mesure pas sur 3 ans. Il se mesure en partie
  sur les 14 jours de carnets relevés (lecture séparée, exploratoire), et vraiment avec de vrais ordres.
- Prendre l'heure de début annoncée pour l'heure réelle.
