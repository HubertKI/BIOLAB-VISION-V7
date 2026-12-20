# BIOLAB_VISION 7.0 NEBULA — v7.8 « Pilotage » + v7.7 « Correctifs d'audit » + v7.6 « Fenêtre Windows native » + v7.5 « Les Petits Plus » (socle sécurité v7.4 Hardened) — CEG DE DIABO
**Ministère de l'Enseignement Secondaire et de la Formation Professionnelle et Technique (MESFPT)**  
**Région de l'Est · Direction Provinciale du Gourma · Burkina Faso**

Logiciel **100 % local et hors-ligne (6e à la Terminale)** modernisé sous le design system **`BIOLAB NEBULA 7.0`** (*Moderniser sans casser, enrichir sans compliquer, animer sans ralentir*), avec **Synchronisation Travail à Domicile ↔ Poste Central Collège en 3 étapes** et **Pack Windows 64-bit 100 % Autonome (Python 3.12.8 embarqué — Zéro prérequis)**.

---

## 0 quater. Nouveautés v7.8 — Lot 1 « Pilotage »

| Nouveauté | Où la trouver | Qui |
|---|---|---|
| **Alertes pédagogiques** : élèves dont la moyenne **chute de 1, 2, 3 ou 4 points** (seuil au choix) d'un trimestre à l'autre, moyenne trimestrielle **inférieure à 8** (réglable), **heures d'absence non justifiée** au-delà du seuil ; **professeurs en retard de saisie** (pourcentage minimal ou **date limite** de saisie). | Encart rouge en haut du **Tableau de bord** + menu **01 · Pilotage › Alertes pédagogiques** | Directeur, Censeur (réglage des seuils : Directeur) |
| **Convoquer en un clic** : le motif est prérempli, la convocation est numérotée `BIL-CEGD-…`, enregistrée dans les billets de vie scolaire et prête à imprimer. Liste A4 imprimable des élèves à convoquer. | Bouton **🎫 Convoquer** de la page Alertes | Directeur, Censeur |
| **Courbe de progression** de l'élève : moyenne T1 → T2 → T3, comparée à la moyenne de la classe et à l'écart plus faible / plus forte moyenne, détail par matière avec flèches ▲ ▼. Imprimable en A4. | Fiche **📜 Parcours** de l'élève et bouton **📈** de la page Alertes | Directeur, Censeur |
| **Journal des modifications lisible** : « qui a modifié quoi, quand », **avant → après**, pour les **notes** (saisie et fichiers .biolab reçus), la **vie scolaire**, la **fiche élève** et la **caisse** (encaissement, annulation). Filtres : élève, domaine, utilisateur, période, recherche libre. Imprimable en A4. | Menu **06 · Système › Journal des modifications**, ou bouton **🕵️ Historique des modifications** de la fiche Parcours | Directeur |

**Aussi en v7.8 :** bouton **👁 Afficher / Masquer le mot de passe** sur tous les champs de mot de passe (remasquage automatique au bout de 30 s) et **messages d'erreur toujours en français**, y compris quand le serveur ne répond pas.

Les alertes utilisent **exactement la même formule que les bulletins** (aucun second calcul). L'historique ne note que les vraies différences (« 12 » → « 12,0 » n'est pas une modification). Les modifications faites avant la v7.8 restent consultables dans la partie « Ancien journal » de l'écran. La **base vierge** et le **passage à la base de production** effacent aussi cet historique.

---

## 0 ter. Correctifs v7.7 — Application du document d'audit « Problème / Correctif »
Chaque point du document a été comparé au logiciel. Les points déjà corrigés depuis la v7.4 sont conservés. Quand le logiciel était déjà plus strict que le document, la règle la plus stricte est gardée : mots de passe d'au moins 8 caractères, sauvegardes réservées au Directeur.

