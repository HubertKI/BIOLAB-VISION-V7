# BIOLAB_VISION — Guide utilisateur

## 1. À quoi sert le logiciel ?

BIOLAB_VISION est un logiciel local de gestion d’établissement scolaire ou de formation. Il fonctionne sans connexion Internet et regroupe :

- les élèves et les inscriptions ;
- les classes, séries et coefficients ;
- les enseignants et les emplois du temps ;
- les notes, bulletins et contrôles pédagogiques ;
- l’assiduité et la vie scolaire ;
- la caisse et la trésorerie ;
- les documents officiels et leurs archives ;
- la synchronisation entre postes ;
- les comptes, la sécurité et les sauvegardes.

Les données sont enregistrées sur le poste local. Une sauvegarde externe régulière reste indispensable.

## 2. Ouvrir le logiciel

### Avec le pack léger Windows

1. Installez Python 3.12 64 bits si ce n’est pas déjà fait.
2. Extrayez l’archive dans un dossier local.
3. Lancez `1_CREER_RACCOURCI_SUR_LE_BUREAU.bat` ou `LANCER_BIOLAB_VISION.bat`.
4. Le logiciel s’ouvre dans sa fenêtre Windows ou dans le navigateur de secours.

### Avec un pack autonome

Lorsque le runtime Windows est fourni, lancez `0_INSTALLER_AUTOMATIQUEMENT_SUR_CE_PC.bat`. Python n’est alors pas nécessaire.

Ne lancez pas le programme directement depuis l’aperçu d’un ZIP : extrayez d’abord l’archive.

## 3. Première ouverture

1. L’assistant de premier lancement demande de créer le compte **Directeur**.
2. Choisissez un identifiant et un mot de passe d’au moins **8 caractères**.
3. Le Directeur crée ensuite les autres comptes dans **Paramètres › Comptes**.
4. Chaque utilisateur doit changer son mot de passe à sa première connexion.

Aucun mot de passe personnel ne doit être partagé dans un document, un message ou une capture d’écran.

## 4. Les profils et leurs accès

| Profil | Accès principal |
|---|---|
| **Directeur** | Administration complète, pédagogie, finances, documents et sauvegardes |
| **Censeur** | Scolarité, classes, enseignants, notes, assiduité et documents pédagogiques |
| **Intendant** | Caisse, paiements, dépenses et situation financière des élèves |
| **Professeur** | Ses classes et matières attribuées, saisie des notes et son emploi du temps |

Un profil ne peut pas ouvrir les rubriques qui ne lui sont pas autorisées. Les comptes peuvent être désactivés sans effacer l’historique.

## 5. Se repérer dans l’interface

- **Menu latéral** : les six espaces de travail.
- **Recherche du menu** : filtre les rubriques disponibles pour votre profil.
- **Recherche globale** : recherche un élève, une classe, une matière, un reçu ou un document autorisé.
- **Année et trimestre** : sélection de la période de travail.
- **Tableaux clairs / 100 % sombre** : change le contraste de l’interface.
- **Bouton Actions sur petit écran** : regroupe les actions secondaires.
- **Onglets** : utilisez les flèches du clavier, Début et Fin pour vous déplacer.

Sur téléphone ou tablette, le menu devient un tiroir et les tableaux importants sont présentés sous forme de cartes lorsque cela facilite la lecture.

## 6. Organiser la rentrée

### 6.1 Vérifier les classes

Ouvrez **Scolarité › Classes, Séries & Coefficients**.

L’onglet **Classes** permet de :

- créer une classe ;
- vérifier la série, la salle et l’effectif ;
- identifier le professeur principal ;
- ouvrir la liste ou la fiche de la classe.

L’onglet **Matières & coefficients** permet de :

- choisir la classe à configurer ;
- ajouter ou mettre à jour une discipline ;
- définir son coefficient ;
- affecter l’enseignant titulaire ;
- retirer une discipline si nécessaire.

Les coefficients validés peuvent être verrouillés. Pour les modifier, utilisez le **Centre d’édition sécurisée** selon les règles de votre établissement.

### 6.2 Identifier les enseignants

Ouvrez **Scolarité › Enseignants, Codes & EDT**.

- **Identification** : coordonnées, matières, classes et actions du compte.
- **Répartition** : classes tenues et volumes horaires.
- **Emplois du temps** : ajout de séances avec contrôle des pauses et des chevauchements.
- **Suivi & Fiche B** : assiduité, ponctualité, cahier de textes et suivi annuel.
- **Actes** : documents administratifs disponibles.

