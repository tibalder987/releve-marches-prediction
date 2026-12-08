# Complément aux hypothèses, figé le 08/12/2026 à 04:48 UTC

Correction d'heure : `HYPOTHESES.md` dit « vers 04:45 UTC » ; il a été poussé à 04:36:42 UTC (commit 96601d8).
L'heure du commit fait foi.

## Ce que j'avais déjà vu en écrivant ce complément

- Les résultats de H3 à H9 sur les carnets, en découverte puis en validation : aucune ne passe.
- Un aperçu du premier lot de transactions : 1 440 marchés sur 29 601, tous vus pour la première fois le
  23/11/2026, donc en découverte. Dans ce lot, H1 est négative à 0,999 (les preneurs qui achètent à 0,999 ne
  perdent presque jamais) et H2 est positive en parts totales (+0,32 %), nulle sur les 1 000 premières parts
  par marché.
- Rien de la période de validation des transactions (à partir du 01/12/2026) : elle n'était pas encore lue.

## Hypothèses ajoutées

- **H10, acheter comme les vrais acheteurs.** Sur chaque transaction où un preneur achète le favori à un prix
  de 0,996 à 0,999 : rendement du preneur par dollar engagé, frais du type de marché déduits. Cellules : 0,999 ;
  0,996–0,998 ; chacune pour tous les marchés, sport, crypto, météo, autres. Retenue si la borne basse de
  l'intervalle est au-dessus de zéro en validation. Complément descriptif : délai entre la transaction et le
  règlement, pour un rendement annualisé.
- **H2b, ordre d'achat en fin de file.** Un ordre de 100 parts posé au meilleur prix acheteur, derrière la
  taille affichée. Il n'est servi que si une transaction de vente du favori dépasse la taille du meilleur
  acheteur relevée dans les 3 minutes qui précèdent, à un prix de 0,98 ou plus. Gain : paiement − prix de
  l'acheteur. Retenue si la borne basse de l'intervalle est au-dessus de zéro en découverte puis en validation.

H1 et H2 restent jugées comme écrit dans `HYPOTHESES.md`, sur la découverte puis sur la validation.
