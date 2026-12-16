# BIOLAB_VISION v7.7 — Comparaison du document « Problème / Correctif » avec le logiciel
**CEG de Diabo · Rapport de mise à jour · 2 décembre 2026**

Ce rapport reprend chaque ligne du document `Problème.pdf` et indique :
- ✅ **Déjà présent** : la correction existait déjà, depuis la v7.4 ou avant.
- 🆕 **Ajouté en v7.7** : l'élément manquait et a été ajouté.
- 🔒 **Conservé plus strict** : le logiciel allait déjà plus loin que le document ; la règle stricte est gardée.
- ⏳ **Reste ouvert** : point à traiter hors du logiciel.

## 1. Sécurité
| Problème signalé | Correctif demandé | État dans BIOLAB_VISION | Statut |
|---|---|---|---|
| Clé de signature des packs écrite dans le code ; import public de pack | Clé aléatoire par école ; un pack ne crée que des comptes Professeur ; import public seulement depuis le poste | Clé aléatoire générée au premier lancement, clé propre à chaque professeur ; seuls des comptes Professeur sont créés | ✅ |
| Les packs transportaient les codes de tous les comptes | Seuls les codes des professeurs | Seuls les comptes Professeur sont transportés | ✅ |
| Pas de limite d'essais, mots de passe de 4 caractères, codes par défaut | 5 échecs = blocage ; 6 caractères minimum ; changement imposé | Blocage après 5 échecs ; **8 caractères minimum** ; aucun code par défaut (assistant Directeur) ; changement imposé à la 1re connexion | 🔒 |
| Écoute sur tout le réseau, pare-feu large | Écoute locale ; Wi-Fi par script limité au réseau privé | Écoute 127.0.0.1 par défaut ; Wi-Fi activé par le Directeur et par `4_ACTIVER_WIFI_LOCAL_POSTE_CENTRAL.bat` (profil Privé, sous-réseau local) | ✅ |
| Pas de contrôle sur PUT/DELETE, CORS ouvert, test d'origine contournable | Mêmes contrôles partout, CORS même origine, en-têtes de sécurité | Contrôle central sur toutes les méthodes ; origine vérifiée strictement ; aucun joker `*` ; en-têtes de sécurité | ✅ |
| Jeton conservé durablement dans le navigateur ; apostrophe non échappée | Jeton limité à l'onglet ; échappement | Cookie `HttpOnly` inaccessible au JavaScript (plus sûr) ; tout affichage passe par `esc()` | 🔒 |
| Un professeur pouvait changer l'année et le trimestre actifs | Réservé au Directeur et au Censeur | Réservé au Directeur et au Censeur (vérifié par les tests de droits) | ✅ |
| Sauvegardes accessibles à tout utilisateur | Directeur, Censeur, Intendant | **Réservé au Directeur seul** | 🔒 |
| Recherche d'imprimantes sur n'importe quelle adresse IP | Limitée au réseau local | Plages privées seulement (192.168.x, 10.x, 172.16–31.x) ; les réglages Windows ne s'ouvrent que depuis le poste lui-même | 🆕 |
| Droits dispersés dans le code | Table unique `core/route_policy.py`, appliquée avant chaque action, testée par profil | Table unique `core/route_policy.py` ; **toute route non déclarée est refusée** ; comparaison avec l'ancienne matrice : aucun accès perdu ni ouvert | 🆕 |
| Base vierge / remise à neuf en un clic ; base à moitié vidée en cas d'erreur | Mot EFFACER exigé par le serveur ; tout annulé en cas d'échec | Mot **EFFACER** exigé à l'écran **et** par le serveur, sur les 2 commandes ; sauvegarde avant ; effacement tout-ou-rien. **Essayé dans un vrai navigateur (Chromium)** | 🆕 |
| Contrôle de chemin des fichiers web contournable | Contrôle renforcé | Chemin résolu et comparé strictement au dossier `static` | ✅ |