Le code provisoire d’un enseignant doit lui être transmis de manière privée. Il devra le changer à sa première connexion.

### 6.3 Inscrire un élève

Ouvrez **Scolarité › Dossiers Élèves & Inscriptions**, puis **Inscription**.

Renseignez notamment :

- nom, prénoms et sexe ;
- date et lieu de naissance ;
- classe et statut pédagogique ;
- coordonnées du parent ou du responsable ;
- frais éventuels et paiement initial si nécessaire.

Le matricule est généré automatiquement si vous ne le renseignez pas. Vérifiez la fiche avant de produire un certificat ou une carte scolaire.

## 7. Saisir les notes et produire les bulletins

Ouvrez **Pédagogie › Notes, Moyennes & Bulletins**.

1. Choisissez la classe, la matière et le trimestre.
2. Vérifiez le nombre de devoirs et la présence de la composition.
3. Saisissez les notes dans la grille.
4. Utilisez les flèches et Entrée pour vous déplacer.
5. Vérifiez les moyennes et les statuts particuliers : `AJ`, `ANJ`, `DISP`.
6. Ouvrez **Vérification** pour contrôler la liste.
7. Ouvrez **Bulletins** pour consulter les moyennes et imprimer.

Les calculs sont effectués par le logiciel selon les règles configurées (moyenne par matière : Devoirs × 40 % + Composition × 60 %). Ne modifiez pas les coefficients ou la formule annuelle sans validation responsable.

Les autres onglets permettent le contrôle pédagogique, les statistiques, le palmarès et les examens selon votre profil.

### Cahier de textes et progression de programme

Dans **Espace Professeur › Cahier de textes**, chaque professeur tient, pour chacune de ses salles :

- un **programme de référence** : la liste des chapitres attendus, avec le nombre de séances prévues pour chacun ;
- un **journal des séances données** : date, chapitre concerné, titre et contenu de chaque séance réellement effectuée.

Le logiciel calcule automatiquement la **progression** (pourcentage de séances données par rapport aux séances prévues, par chapitre et pour l'ensemble du programme). Le Directeur et le Censeur peuvent consulter cette progression pour n'importe quelle classe depuis leur propre session, à titre de contrôle pédagogique.

### Rattrapage ciblé par compétence/chapitre

Dans **Espace Professeur › Rattrapage**, le professeur organise une séance de rattrapage toujours rattachée à un **chapitre précis** du cahier de textes (jamais à la matière en général) :

1. Le logiciel suggère, à titre indicatif, les élèves dont la moyenne de la matière est inférieure à 10/20 ce trimestre — le professeur choisit librement la liste définitive des élèves concernés.
2. Après la séance, chaque élève reçoit un résultat individuel : **Acquis**, **En cours d'acquisition**, **Non acquis**, avec une observation libre.
3. La liste des rattrapages organisés affiche en un coup d'œil le nombre d'élèves ayant acquis la notion.

## 8. Suivre l’assiduité et la conduite

Ouvrez **Pédagogie › Vie Scolaire, Assiduité & Conduite**.

- **Assiduité** : absences justifiées et non justifiées, retards et signalements.
- **Billets & convocations** : création des documents destinés aux familles.
- **Parents & SMS** : préparation des messages et relevés disponibles.

L’aperçu de conduite se met à jour pendant la saisie. Enregistrez ensuite pour conserver les changements.

## 9. Utiliser la caisse

Ouvrez **Finances › Caisse, Reçus & Trésorerie**.

- **Encaisser** : sélectionnez l’élève, vérifiez le total annuel, le montant déjà versé et le reste à payer, puis enregistrez le versement.
- **Relances** : repérez les élèves ayant un reste à payer et ouvrez directement l’encaissement.
- **Dépenses** : enregistrez les décaissements avec leur justification.
- **Vacataires** : consultez les éléments de rémunération disponibles.
- **Audit** : consultez les opérations tracées.
- **Clôtures** : consultez les arrêtés et les synthèses de période.

Vérifiez toujours le montant et l’élève avant de valider. Les reçus et les opérations financières sont tracés.

## 10. Produire les documents

Ouvrez **Documents**.

### Générer

Choisissez d’abord la classe cible, puis le document :

- fiche de notes vierge ;
- fiche avec notes pré-remplies ;
- liste d’appel hebdomadaire ;
- planche de cartes scolaires avec photos et QR codes.

Les certificats individuels se produisent depuis le dossier de l’élève.

### Statistiques DPEPS

Consultez les effectifs par classe, sexe et statut, puis ouvrez la **Version officielle DPEPS** ou téléchargez le fichier Excel.

### Archives

Le registre permet de rechercher une pièce par référence, titre, élève ou type. Une archive peut être rouverte et réimprimée à l’identique.

Dans un aperçu avant impression, utilisez **Archiver au registre** pour conserver une copie officielle numérotée.

## 11. Synchroniser plusieurs postes

Ouvrez **Système › Synchro Domicile ↔ Collège**.

Deux modes sont disponibles :

- **Fichier `.biolab`** : export et transfert par clé USB ou autre support hors ligne ;
- **Réseau local** : envoi direct lorsque les postes sont sur le même réseau autorisé.

Un Pack École est prévu pour un enseignant déterminé. Il ne contient pas son mot de passe et ne lui permet de signer que ses propres classes et matières.

Avant une fusion, vérifiez l’auteur, le contenu et le résultat affiché par l’assistant. Ne fusionnez jamais un fichier dont vous ne connaissez pas l’origine.

### Connecter mon téléphone (QR)

Depuis le dock utilisateur en bas de la barre latérale (icône 📱 « Connecter mon téléphone »), générez un QR code :

1. Assurez-vous que le réseau local est activé (*Paramètres › Sécurité*) et que votre téléphone est connecté au même Wi-Fi que ce poste.
2. Scannez le QR affiché avec l'appareil photo natif de votre téléphone (pas besoin d'application BIOLAB_VISION dédiée).
3. Votre téléphone ouvre automatiquement votre session, sans ressaisir l'identifiant ni le mot de passe.

