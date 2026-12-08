# Correction du classement, 08/12/2026

La règle figée (`REGLE_TEST.md`, commit 7ff393d, 06:14 UTC) ne change pas. Ce qui change, c'est un défaut du script
qui l'appliquait.

## Le défaut

Dans `recherche_histo.py` (commit 4cc2838, 06:18 UTC), un marché portant une heure de début (`gameStartTime`) était
classé « sport » avant toute autre vérification. Or l'API officielle donne aussi une heure de début à des marchés qui
ne sont pas du sport : températures (23 299 marchés), publications d'Elon Musk, cours de bourse, parts de sièges
(6 627), et quelques marchés crypto (102). Ces marchés entraient donc dans R1, « marché de sport », contrairement au
texte de la règle. Le motif « up or down » classait aussi en crypto des marchés boursiers « Up or Down », que la règle
range dans les « autres marchés » (R2).

## Comment il a été vu

Lecture intermédiaire du 08/12/2026 vers 07:17 UTC, sur les 13 341 premiers marchés lus (tirés au hasard) : 15 des
22 pertes comptées en R1 portaient sur des marchés de température.

## Correction

Le classement se fait désormais sur le contenu du marché, dans cet ordre : type de frais « sports », puis météo, puis
crypto (mots du domaine, sans « up or down »), puis indices sportifs (type de marché sportif, préfixe de ligue,
intitulé de match), sinon « autres ». L'heure de début ne sert plus qu'à placer le seuil des trois heures, pour les
seuls marchés de sport. Le classement est recalculé à la lecture, pour tous les marchés déjà listés.

Rien d'autre n'est modifié : mêmes prix, même délai, même mise, mêmes frais, même critère. Aucun marché de sport n'est
retiré, y compris ceux dont l'issue se joue sur plusieurs jours (golf, cricket) : la règle ne les exclut pas.
Le résultat de la version fautive sera aussi donné, pour comparaison.
