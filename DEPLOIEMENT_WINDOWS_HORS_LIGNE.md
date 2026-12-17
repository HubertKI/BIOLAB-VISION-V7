# Déploiement Windows hors ligne — BIOLAB_VISION

Ce document décrit la préparation d’un poste Windows sans dépendre d’Internet. Il distingue le **pack léger** du **pack autonome** afin de ne pas confondre les prérequis.

## État du dépôt de travail

Les lanceurs Windows sont présents. En revanche, le dépôt de travail ne contient pas actuellement :

- `runtime_python_win64/` (Python Windows embarqué) ;
- `vendor_win64/` (bibliothèques natives de la fenêtre WebView2) ;
- `vendor/` (dépendances Python embarquées).

Le script `tools/preparer_pack_windows.py` permet de produire une archive propre et vérifiable. Il **refuse de créer un pack autonome sans runtime Windows complet**. Un vrai test sur PC Windows reste indispensable avant la mise en service.

## 1. Préparer une archive sur le poste de développement

Ouvrez un terminal dans la racine du projet.

### Pack léger

Le pack léger nécessite Python 3.12 64 bits sur le poste Windows. Les dépendances Excel peuvent être fournies dans un dossier `vendor` contenant notamment `openpyxl` et `et_xmlfile`.

```bash
python tools/preparer_pack_windows.py --output dist --vendor "C:\chemin\vendor"
```

Si aucun dossier `vendor` n’est fourni, le script produit tout de même un pack léger, mais les dépendances Excel devront être installées hors ligne sur le poste.

### Pack autonome

Fournissez un runtime Windows 64 bits contenant `python.exe` et `pythonw.exe` :

```bash
python tools/preparer_pack_windows.py ^
  --output dist ^
  --runtime "C:\chemin\runtime_python_win64" ^
  --vendor "C:\chemin\vendor" ^
  --vendor-win64 "C:\chemin\vendor_win64" ^
  --autonome
```

- Le runtime est obligatoire pour ce mode.
- `vendor/` permet les exports Excel sans installation réseau.
- `vendor_win64/` active la fenêtre native pywebview/WebView2 lorsque ses dépendances sont compatibles avec Python 3.12 64 bits.
- Sans `vendor_win64/`, le lanceur conserve le repli Edge `--app` ou navigateur.

Le script ne télécharge rien et ne modifie pas la base de données.

## 2. Contrôles intégrés à l’archive

Chaque archive contient :

- `MANIFESTE_DEPLOIEMENT.json` : mode, composition et empreintes SHA-256 des fichiers ;
- `LISEZ_MOI_DEPLOIEMENT.txt` : instructions adaptées au mode choisi ;
- les lanceurs Windows et les fichiers applicatifs nécessaires.

À côté de l’archive, un fichier `*.zip.rapport.json` indique sa taille et son empreinte SHA-256. Le ZIP est également testé après création.

Sont exclus automatiquement :

- `data/`, les bases SQLite et les sauvegardes ;
- les sessions et fichiers `.env` ;
- `.git/`, les caches et les environnements virtuels ;
- les tests et artefacts de développement non nécessaires à l’exécution.

Une archive existante n’est remplacée qu’avec l’option explicite `--force`.

## 3. Installer sur un poste Windows

### Pack autonome

1. Faites une sauvegarde de l’installation précédente si elle existe.
2. Extrayez le ZIP dans un dossier local, par exemple `Documents\BIOLAB_VISION`.
3. Lancez `0_INSTALLER_AUTOMATIQUEMENT_SUR_CE_PC.bat`.
4. Le programme s’ouvre dans sa fenêtre Windows, ou utilise le repli Edge/navigateur si nécessaire.

### Pack léger

1. Installez Python 3.12 64 bits et cochez **Add Python to PATH**.
2. Extrayez le ZIP dans un dossier local.
3. Lancez `1_CREER_RACCOURCI_SUR_LE_BUREAU.bat`, puis `LANCER_BIOLAB_VISION.bat` si nécessaire.
4. Vérifiez que les dépendances Excel sont présentes dans `vendor/` ou dans l’installation Python hors ligne.

Ne lancez pas le programme directement depuis l’aperçu du ZIP : il faut d’abord l’extraire.

## 4. Premier lancement et mise à jour

- La base de données n’est pas fournie dans l’archive.
- Au premier lancement, créez le compte Directeur avec un mot de passe d’au moins 8 caractères.
- Les autres comptes sont créés par le Directeur ; chaque agent change son mot de passe à la première connexion.
- Avant une mise à jour, créez une sauvegarde depuis **Paramètres › Sauvegardes**.
- Le lanceur d’installation conserve la base existante prévue à cet effet, mais une sauvegarde externe reste indispensable.

## 5. Vérification avant la mise en service

Chaque pack contient désormais le dossier `tests/` et un lanceur **`VERIFIER_INSTALLATION.bat`** : double-cliquez dessus pour exécuter automatiquement les 87 tests sur une base temporaire (votre base réelle `data/ceg_diabo.db` n'est jamais ouverte par ces tests). C'est le premier réflexe à avoir après une installation ou une mise à jour.

Sur un vrai PC Windows, vérifiez ensuite au minimum :

- ouverture de la fenêtre et du repli navigateur ;
- création du Directeur et connexion d’un autre profil ;
- inscription d’un élève et saisie d’une note ;
- génération d’un bulletin et d’un reçu ;
- export Excel ;
- création d’une sauvegarde et contrôle de son intégrité ;
- restauration sur une copie de test ;
- impression ou enregistrement PDF ;
- arrêt du serveur avec `ARRETER_SERVEUR_ARRIERE_PLAN.bat`.

Le test de la fenêtre native Windows ne peut pas être validé depuis l’environnement Linux de développement.

## 6. Dépannage

- **Python introuvable** : utilisez le pack autonome ou installez Python 3.12 64 bits.
- **Export Excel impossible** : ajoutez `openpyxl` et `et_xmlfile` dans `vendor/`, puis relancez.
- **Fenêtre native indisponible** : utilisez `LANCER_DANS_LE_NAVIGATEUR_MODE_SECOURS.bat`.
- **Port déjà utilisé** : fermez l’ancienne instance avec `ARRETER_SERVEUR_ARRIERE_PLAN.bat`.
- **Après une coupure** : vérifiez les sauvegardes dans `data/backups/` et testez leur intégrité avant toute restauration.