| Domaine | Ce qui change pour l'utilisateur |
|---|---|
| **Caisse : contrôles de saisie** | Montant entier, positif et ≤ 100 000 000 FCFA ; date réelle (refus du 31/02 ou d'une date future) ; élève existant ; désignation de dépense obligatoire. Un reçu déjà annulé ne peut pas être annulé une seconde fois. |
| **Numérotation sans doublon** | Reçus (`REC-AAAA-NNNN`), pièces de dépense (`DEP-AAAA-NNN`), matricules (`CEGD-AAAA-NNNN`) et PV de clôture (`PV-CAISSE-AAAA-NNNN`) prennent **le dernier numéro + 1**, sous verrou. Plus de doublon quand plusieurs postes encaissent en même temps ou après une synchronisation. |
| **Période clôturée** | Une fois la caisse arrêtée pour une période, l'Intendant ne peut plus y saisir, modifier ou annuler d'opération (refus 403). Le Directeur le peut, et chaque opération est tracée au journal (`OPERATION_PERIODE_CLOTUREE`). La fin d'une période de clôture ne peut pas être dans le futur. |
| **Synchronisation .biolab** | La fusion se fait sous verrou ; un reçu annulé n'est jamais réactivé par un fichier plus ancien. |
| **Arrondis** | Arrondi scolaire exact au demi supérieur, partout : bulletins, examens, statistiques, Fiche B, pourcentages, écrans (exemple : 8,575 → **8,58** ; avant : 8,57). ⚠️ Une moyenne déjà imprimée peut différer de 0,01 : réimprimez les bulletins concernés si nécessaire. |
| **Import des élèves** | Doublons détectés **même sans IUE** (nom + prénom + date de naissance), dans la base comme à l'intérieur du fichier. Matricules uniques. Le compte rendu affiche des **avertissements** : classe inconnue ou absente, date de naissance illisible. |
| **Exports Excel / CSV** | Un contenu commençant par `=`, `+`, `-` ou `@` est enregistré comme du texte. Aucune formule ne s'exécute à l'ouverture. Les numéros `+226…` restent intacts. |
| **Effacement des données** | « Vider les données » et « Basculer en base vierge » exigent de **taper le mot EFFACER**. Une sauvegarde est faite avant. L'effacement est **tout ou rien** : en cas d'incident, rien n'est effacé. |
| **Imprimantes** | La recherche réseau est limitée au réseau local privé (192.168.x.x, 10.x.x.x, 172.16–31.x.x). L'ouverture des réglages d'imprimante Windows n'est possible que depuis le poste central lui-même. |
| **Droits d'accès** | Une seule table des droits (`core/route_policy.py`). **Toute adresse non déclarée est refusée par défaut.** |
| **Copie automatique sur clé USB** | Créez une fois un dossier **`BIOLAB_SAUVEGARDES`** à la racine de la clé dédiée. Tant qu'elle est branchée, la sauvegarde quotidienne y est recopiée (14 copies conservées). Les autres clés ne sont jamais modifiées. |

**Points signalés par le document, qui restent à traiter hors du logiciel :**
- **Wi-Fi :** les échanges ne sont pas chiffrés sur le Wi-Fi. Utilisez un réseau Wi-Fi protégé (WPA2) réservé au personnel, ou l'option HTTPS `--tls-cert` / `--tls-key`.
- **Windows :** le logiciel doit encore être essayé sur un vrai PC Windows du collège avant la mise en service.
- **`server.py` :** le découpage de ce gros fichier est prévu, sans effet pour l'utilisateur.

---

## 0 bis. Nouveauté v7.6 — Le logiciel s'ouvre dans sa propre fenêtre Windows (sans navigateur)
- **Double-clic sur l'icône du Bureau** : le moteur démarre en silence et la fenêtre **« BIOLAB_VISION – CEG de Diabo »** s'ouvre en plein écran. Elle n'a ni barre d'adresse ni onglets et a sa propre icône dans la barre des tâches.
- **Fermer la fenêtre (✕) arrête proprement le logiciel.** Le script `ARRETER_SERVEUR_ARRIERE_PLAN.bat` n'est plus nécessaire en usage normal.
- **Moteur utilisé :** Microsoft Edge **WebView2**, déjà présent dans Windows 10/11. Les bibliothèques hors-ligne (≈ 4 Mo) sont fournies dans `vendor_win64\` (pack AUTONOME).
- **Impression A4 :** les boutons « Imprimer » ouvrent l'aperçu d'impression d'Edge. « Enregistrer au format PDF » reste disponible.
- **Téléchargements :** les exports Excel, les fichiers `.biolab`, les sauvegardes et les CSV SMS ouvrent la fenêtre Windows « Enregistrer le fichier » pour choisir le dossier.
- **Repli automatique :** si WebView2 manque ou si la fenêtre ne peut pas s'ouvrir, le logiciel s'ouvre dans **Microsoft Edge en mode application** (fenêtre sans barre d'adresse), à défaut dans le navigateur par défaut. Dans ces deux cas, le moteur reste actif en arrière-plan : pour l'arrêter, utilisez `ARRETER_SERVEUR_ARRIERE_PLAN.bat`.
- **Mode de secours :** `LANCER_DANS_LE_NAVIGATEUR_MODE_SECOURS.bat` force l'ouverture dans le navigateur. C'est l'option `--navigateur`.
- **Poste central (réseau local activé) :** à la fermeture, une question s'affiche :
  - **OUI** arrête tout ; les collègues sont déconnectés.
  - **NON** ferme seulement la fenêtre ; le serveur reste actif pour les autres postes.
  - **ANNULER** revient au logiciel.
- **Postes clients :** ils continuent d'utiliser leur navigateur vers `http://IP_DU_POSTE_CENTRAL:8088`. Rien ne change pour eux.
- **Logiciel déjà ouvert :** un second double-clic rouvre simplement une fenêtre ; aucun second serveur n'est lancé.
- **Pack Léger :** la fenêtre native nécessite `pip install pywebview`. Sans cela, le logiciel bascule automatiquement sur Edge en mode application.

---

## 0. Nouveautés v7.5 — « Les Petits Plus »
| # | Fonction | Où la trouver |
|---|---|---|
| 1 | **Libellés mémorisés** : les objets de versement, désignations de dépenses, bénéficiaires, motifs (absences d'enseignants, billets, sorties d'élèves), établissements d'origine et salles sont proposés automatiquement (liste déroulante + boutons « ⭐ Libellés fréquents »). Les plus utilisés apparaissent en premier ; on peut en épingler ou en supprimer. | Toutes les saisies concernées · gestion : *Paramètres › 8. Centre d'édition sécurisée* |
| 2 | **Fiche élève enrichie** : champ facultatif *Établissement d'origine* (inscription et fiche de parcours, imprimé sur la Fiche de Parcours A4) + **chronologie complète** du dossier (inscription, reçus, vie scolaire, billets, examens, documents, journal). | *Élèves › 📜 Parcours* |
| 3 | **Mode d'édition verrouillable** : le Directeur modifie les noms de classes (ex. « 6e A » → « 6e »), les frais, les coefficients, la formule annuelle, l'en-tête officiel et les créneaux, puis clique **Valider & verrouiller**. Les valeurs deviennent non modifiables dans les écrans courants (refus « 🔒 423 »). Pour les changer : **Rouvrir l'édition** (mot de passe Directeur + motif, fenêtre de 20 min, tracé au journal). | *Paramètres › 8. Centre d'édition sécurisée* |
| 4 | **Classes attribuées dès l'identification** d'un nouveau professeur (cases à cocher par matière + volume horaire), réaffectation possible à tout moment avec **historique** des ajouts / retraits. | *Enseignants › 1. Identification* et *2. Répartition / Réaffectation* |
| 5 | **Créneaux officiels** : 07h00–07h55, 07h55–08h55, 08h55–09h55, récréation 09h55–10h10, 10h10–11h05, 11h05–12h00, 15h00–16h00, 16h00–17h00, 17h00–18h00 ; séances de 1 à 3 créneaux consécutifs ; grille horaire avec récréation ; détection des chevauchements réels. | *Enseignants › 3. Emplois du temps* (réglage : Centre d'édition) |
| 6 | **Suivi des enseignants** (absences avec motif J/NJ, retards, contrôles du cahier de textes → taux d'assiduité, de ponctualité et de remplissage) et **Fiche B officielle** reproduite **à l'identique** du modèle du Ministère de la Fonction publique (même format sur 2 pages, mêmes textes, cadres, soulignements et notes de bas de page, sans aucun ajout). Seule la devise est « La Patrie ou la Mort, Nous Vaincrons ». Les cases connues sont pré-remplies ; **toutes les cases, y compris les vides, se complètent directement dans l'aperçu A4** (bouton « 💾 Enregistrer les cases complétées »). Une case laissée vide garde les pointillés du modèle et s'imprime vierge. | *Enseignants › 4. Suivi & Notation annuelle* |
| 7 | **Actes administratifs** reproduisant les modèles fournis (formules, gras, cadre du titre, ampliations mot pour mot : « Préfecture », « DPESFPT », « Intéressé », « Chrono/Archives ») : Certificat administratif (indemnités Logement, Technicité, Astreinte, Spécifique Harmonisée – P/C), Certificat de non logement, de prise de service et de cessation de service. Les cases (n° de note de service, dates, signataires…) se complètent dans l'aperçu, puis **Valider, numéroter & archiver** (`N°2026-001/MESFPT/RGLM/DRESFPT/DPESFPT-GRM/CDBO`). L'en-tête des actes se règle dans le Centre d'édition. | *Enseignants › 5. Actes administratifs* |
| 8 | **À propos / Concepteur** : KI DIE LAWALIA HUBERT (PCLC-SVT), genèse du projet, assistance (77 46 30 35 / 73 06 35 58 · hubertlawaliaki@gmail.com). | *Paramètres › 9. À propos / Concepteur* |

**À faire une fois après la mise à jour :** *Paramètres › 8. Centre d'édition sécurisée › Signataires* (nom et grade du Directeur, Intendant, matricule et grade pour la Fiche B), puis compléter le *Dossier administratif* de chaque agent (emploi, catégorie, échelle, classe, échelon, note de service, date de prise de service).

### Mise à jour v7.4 → v7.5
- Vos données sont **conservées**. La migration `7.5.0` ajoute uniquement de nouvelles tables (aucune table historique n'est modifiée).
- Tous les paramètres critiques démarrent à l'état **🟢 Ouvert** : vérifiez-les, puis validez-les.
- Les anciens créneaux d'emploi du temps restent affichés (ligne « Autres horaires » s'ils ne correspondent à aucun créneau officiel).

---

## 1. Installation & Lancement sur un PC Windows sans aucune connexion Internet

### Option A — Pack 100 % Autonome (`BIOLAB_VISION_v7_0_NEBULA_AUTONOME_Windows64.zip` — Recommandé)
1. Faites un clic droit sur le fichier `.zip` → **Extraire tout...**.
2. Double-cliquez sur **`0_INSTALLER_AUTOMATIQUEMENT_SUR_CE_PC.bat`** :
   - aucune installation de Python n'est requise (`runtime_python_win64\` est déjà intégré) ;
   - si une base scolaire existe déjà sur l'ordinateur, vos données sont intégralement conservées ;
   - **mise à jour guidée avec retour en arrière automatique** : avant d'installer la nouvelle version par-dessus une installation existante, l'installateur sauvegarde d'abord tout le dossier actuel, puis vérifie que la nouvelle version démarre correctement. En cas de problème détecté, il **restaure automatiquement la version précédente** (celle qui fonctionnait), sans aucune perte de données ni intervention manuelle ;
   - le raccourci **« BIOLAB_VISION 7.0 - CEG de Diabo »** est créé sur le Bureau et le logiciel s'ouvre immédiatement dans sa **propre fenêtre Windows** (v7.6). Fermez la fenêtre pour quitter.

### Option B — Pack Léger (`BIOLAB_VISION_v7_0_NEBULA_Windows.zip`)
1. Extrayez l'archive sur un poste disposant de Python 3 (bibliothèque `openpyxl` déjà incluse dans `vendor/`).
2. Double-cliquez sur **`1_CREER_RACCOURCI_SUR_LE_BUREAU.bat`** puis sur **`LANCER_BIOLAB_VISION.bat`**.

> **Préparer un pack à jour :** consultez `DEPLOIEMENT_WINDOWS_HORS_LIGNE.md` et utilisez `PREPARER_PACK_WINDOWS.bat` ou `tools/preparer_pack_windows.py`. Le dépôt de travail ne contient pas le runtime Windows embarqué ; le script refuse de créer un pack autonome tant que ce runtime n’est pas fourni.
>
> **Guide utilisateur hors ligne :** ouvrez `GUIDE_UTILISATEUR_BIOLAB_VISION.html` dans un navigateur (version imprimable) ou `GUIDE_UTILISATEUR_BIOLAB_VISION.md` dans un éditeur de texte.
>
> **S'entraîner sans risque :** double-cliquez sur **`LANCER_MODE_FORMATION.bat`** pour ouvrir une base de démonstration totalement séparée (dossier `data_formation`, port 8098). Un bandeau orange « MODE FORMATION » reste affiché en permanence ; vos vraies données (`data/`) ne sont jamais lues ni modifiées.

---

## 2. Premier lancement sécurisé (v7.4 Hardened) — AUCUN mot de passe par défaut
1. Au tout premier démarrage, la base est **vierge** (8 classes et coefficients officiels du CEG de Diabo, sans élève ni compte).
2. L'**Assistant de Premier Lancement** s'affiche (uniquement sur le poste maître, `127.0.0.1`) : le Directeur choisit son identifiant et un **mot de passe d'au moins 8 caractères**. Option : charger le jeu d'essai de démonstration (les comptes d'essai restent alors **sans mot de passe** tant que le Directeur ne leur en attribue pas).
3. Le Directeur crée ensuite le **Censeur** et l'**Intendant** (*Paramètres › Utilisateurs*) et attribue à chaque professeur un **code provisoire** (*Enseignants*). Laisser le champ vide génère un code aléatoire `Prof-XXXXXX` à remettre en main propre.
4. À sa première connexion, chaque agent doit **obligatoirement changer son mot de passe** (8 caractères minimum).

### Mise à jour d'un poste déjà équipé (v7.3 → v7.4)
- Vos données sont **conservées**. Les packs ne contiennent plus aucune base : chaque installation neuve crée la sienne, avec sa propre clé secrète.
- Au premier démarrage, tout compte qui utilise encore un ancien code d'essai (`1234`, `2026`, `3030`, codes professeurs…) est **obligé de changer de mot de passe**.
- Les anciens fichiers `.biolab` v7.3 (clé commune) sont **refusés**. Régénérez un Pack École par professeur depuis le poste central.

### Règles de sécurité actives
- **Verrouillage 5 minutes** après 5 échecs de connexion (par compte et par poste).
- Session dans un **cookie HttpOnly `ceg_session`** (jamais dans le navigateur), expiration après inactivité, déconnexion à distance des appareils.
- Aucun identifiant n'est affiché sur l'écran de connexion. L'aide « ❓ Aide connexion » ne donne que des consignes générales et le Directeur peut la masquer.
- **4 profils strictement séparés** : Directeur (accès total), Censeur (pédagogie et scolarité, sans caisse), Intendant (caisse, sans notes), Professeur (uniquement ses classes et matières).
- **Journal d'audit** avec l'adresse IP et les valeurs « ancienne → nouvelle » de chaque note, plus une **alerte Directeur** si des notes sont modifiées après un déverrouillage de trimestre.

### Réseau local (Wi-Fi du collège)
- Par défaut, le serveur n'écoute **que sur ce PC** (`127.0.0.1`).
- Pour la salle des professeurs :
  1. activez le réseau local dans *Paramètres › Sécurité*, puis redémarrez le logiciel ;
  2. sur le poste central, exécutez **`4_ACTIVER_WIFI_LOCAL_POSTE_CENTRAL.bat`** en administrateur. La règle de pare-feu est limitée au profil **Privé** et au **sous-réseau local**.
- HTTPS facultatif : `server.py --tls-cert cert.pem --tls-key key.pem`.

### Fichiers `.biolab` (travail à domicile)
- **Un Pack École par professeur** (*Synchronisation › Pack École* puis choix de l'enseignant). Il ne contient **aucun mot de passe** et ne permet de signer **que les notes de ce professeur**, dans ses propres classes. Sur son PC personnel, le professeur active son compte en choisissant lui-même son mot de passe.
- Chaque établissement possède sa **clé secrète aléatoire** : un fichier signé par un autre collège ou modifié est refusé.

### Sauvegardes
- **Sauvegarde automatique quotidienne** (`data/backups/Auto_Quotidienne_AAAA-MM-JJ.db`), conservée **14 jours**.
- **v7.7 : copie automatique sur clé USB** dans le dossier `BIOLAB_SAUVEGARDES` de la clé (à créer une fois). Seule une clé qui contient ce dossier est utilisée.
- **Chiffrement automatique (phrase fixe)** : depuis *Paramètres › Sauvegardes*, le Directeur définit une fois une phrase secrète (≥ 8 caractères). À partir de là, la sauvegarde quotidienne, sa copie USB et toute sauvegarde locale (manuelle, avant clôture d'année, avant remise à neuf, secours avant restauration) sont automatiquement chiffrées (`.biolab_enc`), sans ressaisie. Vérification, consultation et restauration fonctionnent normalement avec cette phrase mémorisée. **Portée réelle :** cela protège une clé USB ou un fichier perdu/volé, pas un poste déjà compromis (où la base est de toute façon accessible). « Désactiver » arrête de chiffrer les *prochaines* sauvegardes mais conserve la phrase, pour que les sauvegardes déjà chiffrées restent lisibles.
- **Sauvegarde chiffrée sur clé USB** :
  - en double-cliquant sur **`3_SAUVEGARDER_SUR_CLE_USB.bat`** (ou `python server.py --sauvegarde-usb E:\`) ;
  - ou depuis *Paramètres › Sauvegardes › 🔒 Sauvegarde chiffrée*.
  
  Une **phrase secrète** d'au moins 8 caractères est demandée. Sans elle, le fichier `.biolab_enc` est illisible : le contenu est chiffré et son intégrité est vérifiée par HMAC-SHA256.
- **Restauration** : double-cliquez sur **`5_RESTAURER_SAUVEGARDE_CHIFFREE_USB.bat`** (ou `python server.py --restaurer-usb E:\fichier.biolab_enc`). Le fichier déchiffré et vérifié est déposé dans `data/backups/`. Le Directeur le restaure ensuite via *Paramètres › Sauvegardes › Restaurer*, et une archive de la base actuelle est créée automatiquement avant l'opération.

### Saisie des notes
- **Flèches ← → ↑ ↓ et Entrée** pour se déplacer dans la grille.
- **Brouillon hors-ligne automatique** sur le poste : en cas de coupure, la saisie est proposée à la restauration.
- **Tableau de complétude par professeur** dans *Pédagogie › Contrôle*.
- **Impression en lot** de tous les bulletins d'une classe (bouton « Imprimer TOUS les Bulletins »), avec saut de page A4. Choisissez « Enregistrer au format PDF » dans la fenêtre d'impression pour obtenir un PDF.

### Options de démarrage (avancé)
| Option | Effet |
|---|---|
| `--port 8088` | Port d'écoute |
| `--bind 0.0.0.0` | Écoute réseau explicite (sinon `127.0.0.1`, ou réseau local si activé par le Directeur) |
| `--tls-cert` / `--tls-key` | HTTPS (TLS 1.2 minimum) |
| `--demo` | Base de démonstration (formation uniquement : mots de passe d'essai à changer obligatoirement) |
| `--formation` | Affiche un bandeau orange permanent « MODE FORMATION ». À combiner avec `BIOLAB_DATA_DIR` pointant vers un dossier séparé (voir `LANCER_MODE_FORMATION.bat`) pour une base totalement isolée des vraies données |
| `--sauvegarde-usb <dossier>` | Sauvegarde chiffrée puis arrêt (ne démarre pas le serveur) |
| `--restaurer-usb <fichier>` | Déchiffre et vérifie une sauvegarde `.biolab_enc` dans `data/backups/` (ne démarre pas le serveur) |
| `--navigateur` | v7.6 : ouvre l'interface dans le navigateur au lieu de la fenêtre Windows native |
| `--no-browser` / `--no-window` (ou `NO_BROWSER=1`) | Mode serveur pur : n'ouvre aucune interface |

### Tests automatisés
`python -m unittest discover -s tests -v` couvre 87 tests sur une base temporaire (la base réelle n'est jamais touchée) :
- la formule officielle et les bulletins ;
- la clôture de caisse ;
- la sécurité des `.biolab` ;
- les contrôles d'accès HTTP ;
- les Petits Plus v7.5 (libellés, verrous d'édition, affectations, créneaux, suivi, Fiche B, actes, À propos) ;
- la fenêtre Windows v7.6 : choix du moyen d'affichage, chaîne de repli, arrêt du serveur à la fermeture, poste central, bibliothèques `vendor_win64`.
- les correctifs d'audit v7.7 (16 tests) : arrondi exact, 12 encaissements simultanés, numérotation après synchronisation, contrôles de caisse, période clôturée, double annulation, import, formules Excel, mot EFFACER et effacement tout-ou-rien, imprimantes, table des droits, copie USB.

---

## 3. Récapitulatif des capacités BIOLAB NEBULA 7.0 (v7.5)
- **Navigation latérale repliable en 6 Espaces** (`01 · Pilotage` → `06 · Système`) + filtre rapide + accès récents.
- **Mode Hybride Haute Lisibilité (`☀️ Tableaux Clairs` / `🌙 100 % Sombre`)** + impressions A4 blanches officielles.
- **🔔 Centre de Notifications Intelligent** & **🔍 Recherche Globale Multi-Entités** respectant le RBAC.
- **📷 Photos d'identité hors-ligne (fichier ou webcam)** sur les dossiers élèves et les planches de **Cartes d'identité scolaires QR**.
- **📜 Historique individuel du parcours scolaire** (T1, T2, T3, moyenne annuelle et archives).
- **🛡️ Assistant de Contrôle Pédagogique**, **📊 Statistiques par matière (Filles/Garçons/Total)** et **🏅 PV du Conseil de classe, Attestations de Tableau d'Honneur & Palmarès annuel**.
- **🔒 Clôtures financières périodiques (`PV-CAISSE-YYYY-XXXX`)** & **🗄️ Registre officiel d'archives documentaires (`DOC-CEGD-YYYY-XXXX`)**.
- **🔄 Assistant de Fusion `.biolab` en 3 Étapes** + vérification d'intégrité SQLite (`PRAGMA integrity_check` + `SHA-256`).
