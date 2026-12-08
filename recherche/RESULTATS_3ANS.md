# Résultats du test sur 3 ans (08/12/2026)

Lecture seule : API officielles `gamma-api.polymarket.com` (liste des marchés) et `data-api.polymarket.com/v2/trades`
(transactions), lues par la tâche GitHub `file2` du 08/12/2026 06:18 au 11:40 UTC. 501 792 marchés fermés listés
(fin prévue du 23/11/2023 au 22/11/2026, volume d'au moins 10 000 $), 253 072 éligibles, tous lus, aucun échec.
État des données : commit bddcc36d7bf913981c09a0d3c2408fc58fac90f3.

## R1 et R2 (règle figée `REGLE_TEST.md`) : non retenues

| Règle | Achats | Pertes | Taux de perte [97,5 %] | Seuil | Rendement [97,5 %] |
|---|---|---|---|---|---|
| R1, sport, 3 h et plus après le début | 16 460 | 80 | 0,486 % [0,379-0,624] | 0,140 % | −0,155 % [−0,319 / −0,019] |
| R2, autres marchés après la fin prévue | 23 143 | 140 | 0,605 % [0,501-0,730] | 0,196 % | −0,092 % [−0,224 / +0,017] |

Avec le classement fautif d'avant la correction : R1 24 912 achats, 167 pertes, −0,183 %. Détail : sortie de `python3 -I recherche_histo_analyse.py file/recherche/histo` sur l'état bddcc36.

## P1, P2, P3 (ordre posé, `REGLE_POSE.md`) : validation à l'aveugle

Validation : 198 824 marchés lus après la découverte (commit 95459c6).

| Règle | Achats | Pertes | Taux / borne 98,33 % / seuil | Rendement par mise [98,33 %] | Un cran de plus | Verdict |
|---|---|---|---|---|---|---|
| P1, sport 3-24 h, 0,996-0,999 | 55 296 | 14 | 0,025 % / 0,048 % / 0,105 % | +0,085 % [+0,066 / +0,099] | −0,015 % [−0,034 / −0,001] | retenue, robuste |
| P2, sport 3-24 h, 0,990-0,995 | 8 540 | 56 | 0,656 % / 0,900 % / 0,927 % | +0,310 % [+0,078 / +0,495] | +0,208 % [−0,023 / +0,394] | retenue, robuste |
| P3, autres, 0-24 h après la fin, 0,980-0,989 | 3 295 | 54 | 1,639 % / 2,258 % / 1,594 % | −0,045 % [−0,625 / +0,509] | −0,147 % | non retenue |

Par année, P1 : 2024 +0,117 %, 2025 +0,096 %, 2026 +0,082 %. P2 : 2024 +0,894 %, 2025 +0,611 %, 2026 +0,181 %
(en baisse). Durée de l'achat à la clôture du marché, médiane : P1 1,4 h, P2 2,1 h. Détail : `resultats/P_validation.txt`.

## Ce qui reste supposé

Être servi. Le calcul suppose notre ordre en tête de file au prix de la première vente réelle d'au moins 100 $.
P1 ne survit pas à un cran de plus : il faut être déjà placé à ce prix avant les autres. Sur les 14 jours de carnets
relevés (`resultats/file_14_jours.txt`, exploratoire), un ordre de 100 $ posé derrière la quantité affichée aurait
été servi 35 % des fois pour P1 (139 essais) et 18 % pour P2 (473 essais), sans perte. Seuls de vrais ordres
mesureraient le taux de service et le tri défavorable des ordres servis.

Trou dans la source : très peu de marchés à fin prévue du 05/03 au 25/03/2026 dans la liste filtrée sur le volume,
même relue jour par jour (cause non trouvée).