Le QR est **à usage unique** et n'est valable que 3 minutes. La session créée sur le téléphone est indépendante de celle du poste central : vous pouvez la révoquer séparément depuis *Paramètres › Sécurité* (liste des sessions actives).

## 12. Sauvegarder et restaurer

Ouvrez **Paramètres › Sauvegardes**.

### Contrôle d'intégrité automatique en fonctionnement

En plus des vérifications effectuées à chaque sauvegarde, le logiciel contrôle discrètement l'état de la base active toutes les 4 heures pendant qu'il fonctionne, sans jamais interrompre le service. Si une anomalie est détectée, une alerte **CRITIQUE** apparaît dans le bandeau « 🔔 Alertes » du Directeur, avec la consigne de restaurer la dernière sauvegarde saine.

### Sauvegardes recommandées

- créez une sauvegarde locale vérifiée avant une opération importante ;
- téléchargez régulièrement une copie sur une clé USB dédiée ;
- utilisez la sauvegarde chiffrée pour un support externe ;
- conservez plusieurs copies dans deux emplacements différents.

### Restaurer

La restauration remplace la base active. Elle doit être effectuée uniquement après avoir :

1. vérifié le fichier et son intégrité ;
2. créé une sauvegarde de secours de l’état actuel ;
3. confirmé que vous restaurez la bonne année et le bon établissement.

Pour un essai, utilisez toujours une copie de la base et non la base de production.

### Migration vers un nouveau PC

En cas de changement de matériel, *Paramètres › Sauvegardes* propose une section dédiée :

1. **Sur l'ancien poste**, téléchargez la base via « 💾 Télécharger sur Clé USB (.db) » et copiez le fichier sur une clé USB.
2. **Sur le nouveau poste**, installez BIOLAB_VISION normalement, terminez l'Assistant de Premier Lancement, puis revenez sur cette page et **importez** le fichier depuis la clé USB. Il est automatiquement vérifié et ajouté à la liste des sauvegardes restaurables : il ne reste qu'à cliquer sur « ♻️ Restaurer ».

### Chiffrement automatique des sauvegardes

Dans *Paramètres › Sauvegardes*, le Directeur peut définir une **phrase secrète fixe** (au moins 8 caractères). Une fois activée :

- la sauvegarde quotidienne, sa copie sur clé USB, et toute sauvegarde locale (manuelle, avant clôture d’année, avant remise à neuf, secours avant restauration) sont automatiquement chiffrées ;
- la vérification, la consultation et la restauration continuent de fonctionner normalement, sans ressaisir la phrase ;
- cliquer sur **Désactiver** arrête de chiffrer les *prochaines* sauvegardes, mais conserve la phrase en mémoire pour que les sauvegardes déjà chiffrées restent lisibles.

