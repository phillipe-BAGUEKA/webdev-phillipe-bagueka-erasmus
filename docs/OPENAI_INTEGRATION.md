# Suggestion OpenAI — préparation sur branche dédiée

25 novembre 2026. Le choix du fournisseur OpenAI vient de l'étudiant. Le code,
les tests et ce guide sont préparés avec Codex. Le code public stable demeure
`b96772aabfd0b737222de3ef8fe44f2cf1c5cc44`, sans IA activée ; la branche
est publiée au SHA `af841d22f4ab8cd7e9a077dcf87c22314bc331d2`, mais n'est
pas fusionnée ni déployée. Le run CI de ce SHA est annulé : `mcp` et `spec` ont
réussi ; `test` et `coverage` ont été annulés avec « owner marked spammy ».
Leurs résultats locaux ci-dessous ne remplacent pas ces deux jobs CI. Le test
Offline de `/labs`, le relevé réseau et le
rollback du Lab 04 restent à vérifier dans `READINESS.md`.

## Exigence et choix

Le [guide du projet](https://webdev-course.tu-sofia.workers.dev/en/guides/project/)
demande un appel de modèle hors de la route HTTP, une attente bornée, un repli,
une sortie vérifiée et des tests avec faux client. Le fournisseur et le modèle
précis sont des choix du projet. Le modèle proposé est
[`gpt-6-luna`](https://developers.openai.com/api/docs/models/gpt-6-luna),
qui annonce les sorties structurées et la Responses API. Deux essais locaux
avec la clé du projet ont été rapportés plus bas : un délai dépassé et une
suggestion affichée. La latence exacte et le comportement public restent
non vérifiés.

Le service existant conserve le besoin de 1 à 1 000 caractères, le laboratoire
et la date sélectionnés, au maximum dix couples distincts poste/créneau, zéro
appel sans candidat, la validation de l'identifiant et la relecture des
disponibilités. La suggestion ne réserve rien. Une confirmation emprunte le
service de création, qui revérifie règles, conflits et quota.

La route reste protégée par la session Django et le CSRF. Elle sélectionne le
client OpenAI seulement si `LAB_BOOKING_AI_ENABLED=1` **et** `OPENAI_API_KEY` est
présente. La clé reste côté serveur. La sélection manuelle reste disponible
pour une clé absente, un quota, un refus, un délai ou une réponse invalide.

## Transport et limites

`src/integrations/openai_http.py` émet une seule requête HTTPS vers
`/v1/responses`, sans SDK ni relance implicite. Le schéma JSON contraint
`candidate_id` aux identifiants transmis ; le serveur décode encore la réponse
strictement et vérifie la sélection dans ses propres données. L'appel indique
`store=false`, `reasoning.effort=none`, 64 tokens de sortie maximum, 64 Kio de
réponse HTTP maximum et une seule réponse non diffusée en flux. Ces options
suivent la [référence Responses](https://developers.openai.com/api/reference/resources/responses/methods/create)
et les [sorties structurées](https://developers.openai.com/api/docs/guides/structured-outputs).
`store=false` ne promet pas l'absence de toute rétention ou surveillance ; voir
les [contrôles de données](https://developers.openai.com/api/docs/guides/your-data).

Le processus privé existant borne lancement, communication et nettoyage dans
une échéance monotone de cinq secondes. La route ne garde aucune transaction
pendant l'attente. Un modèle ou un réseau lent produit un repli ; cinq secondes
ne constituent pas une garantie de temps d'affichage navigateur. Aucun besoin,
réponse brute, clé ou exception fournisseur n'est journalisé. Le texte libre
peut lui-même contenir des données personnelles : l'avertissement affiché ne
garantit pas qu'il n'en contient pas.

Pour préserver le superviseur déjà testé, `OpenAIClient` réutilise actuellement
la classe `GeminiClient` comme base du processus privé. Cette dépendance de nom
réduit la lisibilité ; une extraction dans un module neutre sera utile si un
troisième fournisseur est ajouté. Elle ne sélectionne pas Gemini à l'exécution.

Le serveur compte au plus **dix tentatives de fournisseur par compte étudiant et
par heure UTC**, dans PostgreSQL, avec verrou sur le compte pour coordonner les
workers. Aucun jeton n'est dépensé sans client configuré ou sans candidat.
Un dépassement rend HTTP 429 et conserve la sélection manuelle. Ce compteur
applicatif est distinct des [limites OpenAI](https://developers.openai.com/api/docs/guides/rate-limits)
et ne remplace pas un plafond de dépense du projet OpenAI. Le budget affiché
dans le tableau de bord ne doit pas être supposé bloquant ; vérifier séparément
les réglages de dépenses avant toute démonstration publique.

## Coût indicatif avant le premier essai réel

La [fiche tarifaire de `gpt-6-luna`](https://developers.openai.com/api/docs/models/gpt-6-luna)
indique, le 25 novembre 2026, **0,10 USD par million de tokens d'entrée** et
**0,50 USD par million de tokens de sortie** en traitement Standard. Un essai
hypothétique de 2 000 tokens d'entrée et 64 tokens de sortie revient à environ
**0,000232 USD**. Ce calcul n'est ni une mesure ni un plafond : le nombre de
tokens, le tarif, l'accès à ce modèle et toute facturation effective doivent
être revérifiés immédiatement avant chaque essai. Au moment de cette estimation,
aucun appel n'avait eu lieu ; un premier essai local a ensuite expiré et son
coût éventuel reste inconnu.

## Configuration locale et Render

La racine contient un fichier `.env` ignoré par Git, préparé initialement avec
`OPENAI_API_KEY=` vide. L'étudiant y a ensuite renseigné lui-même la clé ; Codex
n'a pas lu le fichier depuis cette intervention. Ne pas le partager. Seuls les réglages locaux
`src.config.postgres` chargent cette entrée ; les réglages de production
ne lisent aucun fichier dotenv. L'environnement du processus a priorité.
Ne jamais lancer les tests avec la clé réelle ; ils injectent des valeurs
synthétiques et interdisent le réseau.

Avant un essai local, vérifier les migrations de la branche sur une base
PostgreSQL dédiée et démarrer Django avec `--settings=src.config.postgres` et
`LAB_BOOKING_AI_ENABLED=1` **uniquement dans le terminal local de l'essai**.
Le 25 novembre, le plan de migration du profil local dédié ne contenait que
`data.0004_suggestionallowance` ; `migrate data` l'a appliquée avec succès et
`showmigrations data` affiche `[X]` pour 0001 à 0004. Aucun compte,
laboratoire ou réservation n'a été copié, supprimé ou réinitialisé.
L'activation sur Render attend une étape distincte. Sur Render,
laisser `LAB_BOOKING_AI_ENABLED=0` durant la préparation. Après validation,
`OPENAI_API_KEY` sera saisie par l'étudiant dans Render → Environment, jamais
dans `.env.example`, Git, l'image Docker ou le navigateur.

Premier essai local guidé le 25 novembre : après saisie privée de la clé et
démarrage local sur PostgreSQL, l'étudiant a vu des créneaux puis a déclenché
une seule demande. L'écran a répondu « La suggestion IA a dépassé le délai.
Choisis manuellement. » et a conservé la liste manuelle. Aucune suggestion
réussie, réservation ou mesure de coût n'a été rapportée. On ne sait pas encore
si la requête est parvenue au fournisseur ni combien de tokens ont été facturés.
L'essai n'a pas été répété. Dans ce rendu local, l'avertissement nommait encore
Google : le modèle de page a été corrigé pour nommer OpenAI, et le test du rendu
a réussi (3 tests ciblés). Le serveur lancé avec `--noreload` doit être arrêté
et redémarré pour afficher cette correction. Après ce redémarrage, l'étudiant a
confirmé voir « transmis à OpenAI » dans l'avertissement local, sans nouvelle
demande de suggestion. Il a vérifié que le nombre et les états de « Mes
réservations » étaient inchangés après l'essai ; cette observation complète la
preuve de non-réservation de ce parcours, sans établir si OpenAI a reçu la
requête.
L'étudiant n'a vu aucune requête correspondante dans Analytics → Usage au moment
du premier relevé. Après quelques minutes et un nouveau chargement, l'étudiant
a confirmé que la requête apparaissait dans Usage. Cela établit son
enregistrement par le fournisseur, sans prouver que l'application a reçu une
suggestion. [OpenAI indique que les usages récents peuvent apparaître avec retard](https://help.openai.com/en/articles/10478918-reviewing-api-usage-and-costs).
Le relevé étudiant indique `gpt-6-luna`, une requête, 759 tokens d'entrée,
15 tokens de sortie et 774 au total. Aucun coût exact n'a été rapporté. Selon
les prix standard documentés au jour du contrôle, une multiplication indicative
donne environ 0,0000834 USD pour ces nombres, sans constituer une facture.
Un contrôle
local `Test-NetConnection api.openai.com -Port 443 -InformationLevel Quiet` a
retourné `True` ; il vérifie seulement la connexion TCP, sans TLS ni appel API.

Après autorisation d'un second essai local distinct, l'étudiant a observé une
suggestion réelle : `DEMO UI - Poste A`, le 30 novembre 2026 de 08:00 à 09:00
Europe/Sofia, avec le message explicite indiquant que rien n'est réservé et
qu'une confirmation serait nécessaire. Aucune confirmation n'a été rapportée.
En ouvrant ensuite « Mes réservations », l'étudiant a toutefois signalé
qu'une réservation active apparaît pour le créneau suggéré. Le panneau Réseau
avait été ouvert trop tard pour conserver ces requêtes. Le journal Django
rapporté par l'étudiant indique `POST /api/labs/1/suggestion` → 200 à 04:06:06,
puis `POST /api/bookings` → 201 à 04:07:21. Une lecture seule de la base locale
a trouvé une seule ligne active pour ce poste et ce créneau, créée à 02:07:21
UTC. La création est donc passée par la route distincte de réservation ; le
geste qui a déclenché ce POST n'est pas établi. Le code donnait immédiatement
le focus au bouton de confirmation après une suggestion, ce qui rendait une
activation clavier involontaire plausible, sans la démontrer. Une correction
ciblée déplace désormais ce focus vers le message de suggestion, tandis que
le bouton de confirmation reste accessible au clavier et nécessaire pour créer.
Le test de focus a échoué avant cette correction puis les tests ciblés ont
réussi (41 Node, 11 Python). Le contrôle JavaScript complet de la CI a ensuite
réussi avec 63 tests et 97,98 % de lignes. Il avait d'abord affiché 70,30 % :
l'écran étudiant importait `booking.mjs?v=3` et l'écran du personnel encore
`v=2`, ce qui séparait les instances mesurées ; leurs versions d'import sont
désormais alignées, sans modification de seuil. `node checks/ex2.mjs` a donné
32/32 hors sandbox Windows après une erreur d'accès à un cache pytest dans le
sandbox. Le navigateur automatique n'a pas été accessible : l'hôte Browser Use
était indisponible et le contrôle Windows exigeait une version de Node plus
récente. L'étudiant a alors ouvert le banc local `tests.browser_ai_demo` sur
PostgreSQL de test, avec une bannière de simulation et un faux client sans clé.
Après une suggestion affichée pour le Poste A du 26 novembre, « Mes
réservations » indiquait « Aucune réservation » sans clic de confirmation.
La lecture de `document.activeElement.id` après ouverture de DevTools a donné
une chaîne vide ; elle ne démontre pas le focus immédiatement après la réponse.
Le serveur isolé s'est arrêté avec « own test rows cleaned ». La réservation
de développement observée auparavant est conservée, sans annulation automatique.
Pour le contrôle suivant, le seul banc `tests.browser_ai_demo` injecte sur
`/labs` une sonde temporaire : elle copie `document.activeElement.id` dans
`window.__testAiFocusAtSuggestion` dès que le message « Suggestion IA : » est
inséré. La valeur reste consultable après l'ouverture de DevTools, qui peut
elle-même déplacer le focus. Cette sonde ne se trouve pas dans l'application
normale et n'enregistre ni besoin, ni réponse, ni secret. Son test vérifie son
injection sur la page simulée et son absence sur `/login` ; seule l'observation
Edge pourra confirmer la valeur réelle du focus et le parcours de confirmation.
Le 28 novembre, l'étudiant a relu cette valeur dans Edge après la suggestion
simulée : `ai-status`. C'est une observation du banc local, pas un résultat
OpenAI ni une preuve de l'origine du POST antérieur. L'historique avant
confirmation affichait ensuite « Aucune réservation » d'après l'étudiant :
la suggestion seule n'a pas créé de ligne dans ce parcours isolé. L'accès et
l'activation explicite du bouton ont été vérifiés séparément : après une
nouvelle suggestion simulée, Tab a placé le focus visible sur « Confirmer la
réservation » ; une pression volontaire sur Entrée a affiché la confirmation
et une réservation dans l'historique. Le banc s'est ensuite arrêté avec
« own test rows cleaned ». Ces observations ne permettent pas d'attribuer
une cause certaine au POST du premier essai réel.
Cette réussite locale ne garantit pas un délai toujours inférieur à cinq
secondes : le premier essai avait expiré. Les tokens et le coût de ce second
appel ne sont pas relevés. Render reste désactivé.

## Démonstration à préparer avec le professeur

1. Vérifier avant la séance que la migration du compteur a été appliquée sur
   la base cible, que le compte étudiant de démonstration fonctionne, qu'un
   créneau futur est libre et que la sélection manuelle reste utilisable.
2. Montrer, sans clé ni panneau de configuration à l'écran, que le besoin est
   saisi après l'avertissement et que la suggestion exige un clic distinct.
   Relever la réponse et l'historique avant toute confirmation : une suggestion
   seule ne doit créer aucune réservation.
3. Confirmer explicitement une seule réservation de démonstration, puis montrer
   son historique. En cas de réponse de mutation incertaine, consulter d'abord
   l'historique sans répéter le POST.
4. Montrer le repli manuel si le fournisseur est désactivé ou indisponible,
   sur un environnement isolé ou avec un faux client identifié comme tel.
   Ne pas présenter cette simulation comme un appel OpenAI réel.
5. Après un essai réel autorisé, relever seulement le modèle, les tokens et le
   coût dans les tableaux de bord ou statistiques sans exposer la clé, le texte
   du besoin ni les réponses brutes. Comparer le coût observé à l'estimation
   ci-dessus et conserver les limites de la preuve.

Ce déroulé est une préparation, non une observation navigateur. Aucune étape
réelle du fournisseur ou de la nouvelle branche sur Render n'est encore validée.

## Preuves et limites

Les tests hors réseau simulent réponses normales, erreurs, sorties mal formées,
quota et délai ; les tests PostgreSQL vérifient les demandes et le maintien des
réservations. Le 25 novembre, les tests ciblés OpenAI/API et concurrence ont donné
**54 réussis**. `npm test` hors du bac à sable Windows a donné
**656 tests PostgreSQL réussis**,
un test SQLite historique désélectionné dans cette passe puis **réussi séparément**,
**9 tests TP1 réussis** et **66 tests Node réussis**. Une première exécution
dans le bac à sable avait échoué sur l'accès au dossier Temp Windows, et non
sur une assertion OpenAI ; elle n'est pas présentée comme une suite réussie.

`tools/check_coverage.py --postgresql` a mesuré **411/411 lignes et 126/126
branches des services**, et **2345/2816 lignes Python globales** (83,27 %),
TP1 et nouveaux fichiers inclus. Le rapport combiné lignes et branches affiche
82,60 %. Cette mesure a précédé le dernier test de câblage des réglages locaux ;
le code de production est identique et `npm test` a été relancé avec ce test.
Aucun seuil ou inventaire de production n'a été modifié. Ces tests ne prouvent
pas le transport réel ; les deux essais locaux rapportés plus haut établissent
un délai dépassé puis une suggestion affichée. Le coût effectif et le
déploiement Render de cette branche restent non vérifiés.

La revue indépendante a relevé que le test de clé absente visait encore la
fabrique Gemini : il a été raccordé à OpenAI. Un scénario avec deux connexions
PostgreSQL en attente du même verrou utilisateur a aussi été ajouté ; exactement
une demande prend la dixième tentative. Les tests et la couverture ci-dessus
ont été relancés après ces corrections.

Après la sonde de focus du 28 novembre, `npm test` a donné **657 tests
PostgreSQL réussis**, le test SQLite historique réussi séparément, **9 tests
TP1 réussis** et **66 tests Node réussis**. La nouvelle vérification du banc
explique l'écart de 1 avec le relevé antérieur. La couverture PostgreSQL a
confirmé **411/411 lignes et 126/126 branches des services**, ainsi que
**2345/2816 lignes Python globales** (83,27 %, TP1 inclus). La couverture
JavaScript mesurée avec les fichiers de la CI : **63 tests**, **97,98 % des
lignes** et **94,72 % des branches**. `node checks/ex2.mjs` : 32/32 ;
`git diff --check` : succès. Le contrôle MCP direct sous Windows : 12/12 ;
la variante `npm` du workflow Linux a renvoyé `spawn npm ENOENT` sur Windows.
L'image n'a pas été reconstruite sur cette machine : le moteur Docker Desktop
Linux ne répondait pas (`dockerDesktopLinuxEngine` absent).
La revue indépendante a ensuite trouvé que le nouveau refus HTTP 429 de limite
horaire affichait un repli générique dans l'écran. Le test UI du code
`rate_limit` a échoué avant correction, puis réussi après l'ajout du message
explicite. La couverture JavaScript affectée a été relancée : **64 tests**,
**97,98 % des lignes** et **94,72 % des branches**. Les chiffres Python
ci-dessus précèdent seulement cette correction JavaScript et restent fondés
sur le même code Python. Le reviewer n'a relevé aucun autre défaut bloquant ;
l'héritage du superviseur historique Gemini par l'adaptateur OpenAI est une
amélioration de nommage possible, non nécessaire à cette publication.

Le contrôle officiel `node checks/ex4.mjs` exécuté sur cette branche a donné
**26/34**. Son contrôle textuel « no .env is committed » échoue en présence du
`.env` local demandé, bien que `git check-ignore` le confirme ignoré et
`git ls-files` le confirme non suivi. Les autres échecs concernent la détection
des commandes de couverture, les preuves UI manquantes et les détails du modèle
dans `READINESS.md` ; ils ne sont pas masqués par les tests de cette branche.
Le script officiel n'a pas été modifié.

## Vérification du verrou de quota sur la CI de la branche

Le run `46299816154` du commit `bcb0319` a exécuté les quatre jobs : `coverage`,
`mcp` et `spec` ont réussi ; `test` a échoué sur l'observation de deux attentes
de verrou dans `tests/test_suggestion_allowance_concurrency.py` (656 réussis,
1 échec, 1 désélectionné selon le relevé de l'étudiant). Le test interrogeait
`pg_stat_activity` à répétition depuis la transaction qui tenait le verrou
utilisateur. PostgreSQL peut conserver sa première vue des activités jusqu'à
la fin de cette transaction. Une première demande pouvait donc être vue en
attente, puis la seconde rester invisible pour l'observateur.

Le test démarre maintenant la seconde demande seulement après avoir observé
la première en attente, et appelle `pg_stat_clear_snapshot()` avant chaque
sondage. Cet ordre a reproduit l'échec avant le rafraîchissement, puis le test
a réussi après. Le service et ses verrous utilisateur n'ont pas été modifiés :
les deux appels concurrents au compteur se terminent par une seule autorisation,
un refus et un compteur final de dix. Cette preuve directe n'inclut pas une
route HTTP. Ce constat porte sur la synchronisation du test ;
la CI d'un futur commit reste à vérifier séparément par l'étudiant.

Sur le correctif local, huit exécutions indépendantes du test concurrent ont
réussi. `npm test` hors du bac à sable Windows : 657 tests PostgreSQL réussis,
1 test spécifique SQLite désélectionné dans cette passe puis réussi séparément,
9 tests TP1 réussis et 67 tests Node réussis. La première exécution de cette
suite dans le bac à sable a eu 38 erreurs de préparation et un échec
`collectstatic` dus au refus d'accès au dossier temporaire Windows ; elle ne
sert pas de preuve de réussite. Le job `coverage` du SHA `bcb0319` était vert ;
aucune ligne de production ni configuration de couverture n'a changé ici.