## 2. Calculs et données
| Problème signalé | Correctif demandé | État dans BIOLAB_VISION | Statut |
|---|---|---|---|
| Arrondi faux (8,575 → 8,57) | Arrondi décimal exact ; rééditer les bulletins | Arrondi exact au demi supérieur, identique au serveur et à l'écran : bulletins, examens, statistiques, pourcentages, Fiche B. Vérifié sur 20 001 valeurs. ⚠️ **Rééditez les bulletins déjà imprimés** si une moyenne doit changer de 0,01 | 🆕 |
| 9 encaissements simultanés sur 12 échouaient ; même défaut après une synchronisation avec trou | Dernier numéro + 1 sous verrou | Reçus, dépenses, matricules et PV de clôture = dernier numéro + 1 sous verrou. Test : 12 encaissements simultanés → 12 réussites, 12 numéros distincts | 🆕 |
| Date invalide, montant nul, dépense négative acceptés | Montant, date, élève, désignation contrôlés | Contrôlés, avec un message en français indiquant la case à corriger | 🆕 |
| Opérations possibles dans une période clôturée | Réservé au Directeur et tracé ; pas de double annulation | Intendant refusé ; Directeur autorisé et tracé au journal ; double annulation refusée ; clôture impossible sur une période future | 🆕 |
| Réimport = doublons sans IUE ; trou dans les matricules = import en échec | Détection des doublons, matricules robustes | Doublons repérés par nom + prénom + date de naissance (base et fichier) ; matricules toujours uniques | 🆕 |
| Classes inconnues et dates illisibles traitées en silence | Signalées dans le compte rendu | Avertissements affichés dans le compte rendu d'import | 🆕 |
| Nom commençant par « = » exécuté comme formule dans Excel | Conservé comme texte | Tous les exports Excel et le CSV SMS neutralisent les formules ; les numéros `+226` restent intacts | 🆕 |

## 3. Ajouts et organisation
| Élément du document | État dans BIOLAB_VISION | Statut |
|---|---|---|
| Sauvegarde quotidienne, 14 copies | Déjà présente | ✅ |
| Copie vers la clé USB si elle est branchée | Copie automatique dans le dossier `BIOLAB_SAUVEGARDES` de la clé (à créer une fois), contrôle toutes les 10 min ; les autres clés ne sont jamais modifiées | 🆕 |
| Journal d'audit : adresse IP, ancienne puis nouvelle note | Déjà présent | ✅ |
| `server.py` réduit de 4 480 à environ 620 lignes | Non fait : grande partie du code déjà déplacée dans `core/` et `routes/`, mais le découpage complet reste à faire. Aucun effet pour l'utilisateur | ⏳ |
| 60 tests automatiques | **73 tests**, dont 16 qui reproduisent chaque problème du document ; essais navigateur sur les 4 profils | 🔒 |

## 4. Points « restés ouverts » du document
| Point | Situation dans BIOLAB_VISION |
|---|---|
| Trafic Wi-Fi non chiffré | ⏳ Toujours vrai. Utilisez un Wi-Fi WPA2 réservé au personnel ou l'option HTTPS `--tls-cert` / `--tls-key`. |
| Liste des noms affichée avant connexion | Conservé volontairement : « connexion directe par nom » est une fonction demandée depuis la v6.0. L'aide « essais » peut être masquée par le Directeur. Ce point peut être changé sur demande. |
| Photos stockées sans redimensionnement | ✅ Les photos de la webcam sont compressées à 180 × 220 et la taille des photos importées est plafonnée. |
| Base livrée avec les données et codes de démonstration | ✅ Aucune base n'est livrée. Le premier lancement ouvre l'assistant Directeur, sans code par défaut. |
| Non testé sous Windows ni dans un vrai navigateur (fenêtre EFFACER) | Fenêtre EFFACER **testée dans Chromium** : un mauvais mot ou « Annuler » n'efface rien, un appel direct sans le mot est refusé, EFFACER vide la base et garde les classes. ⏳ Essai sur un PC Windows du collège à faire avant la rentrée. |