**Portée réelle de cette protection :** elle protège une clé USB ou un fichier perdu ou volé. Elle ne protège pas un poste déjà compromis, où la base de données reste de toute façon accessible. Ne confondez pas cette phrase fixe avec la **sauvegarde chiffrée pour clé USB**, qui demande une phrase différente à chaque fois et reste indépendante.

## 13. Sécurité et paramètres

Le menu **Paramètres** regroupe :

- le timbre, le logo et les options d’impression ;
- les comptes et les profils ;
- la clôture annuelle ;
- les sauvegardes ;
- la sécurité réseau et les sessions ;
- l’audit technique ;
- la mise en service ;
- le centre d’édition sécurisée ;
- les informations sur le logiciel.

Les valeurs critiques validées sont verrouillées. Leur réouverture nécessite les autorisations et la justification prévues par le logiciel.

## 14. S'entraîner sans risque (Mode Formation)

Pour former un nouvel utilisateur ou essayer une manipulation sans aucun danger, double-cliquez sur **`LANCER_MODE_FORMATION.bat`**.

- Le logiciel s'ouvre avec une **base de données totalement séparée** (dossier `data_formation`, port 8098) : vos vraies données d'établissement ne sont ni lues ni modifiées.
- Un **bandeau orange permanent** « MODE FORMATION » reste affiché en haut de l'écran pendant toute la session, pour qu'il soit impossible de confondre l'entraînement avec l'exploitation réelle.
- La base de formation est préchargée avec le jeu de données de démonstration : vous pouvez créer, modifier ou supprimer librement.
- Pour revenir aux vraies données, fermez cette fenêtre et relancez normalement le logiciel (`LANCER_BIOLAB_VISION.bat`).

## 15. Mise à jour guidée avec retour en arrière

Chaque mise à jour installée via **`0_INSTALLER_AUTOMATIQUEMENT_SUR_CE_PC.bat`** est protégée automatiquement, sans aucune manipulation supplémentaire :

1. **Avant** de copier les nouveaux fichiers, l'installateur sauvegarde l'intégralité du dossier actuel (logiciel et données) dans un dossier temporaire de sécurité.
2. Il installe ensuite la nouvelle version, puis **vérifie seul** que la base de données reste lisible et intacte (migrations appliquées, contrôle d'intégrité SQLite, tables essentielles présentes).
3. Si ce contrôle **réussit**, le dossier de sécurité est supprimé et le logiciel s'ouvre normalement avec la nouvelle version.
4. Si ce contrôle **échoue** (fichier corrompu, mise à jour interrompue, etc.), l'installateur **restaure automatiquement la version précédente qui fonctionnait**, rouvre le logiciel dans cet état connu et vous informe clairement par un message à l'écran. Vos données ne sont jamais perdues : la base utilisée pendant l'échec est celle qui était active juste avant la mise à jour.

Cette vérification est entièrement automatique : vous n'avez rien à faire de particulier, il suffit de relancer l'installateur comme d'habitude pour mettre à jour le logiciel.

## 16. Dépannage

| Problème | Vérification recommandée |
|---|---|
| Le logiciel ne démarre pas | Extraire complètement le pack et vérifier Python 3.12 pour le pack léger |
| Le port est déjà utilisé | Fermer l’ancienne instance avec `ARRETER_SERVEUR_ARRIERE_PLAN.bat` |
| La fenêtre native ne s’ouvre pas | Utiliser `LANCER_DANS_LE_NAVIGATEUR_MODE_SECOURS.bat` |
| L’export Excel échoue | Vérifier `openpyxl` et `et_xmlfile` dans `vendor/` ou l’installation hors ligne |
| L’imprimante n’est pas détectée | Utiliser la recherche d’imprimante ou choisir l’enregistrement PDF |
| Un onglet est refusé | Vérifier le profil du compte et les éventuels verrous de période |
| Une valeur critique est bloquée | Demander au Directeur une réouverture dans le Centre d’édition sécurisée |
| Une erreur persiste | Noter l’heure et le message, puis consulter le journal technique sans partager de mot de passe |

## 17. Bonnes pratiques quotidiennes

- vérifiez l’année et le trimestre avant de saisir ;
- contrôlez l’élève et la classe avant chaque validation ;
- consultez l’aperçu avant d’imprimer ;
- ne partagez pas les mots de passe ;
- faites une sauvegarde après une journée de saisie importante ;
- testez les restaurations sur une copie ;
- conservez le pack d’installation et son rapport d’intégrité.

Pour les détails techniques de préparation des archives Windows, consultez `DEPLOIEMENT_WINDOWS_HORS_LIGNE.md`.
