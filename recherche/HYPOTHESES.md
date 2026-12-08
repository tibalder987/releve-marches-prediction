# Recherche élargie : hypothèses figées avant de regarder leurs résultats

Écrit le 08/12/2026 vers 04:45 UTC, avant tout calcul sur ces hypothèses. Lecture seule, API publiques.

Données : relevé en direct des carnets du 23/11 au 07/12/2026 (`data/`), règlements exacts
(`file/pistes_polymarket/reglements.jsonl.gz`), et, pour H1 et H2, les transactions publiques des marchés
observés (`file/recherche/`, relevées à partir du 08/12/2026 par `recherche_trades.py`).

Coupure : **découverte** = avant le 01/12/2026 00:00 UTC ; **validation** = à partir de cette date.
Une hypothèse n'est retenue que si elle passe en découverte puis, lue une seule fois, en validation.
Intervalles : rééchantillonnage par événement (2 000 tirages), 95 %. Correction de Bonferroni sur le nombre
de cellules portées en validation.

Ce que je connaissais déjà des 14 jours avant d'écrire ces lignes (biais possible) : le témoin perd 0,36 % ;
taux de perte par catégorie, type de marché, fenêtre large et tranche de prix du vendeur ; les six pertes
crypto ; les pertes football du 06/12. Je n'avais regardé aucun résultat pour : les sorties de zone vers le
bas (H3), la durée de présence (H4), le prix de l'acheteur (H5, H8), les minutes après le coup d'envoi par
discipline (H6), l'heure locale des marchés météo (H7), les transactions réelles (H1, H2).

## Idée directrice

L'acheteur de quasi-certitudes perd parce qu'il paie plus que la probabilité réelle. Celui qui lui vend
(l'ordre de vente en attente à 0,99 et plus, autrement dit l'achat de l'issue improbable pour quelques
dixièmes de centime) doit donc gagner, si ses ordres sont servis dans les mêmes proportions. H1 le mesure sur
les transactions réelles.

## Hypothèses principales

- **H1, vendre la quasi-certitude.** Sur chaque transaction où un preneur achète le favori à un prix `p` entre
  0,98 et 0,999 (ou vend l'issue opposée à 1 − p), le poseur d'ordre gagne `p − paiement du favori` par part,
  pour un capital risqué de `1 − p`. Mesure : somme des gains / somme des capitaux risqués. Cellules : tous
  prix ; 0,980–0,989 ; 0,990–0,995 ; 0,996–0,998 ; 0,999. Retenue si la borne basse de l'intervalle est
  au-dessus de zéro en découverte puis en validation.
- **H2, acheter la quasi-certitude en ordre posé.** Sur chaque transaction où un preneur vend le favori à un
  prix `p` entre 0,98 et 0,999, le poseur gagne `paiement − p` par part pour un capital de `p`. Mêmes cellules,
  même critère. Attendu : négatif (ordres servis quand le favori s'effondre).
- **H3, rebond.** Une issue vue dans la zone 0,98–0,999 avec un acheteur à 0,95 ou plus en sort vers le bas.
  Achat au prix du vendeur affiché à la première photo hors zone, une fois par marché et par issue, si l'écart
  vendeur − acheteur est d'au plus 0,05. Cellules : vendeur 0,90–0,979 ; 0,80–0,899 ; 0,50–0,799 ; chacune pour
  tous les marchés, sport, crypto, météo, autres. Rendement par dollar misé, frais du type de marché déduits ;
  taille offerte inconnue. Au moins 100 achats en découverte.
- **H4, persistance.** Achat du témoin retardé jusqu'à ce que l'issue soit restée dans la zone, avec un acheteur
  à 0,95 ou plus, pendant au moins 30 minutes (cellule a) ou 2 heures (cellule b) sans sortie.
- **H5, prix de l'acheteur.** Première photo de chaque issue pour chaque niveau du meilleur acheteur
  (0,95–0,979 ; 0,98–0,989 ; 0,990–0,994 ; 0,995–0,998) : taux de perte du favori, comparé à ce que coûte
  l'issue opposée (1 − acheteur, frais compris).
- **H6, sport par discipline et par minute.** Achats du témoin sur les matchs, par discipline (football,
  basket, tennis, hockey, baseball, football américain, e-sport, autres) et par tranche après le début :
  0–60, 60–105, 105–120, 120–135, 135–180, 180–240 minutes, au-delà.
- **H7, météo et heure locale.** Achats du témoin sur les marchés de température : avant ou après la fin du
  jour local de la ville (minuit local), et heures écoulées depuis.
- **H8, issue improbable en preneur.** À la première photo où le meilleur acheteur du favori est à 0,995 ou
  plus : achat de l'issue opposée à 1 − acheteur, frais déduits. Rendement par dollar misé.
- **H9, modèle à plusieurs critères.** Régression logistique de la perte sur les achats du témoin en
  découverte (écart, prix, tailles offertes des deux côtés, profondeur, volume, catégorie, fenêtre, durée de
  présence, heure UTC, nombre de marchés du même événement dans la zone). En validation : le cinquième des
  achats jugé le plus sûr doit avoir une borne haute du taux de perte sous son seuil d'équilibre.

## Critère pour les achats au prix affiché (H4 à H7)

Comme le 03/12 : borne haute du taux de perte (Wilson, 95 %) sous le seuil d'équilibre, au moins 150 achats.

## Ce qui est supposé

Pour H1 et H2 : que les ordres d'un nouveau poseur seraient servis comme la moyenne des ordres déjà posés
(place dans la file non mesurée) et que les transactions publiques décrivent bien le côté du preneur.
Pour H3 à H8 : qu'un achat au prix affiché est possible au moment de la photo.
