# BIOLAB_VISION v7.8 — Lot 1 « Pilotage » (idées 2, 4 et 11)

## Ce qui a été ajouté

| Idée | Avant (v7.7) | Maintenant (v7.8) |
|---|---|---|
| **2. Alertes pédagogiques** | Contrôle pédagogique (taux de saisie) seulement | Encart sur le tableau de bord · page **Alertes pédagogiques** · chute de **1, 2, 3 ou 4 points** (au choix) · moyenne < 8 (réglable) · absences non justifiées · professeurs en retard (taux minimal ou date limite) · **Convoquer** en un clic (billet `BIL-CEGD-…`) · liste A4 |
| **4. Courbe de progression** | Aucune | Courbe T1 → T2 → T3 de l'élève, avec la moyenne de la classe et l'écart plus faible / plus forte moyenne · détail par matière ▲ ▼ · dans la fiche Parcours · impression A4 |
| **11. Journal lisible** | Journal technique en texte libre, sans filtre par élève | Table structurée **avant → après** : notes (saisie et fichiers .biolab), vie scolaire, fiche élève, caisse · filtres élève / domaine / utilisateur / période / recherche · impression A4 · ancien journal rattaché à l'élève |

## Droits d'accès

| Écran / action | Directeur | Censeur | Intendant | Professeur |
|---|---|---|---|---|
| Alertes, convocation, courbe | ✅ | ✅ | — | — |
| Réglage des seuils | ✅ | — | — | — |
| Journal des modifications | ✅ | — | — | — |

Les 4 nouvelles routes sont déclarées dans la politique d'accès unique (`core/route_policy.py`). Le refus par défaut est conservé.

## Fichiers

- **Nouveaux :** `core/pilotage.py` (calculs, migration 7.8.0), `routes/pilotage_routes.py`, `static/js/pilotage_v78.js`, `tests/test_pilotage_v78.py`.
- **Modifiés :** `server.py` (historique avant → après à la saisie des notes, à la vie scolaire, à la fiche élève, aux paiements et annulations, à la fusion .biolab), `core/database.py` (migration 7.8.0), `core/route_policy.py`, `core/exams_parents_services.py` et `/api/reset_vierge` (l'historique est effacé avec la base), `static/index.html`.
- **Correction d'un défaut ancien :** dans la fiche Parcours, la colonne « Matières évaluées » affichait toujours 0/8 et les absences 0 h (mauvais noms de champs dans `core/spaces_services.py`).

## Vérifications

- **81 tests automatiques OK** (73 existants + 8 nouveaux : seuils 1 à 4, chute, absences, professeurs en retard, droits, progression, historique des notes / fiche / caisse / vie scolaire, pas de fausse modification « 12 » → « 12.0 »).
- Test navigateur (Chromium) : encart du tableau de bord, page Alertes, réglage des seuils, convocation imprimée, courbe, fiche Parcours, journal filtré et impression. **Aucune erreur JavaScript.**
- Formules des bulletins, moyennes, rangs et documents officiels : **inchangés** (les alertes réutilisent le calcul des bulletins).

## Ajouts du 02/12/2026 (à votre demande)

- **Bouton 👁 « Afficher / Masquer le mot de passe »** sur **tous** les champs de mot de passe : connexion, code professeur, premier lancement, changement de mot de passe, création et modification des comptes, phrase secrète de la clé USB. Le curseur reste dans le champ. Par sécurité, le mot de passe **se remasque tout seul** au bout de 30 secondes, à la connexion et quand on quitte la fenêtre. L'œil intégré d'Edge est remplacé par celui-ci pour ne pas avoir deux boutons.
- **Messages d'erreur 100 % en français :**
  - **navigateur :** « Failed to fetch » devient « Connexion au logiciel impossible : le serveur BIOLAB_VISION ne répond pas… ». Les réponses illisibles et les erreurs techniques d'affichage ont aussi leur message français.
  - **serveur :** les messages techniques de Python et de SQLite sont traduits (nombre ou date non valide, doublon, champ obligatoire manquant, base occupée, disque plein, fichier ouvert dans Excel…). Le détail technique d'origine reste dans le journal du serveur pour le dépannage.
  - Les messages déjà en français ne changent pas.
- **Saisie bloquée au clavier :** le redémarrage du logiciel a réglé le problème. Le message « Failed to fetch » qui l'accompagnait montrait que la page ne joignait plus le serveur local. Ce cas affiche désormais une explication claire en français.
- **Tests :** **87 tests OK** (6 nouveaux sur les messages français et le bouton 👁).

## Lots suivants (après votre validation)

1. **Sûreté :** 10 (bandeau « dernière sauvegarde il y a N jours ») et 12 (base de formation séparée).
2. **Familles :** 7 (relances priorisées), 6 (reçu en image), 3 (palmarès de cérémonie).
3. **Compléments :** 1 (tous les bulletins du collège en un fichier), 8 (moyenne en direct à la saisie), 9 (résumé visuel avant import).
4. **Idée 5 :** scan QR au téléphone (HTTPS sur le PC central).
