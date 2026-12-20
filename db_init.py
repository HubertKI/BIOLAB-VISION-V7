# -*- coding: utf-8 -*-
"""
Initialisation de la base SQLite locale (mode WAL) et moteur de calcul officiel
pour le COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO (DPEPS Gourma · Région de l'Est · Burkina Faso).
"""
import os
import math
import json
import hmac
import hashlib
import secrets
import sqlite3
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_EVEN, InvalidOperation

# BIOLAB_DATA_DIR permet d'isoler une base (tests automatisés, poste de formation) sans toucher la base réelle
DB_DIR = os.environ.get("BIOLAB_DATA_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
BACKUP_DIR = os.path.join(DB_DIR, "backups")
DB_PATH = os.path.join(DB_DIR, "ceg_diabo.db")


def hash_password(password: str, salt_hex: str = None) -> str:
    """Hachage sécurisé PBKDF2-HMAC-SHA256 sans dépendance externe."""
    salt = salt_hex or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", str(password).encode("utf-8"), salt.encode("utf-8"), 120000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        parts = str(stored_hash).split("$")
        if len(parts) != 3 or parts[0] != "pbkdf2_sha256":
            return False
        candidate = hash_password(password, salt_hex=parts[1])
        return hmac.compare_digest(candidate, stored_hash)
    except Exception:
        return False


def round_school(val, ndigits=2):
    """
    Arrondi scolaire EXACT « demi au-dessus » (v7.7) : 8,575 -> 8,58 ; 2,675 -> 2,68 ; 10,005 -> 10,01.
    L'ancien calcul flottant floor(x*100+0,5) se trompait dans ~1 cas sur 30 (8.575*100 = 857.4999…).
    On repart de l'écriture décimale du nombre, normalisée à 9 décimales (absorbe le bruit des calculs
    flottants de moyennes), puis on arrondit en arithmétique décimale.
    """
    if val is None:
        return None
    try:
        d = Decimal(repr(float(val))).quantize(Decimal("1e-9"), rounding=ROUND_HALF_EVEN)
    except (InvalidOperation, ValueError, TypeError):
        return None
    q = Decimal(1).scaleb(-int(ndigits))
    return float(d.quantize(q, rounding=ROUND_HALF_UP))


def format_date_naissance_fr(date_naissance_str):
    """Formate une date ISO AAAA-MM-JJ en format officiel JJ/MM/AAAA."""
    if not date_naissance_str:
        return "—"
    s = str(date_naissance_str).strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}/{s[5:7]}/{s[0:4]}"
    return s


def calculate_age(date_naissance_str, ref_year=2026):
    """Calcule l'âge en années à partir de la date de naissance (AAAA-MM-JJ)."""
    if not date_naissance_str:
        return None
    try:
        yr = int(str(date_naissance_str).strip()[:4])
        if 1990 <= yr <= ref_year:
            return ref_year - yr
    except Exception:
        pass
    return None


def appreciation_for_grade(avg):
    """
    Échelle officielle à 5 niveaux retenue pour le CEG de Diabo :
    Faible | Insuffisant | Passable | Bien | Très bien
    """
    if avg is None:
        return "Non évalué"
    if avg < 7.0:
        return "Faible"
    if avg < 10.0:
        return "Insuffisant"
    if avg < 13.0:
        return "Passable"
    if avg < 16.0:
        return "Bien"
    return "Très bien"


def compute_conduite_label(vs_row):
    """
    Détermine la mention de CONDUITE affichée au-dessus de Distinction / Conseil de classe :
    Elle est 'Bonne' lorsque la vie scolaire ne signale rien.
    """
    if not vs_row:
        return "Bonne"
    statut = str(vs_row.get("conduite_statut") or "").strip()
    sanctions = str(vs_row.get("sanctions") or "").strip()
    anj_h = int(vs_row.get("absences_non_justifiees_h") or 0)

    if statut and statut != "RAS":
        return f"{statut} — {sanctions}" if sanctions else statut
    if sanctions:
        return f"Passable — {sanctions}"
    if anj_h >= 10:
        return "Passable (Absences non justifiées)"
    return "Bonne"


def mention_conseil(avg, conduite_label="Bonne"):
    if avg is None:
        return "Néant"
    if "Blâme" in str(conduite_label) or "Mauvaise" in str(conduite_label):
        return "Blâme Conduite"
    if avg >= 16.0:
        return "Tableau d'Honneur + Félicitations"
    if avg >= 14.0:
        return "Tableau d'Honneur + Encouragements"
    if avg >= 12.0:
        return "Tableau d'Honneur"
    if avg < 7.0:
        return "Avertissement Travail"
    return "Néant"


def decision_annuelle(avg_annuelle):
    if avg_annuelle is None:
        return "En attente"
    if avg_annuelle >= 10.0:
        return "Admis(e) en classe supérieure"
    if avg_annuelle >= 7.0:
        return "Autorisé(e) à redoubler"
    return "Proposition d'exclusion (Moy. < 7/20)"


def parse_note_token(raw):
    """
    Analyse une saisie de note :
      - None / '' -> ('EMPTY', None)
      - 'AJ'      -> ('AJ', None)      # Absence Justifiée : devoir ignoré
      - 'ANJ'     -> ('ANJ', 0.0)      # Absence Non Justifiée : 0/20 maintenu au diviseur
      - 'DISP'    -> ('DISP', None)    # Dispensé(e)
      - nombre    -> ('NUM', float [0..20])
    """
    if raw is None:
        return ("EMPTY", None)
    s = str(raw).strip().upper().replace(",", ".")
    if s == "":
        return ("EMPTY", None)
    if s in ("AJ", "J", "ABSJ"):
        return ("AJ", None)
    if s in ("ANJ", "N", "ABSNJ"):
        return ("ANJ", 0.0)
    if s in ("DISP", "D"):
        return ("DISP", None)
    try:
        v = float(s)
        v = max(0.0, min(20.0, v))
        return ("NUM", v)
    except ValueError:
        return ("EMPTY", None)


def compute_diabo_subject_grade(d1, d2, d3, compo, nb_devoirs=2, has_compo=1, is_dispense=0):
    """
    Algorithme officiel du COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO (exécuté en arrière-plan) :
    - Moyenne des devoirs :
        * Si 1 seul devoir (nb_devoirs == 1) ou 1 seul devoir valide restant : l'unique devoir = Moyenne des devoirs.
        * Si absence justifiée (AJ) : devoir ignoré du numérateur et du diviseur.
        * Si absence non justifiée (ANJ) : note = 0, comptée dans le diviseur.
    - Moyenne trimestrielle :
        * Avec composition : Moyenne des devoirs × 40% + Note de compo × 60%  (ANJ à la compo => compo = 0).
        * Sans composition : Moyenne trimestrielle = Moyenne des devoirs.
    """
    if is_dispense:
        return {
            "status": "DISP",
            "moy_devoirs": None,
            "compo_num": None,
            "moy_trim": None,
            "detail": "Dispensé(e) — coefficient neutralisé",
        }

    nb_dev = max(1, min(3, int(nb_devoirs or 2)))
    raw_devs = [d1, d2, d3][:nb_dev]
    parsed_devs = [parse_note_token(x) for x in raw_devs]

    if any(t == "DISP" for t, _ in parsed_devs):
        return {
            "status": "DISP",
            "moy_devoirs": None,
            "compo_num": None,
            "moy_trim": None,
            "detail": "Dispensé(e) — coefficient neutralisé",
        }

    valid_vals = []
    aj_count = 0
    parts_txt = []
    for idx, (kind, val) in enumerate(parsed_devs, start=1):
        if kind == "NUM":
            valid_vals.append(val)
            parts_txt.append(f"D{idx}={val:g}")
        elif kind == "ANJ":
            valid_vals.append(0.0)
            parts_txt.append(f"D{idx}=ANJ(0)")
        elif kind == "AJ":
            aj_count += 1
            parts_txt.append(f"D{idx}=AJ(ignoré)")

    moy_devoirs = None
    if len(valid_vals) == 1:
        moy_devoirs = round_school(valid_vals[0])
    elif len(valid_vals) > 1:
        moy_devoirs = round_school(sum(valid_vals) / len(valid_vals))

    comp_kind, comp_val = parse_note_token(compo)
    if comp_kind == "DISP":
        return {
            "status": "DISP",
            "moy_devoirs": None,
            "compo_num": None,
            "moy_trim": None,
            "detail": "Dispensé(e) — coefficient neutralisé",
        }

    has_compo_bool = bool(int(has_compo))
    if not has_compo_bool:
        if moy_devoirs is not None:
            return {
                "status": "OK",
                "moy_devoirs": moy_devoirs,
                "compo_num": None,
                "moy_trim": moy_devoirs,
                "detail": f"Sans compo → Moy. Devoirs ({', '.join(parts_txt)}) = {moy_devoirs:.2f}",
            }
        if aj_count > 0:
            return {
                "status": "AJ_TOTAL",
                "moy_devoirs": None,
                "compo_num": None,
                "moy_trim": None,
                "detail": "Tous les devoirs justifiés (AJ) — matière neutralisée",
            }
        return {
            "status": "VIDE",
            "moy_devoirs": None,
            "compo_num": None,
            "moy_trim": None,
            "detail": "Aucune note saisie",
        }

    comp_effective = None
    if comp_kind == "NUM":
        comp_effective = comp_val
    elif comp_kind == "ANJ":
        comp_effective = 0.0

    if moy_devoirs is not None and comp_effective is not None:
        moy_trim = round_school(moy_devoirs * 0.4 + comp_effective * 0.6)
        comp_label = "ANJ(0)" if comp_kind == "ANJ" else f"{comp_effective:g}"
        return {
            "status": "OK",
            "moy_devoirs": moy_devoirs,
            "compo_num": comp_effective,
            "moy_trim": moy_trim,
            "detail": f"(Devoirs {moy_devoirs:.2f} × 40%) + (Compo {comp_label} × 60%) = {moy_trim:.2f}",
        }
    elif moy_devoirs is not None and comp_kind == "AJ":
        return {
            "status": "OK",
            "moy_devoirs": moy_devoirs,
            "compo_num": None,
            "moy_trim": moy_devoirs,
            "detail": f"Compo AJ (justifiée) → Moy. Devoirs retenue = {moy_devoirs:.2f}",
        }
    elif moy_devoirs is not None and comp_kind == "EMPTY":
        return {
            "status": "PROVISOIRE",
            "moy_devoirs": moy_devoirs,
            "compo_num": None,
            "moy_trim": moy_devoirs,
            "detail": f"En attente de Compo (provisoire = {moy_devoirs:.2f})",
        }
    elif moy_devoirs is None and aj_count > 0 and comp_effective is not None:
        moy_trim = round_school(comp_effective)
        return {
            "status": "OK",
            "moy_devoirs": None,
            "compo_num": comp_effective,
            "moy_trim": moy_trim,
            "detail": f"Devoirs AJ → Note de Compo retenue = {moy_trim:.2f}",
        }
    elif moy_devoirs is None and (aj_count > 0 or comp_kind == "AJ"):
        return {
            "status": "AJ_TOTAL",
            "moy_devoirs": None,
            "compo_num": None,
            "moy_trim": None,
            "detail": "Absence justifiée intégrale (AJ) — coefficient neutralisé",
        }
    elif moy_devoirs is None and comp_effective is not None:
        moy_trim = round_school(comp_effective)
        return {
            "status": "PROVISOIRE",
            "moy_devoirs": None,
            "compo_num": comp_effective,
            "moy_trim": moy_trim,
            "detail": f"Devoirs non saisis (Compo = {moy_trim:.2f})",
        }

    return {
        "status": "VIDE",
        "moy_devoirs": None,
        "compo_num": None,
        "moy_trim": None,
        "detail": "Aucune note saisie",
    }


def get_connection():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000;")
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS parametres (
    cle TEXT PRIMARY KEY,
    valeur TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS classes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL UNIQUE,
    niveau TEXT NOT NULL,
    cycle TEXT NOT NULL,
    serie TEXT NOT NULL DEFAULT 'Général',
    salle TEXT DEFAULT '',
    effectif_max INTEGER DEFAULT 70,
    frais_scolarite INTEGER DEFAULT 15000,
    frais_ape INTEGER DEFAULT 5000,
    prof_principal_id INTEGER DEFAULT NULL,
    ordre INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS matieres (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    nom TEXT NOT NULL,
    categorie TEXT DEFAULT 'Générale',
    ordre INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS enseignants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    matricule TEXT UNIQUE,
    nom_complet TEXT NOT NULL,
    nom_utilisateur TEXT DEFAULT '',
    sexe TEXT DEFAULT 'M',
    telephone TEXT DEFAULT '',
    specialite TEXT DEFAULT '',
    matiere_id_1 INTEGER DEFAULT NULL,
    matiere_id_2 INTEGER DEFAULT NULL,
    statut TEXT DEFAULT 'Fonctionnaire État',
    taux_horaire INTEGER DEFAULT 2500,
    heures_mois INTEGER DEFAULT 0,
    actif INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS classe_matieres (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    classe_id INTEGER NOT NULL,
    matiere_id INTEGER NOT NULL,
    coefficient INTEGER NOT NULL DEFAULT 2,
    enseignant_id INTEGER DEFAULT NULL,
    volume_horaire INTEGER DEFAULT 3,
    UNIQUE(classe_id, matiere_id),
    FOREIGN KEY(classe_id) REFERENCES classes(id) ON DELETE CASCADE,
    FOREIGN KEY(matiere_id) REFERENCES matieres(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS config_eval_trimestre (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    classe_id INTEGER NOT NULL,
    matiere_id INTEGER NOT NULL,
    trimestre INTEGER NOT NULL,
    nb_devoirs INTEGER NOT NULL DEFAULT 2,
    has_compo INTEGER NOT NULL DEFAULT 1,
    verrouille INTEGER NOT NULL DEFAULT 0,
    UNIQUE(classe_id, matiere_id, trimestre),
    FOREIGN KEY(classe_id) REFERENCES classes(id) ON DELETE CASCADE,
    FOREIGN KEY(matiere_id) REFERENCES matieres(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS eleves (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    matricule TEXT NOT NULL UNIQUE,
    iue TEXT DEFAULT '',
    nom TEXT NOT NULL,
    prenom TEXT NOT NULL,
    sexe TEXT NOT NULL DEFAULT 'M',
    date_naissance TEXT DEFAULT '',
    lieu_naissance TEXT DEFAULT 'Diabo',
    classe_id INTEGER NOT NULL,
    statut_pedagogique TEXT DEFAULT 'Nouveau',
    regime_tarifaire TEXT DEFAULT 'Affecté État',
    est_edi INTEGER DEFAULT 0,
    parent_nom TEXT DEFAULT '',
    parent_telephone TEXT DEFAULT '',
    parent_localite TEXT DEFAULT 'Diabo',
    date_inscription TEXT DEFAULT '',
    frais_scolarite_du INTEGER DEFAULT 0,
    frais_annexes_json TEXT DEFAULT '[]',
    total_frais_du INTEGER DEFAULT 0,
    statut_actif TEXT DEFAULT 'Actif',
    motif_sortie TEXT DEFAULT '',
    FOREIGN KEY(classe_id) REFERENCES classes(id)
);

CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    eleve_id INTEGER NOT NULL,
    classe_id INTEGER NOT NULL,
    matiere_id INTEGER NOT NULL,
    trimestre INTEGER NOT NULL,
    devoir1 TEXT DEFAULT '',
    devoir2 TEXT DEFAULT '',
    devoir3 TEXT DEFAULT '',
    composition TEXT DEFAULT '',
    dispense INTEGER DEFAULT 0,
    appreciation_perso TEXT DEFAULT '',
    updated_at TEXT DEFAULT '',
    UNIQUE(eleve_id, matiere_id, trimestre),
    FOREIGN KEY(eleve_id) REFERENCES eleves(id) ON DELETE CASCADE,
    FOREIGN KEY(matiere_id) REFERENCES matieres(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS vie_scolaire (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    eleve_id INTEGER NOT NULL,
    trimestre INTEGER NOT NULL,
    absences_justifiees_h INTEGER DEFAULT 0,
    absences_non_justifiees_h INTEGER DEFAULT 0,
    retards INTEGER DEFAULT 0,
    conduite_statut TEXT DEFAULT 'RAS',
    note_conduite REAL DEFAULT 16.0,
    sanctions TEXT DEFAULT '',
    observations_pp TEXT DEFAULT '',
    UNIQUE(eleve_id, trimestre),
    FOREIGN KEY(eleve_id) REFERENCES eleves(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS paiements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_recu TEXT NOT NULL UNIQUE,
    eleve_id INTEGER NOT NULL,
    montant INTEGER NOT NULL,
    date_paiement TEXT NOT NULL,
    libelle TEXT NOT NULL DEFAULT 'Frais d''inscription & APE',
    mode_paiement TEXT NOT NULL DEFAULT 'Espèces',
    reference TEXT DEFAULT '',
    caissier TEXT DEFAULT 'Intendance CEG Diabo',
    annule INTEGER DEFAULT 0,
    motif_annulation TEXT DEFAULT '',
    created_at TEXT DEFAULT '',
    FOREIGN KEY(eleve_id) REFERENCES eleves(id)
);

CREATE TABLE IF NOT EXISTS depenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference_piece TEXT NOT NULL,
    date_depense TEXT NOT NULL,
    categorie TEXT NOT NULL,
    designation TEXT NOT NULL,
    beneficiaire TEXT DEFAULT '',
    montant INTEGER NOT NULL,
    mode_reglement TEXT DEFAULT 'Espèces',
    annule INTEGER DEFAULT 0,
    motif_annulation TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS journal_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    horodatage TEXT NOT NULL,
    utilisateur TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS utilisateurs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    identifiant TEXT NOT NULL UNIQUE,
    nom_complet TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'CENSEUR', -- 'DIRECTEUR' | 'CENSEUR' | 'INTENDANT' | 'PROFESSEUR'
    password_hash TEXT NOT NULL,
    enseignant_id INTEGER DEFAULT NULL,
    actif INTEGER NOT NULL DEFAULT 1,
    created_at TEXT DEFAULT '',
    FOREIGN KEY(enseignant_id) REFERENCES enseignants(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS emplois_du_temps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    enseignant_id INTEGER NOT NULL,
    classe_id INTEGER NOT NULL,
    matiere_id INTEGER NOT NULL,
    jour TEXT NOT NULL,
    creneau TEXT NOT NULL,
    ordre_creneau INTEGER DEFAULT 1,
    salle TEXT DEFAULT '',
    FOREIGN KEY(enseignant_id) REFERENCES enseignants(id) ON DELETE CASCADE,
    FOREIGN KEY(classe_id) REFERENCES classes(id) ON DELETE CASCADE,
    FOREIGN KEY(matiere_id) REFERENCES matieres(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES utilisateurs(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS trimestres_verrouilles (
    classe_id INTEGER NOT NULL,
    trimestre INTEGER NOT NULL,
    verrouille INTEGER NOT NULL DEFAULT 0,
    verrouille_par TEXT DEFAULT '',
    verrouille_le TEXT DEFAULT '',
    PRIMARY KEY(classe_id, trimestre),
    FOREIGN KEY(classe_id) REFERENCES classes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS journal_synchronisations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    horodatage TEXT NOT NULL,
    auteur_nom TEXT NOT NULL,
    auteur_role TEXT NOT NULL,
    canal TEXT NOT NULL,
    nb_notes_maj INTEGER DEFAULT 0,
    nb_autres_maj INTEGER DEFAULT 0,
    details TEXT DEFAULT '',
    importe_par TEXT DEFAULT ''
);
"""


DEFAULT_PARAMS = {
    "nom_logiciel": "BIOLAB_VISION",
    "timbre_ligne1": "MINISTÈRE DE L'ENSEIGNEMENT SECONDAIRE ET DE LA FORMATION PROFESSIONNELLE ET TECHNIQUE",
    "timbre_region": "RÉGION DE L'EST",
    "timbre_direction_regionale": "DIRECTION RÉGIONALE DE L'ENSEIGNEMENT SECONDAIRE ET DE LA FORMATION PROFESSIONNELLE ET TECHNIQUE",
    "timbre_direction_provinciale": "DIRECTION PROVINCIALE DU GOURMA",
    "nom_etablissement": "COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO",
    "code_etablissement": "CEG-DIABO-EST-04",
    "pays": "BURKINA FASO",
    "devise_pays": "La Patrie ou la Mort, Nous Vaincrons",
    "ville": "Diabo",
    "telephone_ecole": "+226 70 00 00 00",
    "annee_scolaire": "2026-2027",
    "trimestre_actif": "1",
    "chef_etablissement_titre": "Le Directeur",
    "chef_etablissement_nom": "",
    "formule_annuelle": "SOMME_DIV_3",  # Par défaut : (T1 + T2 + T3) / 3
    "reseau_local_autorise": "0",       # Sécurité par défaut : écoute 127.0.0.1 uniquement tant que le Directeur ne l'active pas
    "afficher_aide_connexion": "0",     # Sécurité par défaut : aucune aide d'identifiants affichée
    "catalogue_frais_annexes": json.dumps([
        {"code": "APE", "designation": "Cotisation APE", "montant": 5000, "defaut": True},
        {"code": "CARTE", "designation": "Carte d'identité scolaire & Photo", "montant": 1000, "defaut": True},
        {"code": "MACARON", "designation": "Macaron / Écusson du Collège", "montant": 500, "defaut": True},
        {"code": "SPORT", "designation": "Cotisation Sport / USSU-BF", "montant": 500, "defaut": False},
        {"code": "TENUE", "designation": "Tenue scolaire complète", "montant": 6500, "defaut": False},
        {"code": "EXAMEN", "designation": "Frais de dossier Examen / Blancs (3e & Tle)", "montant": 3500, "defaut": False}
    ], ensure_ascii=False),
}


def _seed_empty_school_structure(conn):
    """
    Base vierge officielle (mise en service réelle) : 8 classes et coefficients du CEG de Diabo,
    identiques au référentiel v6.0, SANS élève fictif, SANS professeur fictif et SANS compte faible.
    """
    cur = conn.cursor()
    classes_seed = [
        ("6ème A", "6ème", "Post-Primaire (1er Cycle)", "Général", "Salle B1", 70, 8000, 5000, None, 1),
        ("5ème A", "5ème", "Post-Primaire (1er Cycle)", "Général", "Salle B2", 70, 8000, 5000, None, 2),
        ("4ème A", "4ème", "Post-Primaire (1er Cycle)", "Général", "Salle B3", 65, 8000, 5000, None, 3),
        ("3ème A", "3ème", "Post-Primaire (1er Cycle)", "Général (BEPC)", "Salle B4", 65, 10000, 5000, None, 4),
        ("2nde C", "2nde", "Secondaire (2nd Cycle)", "Série C", "Salle L1", 55, 15000, 5000, None, 5),
        ("1ère D", "1ère", "Secondaire (2nd Cycle)", "Série D", "Salle L2", 55, 15000, 5000, None, 6),
        ("Tle A4", "Terminale", "Secondaire (2nd Cycle)", "Série A4 (BAC)", "Salle L3", 50, 17500, 5000, None, 7),
        ("Tle D", "Terminale", "Secondaire (2nd Cycle)", "Série D (BAC)", "Salle L4", 50, 17500, 5000, None, 8),
    ]
    for c in classes_seed:
        cur.execute(
            """INSERT OR IGNORE INTO classes (nom, niveau, cycle, serie, salle, effectif_max, frais_scolarite, frais_ape, prof_principal_id, ordre)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            c,
        )
    class_map = {r["nom"]: r["id"] for r in cur.execute("SELECT id, nom FROM classes").fetchall()}
    mat_map = {r["code"]: r["id"] for r in cur.execute("SELECT id, code FROM matieres").fetchall()}
    coefs_by_class = {
        "6ème A": [("FR", 5, 6), ("MATH", 4, 5), ("ANG", 3, 4), ("HG", 3, 3), ("SVT", 2, 2), ("ECM", 1, 1), ("EPS", 2, 2)],
        "5ème A": [("FR", 5, 6), ("MATH", 4, 5), ("ANG", 3, 4), ("HG", 3, 3), ("SVT", 2, 2), ("ECM", 1, 1), ("EPS", 2, 2)],
        "4ème A": [("FR", 5, 5), ("MATH", 4, 5), ("PC", 4, 4), ("ANG", 3, 3), ("HG", 3, 3), ("SVT", 3, 3), ("ALL", 2, 3), ("ECM", 1, 1), ("EPS", 2, 2)],
        "3ème A": [("FR", 5, 5), ("MATH", 4, 5), ("PC", 4, 4), ("ANG", 3, 3), ("HG", 3, 3), ("SVT", 3, 3), ("ECM", 1, 1), ("EPS", 2, 2)],
        "2nde C": [("MATH", 6, 6), ("PC", 6, 6), ("SVT", 4, 4), ("FR", 3, 4), ("ANG", 3, 3), ("HG", 3, 3), ("ECM", 1, 1), ("EPS", 2, 2)],
        "1ère D": [("MATH", 5, 5), ("PC", 5, 5), ("SVT", 5, 5), ("FR", 3, 4), ("PHILO", 2, 3), ("HG", 3, 3), ("ANG", 2, 3), ("EPS", 2, 2)],
        "Tle A4": [("PHILO", 5, 6), ("FR", 5, 5), ("ANG", 4, 4), ("HG", 4, 4), ("ALL", 3, 3), ("MATH", 2, 3), ("SVT", 2, 2), ("EPS", 2, 2)],
        "Tle D":  [("MATH", 5, 6), ("PC", 5, 6), ("SVT", 5, 6), ("FR", 3, 3), ("PHILO", 2, 3), ("HG", 3, 3), ("ANG", 2, 2), ("EPS", 2, 2)],
    }
    for cname, items in coefs_by_class.items():
        cid = class_map.get(cname)
        if not cid:
            continue
        for mcode, coef, vh in items:
            mid = mat_map.get(mcode)
            if not mid:
                continue
            cur.execute(
                "INSERT OR IGNORE INTO classe_matieres (classe_id, matiere_id, coefficient, enseignant_id, volume_horaire) VALUES (?, ?, ?, NULL, ?)",
                (cid, mid, coef, vh),
            )
            nb_d = 1 if mcode == "ECM" else (3 if mcode in ("MATH", "FR") else 2)
            h_comp = 0 if mcode == "ECM" else 1
            cur.execute(
                "INSERT OR IGNORE INTO config_eval_trimestre (classe_id, matiere_id, trimestre, nb_devoirs, has_compo) VALUES (?, ?, 1, ?, ?)",
                (cid, mid, nb_d, h_comp),
            )


def init_db(seed_demo=False):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    conn = get_connection()
    cur = conn.cursor()
    cur.executescript(SCHEMA_SQL)

    # Migrations douces de colonnes pour bases existantes
    cur.execute("PRAGMA table_info(enseignants)")
    cols_ens = {r["name"] for r in cur.fetchall()}
    if "nom_utilisateur" not in cols_ens:
        cur.execute("ALTER TABLE enseignants ADD COLUMN nom_utilisateur TEXT DEFAULT ''")
    if "matiere_id_1" not in cols_ens:
        cur.execute("ALTER TABLE enseignants ADD COLUMN matiere_id_1 INTEGER DEFAULT NULL")
    if "matiere_id_2" not in cols_ens:
        cur.execute("ALTER TABLE enseignants ADD COLUMN matiere_id_2 INTEGER DEFAULT NULL")

    cur.execute("PRAGMA table_info(utilisateurs)")
    cols_usr = {r["name"] for r in cur.fetchall()}
    if "enseignant_id" not in cols_usr:
        cur.execute("ALTER TABLE utilisateurs ADD COLUMN enseignant_id INTEGER DEFAULT NULL")
    if "must_change_password" not in cols_usr:
        cur.execute("ALTER TABLE utilisateurs ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0")

    cur.execute("PRAGMA table_info(sessions)")
    cols_ses = {r["name"] for r in cur.fetchall()}
    if "last_activity" not in cols_ses:
        cur.execute("ALTER TABLE sessions ADD COLUMN last_activity TEXT DEFAULT ''")
    if "client_ip" not in cols_ses:
        cur.execute("ALTER TABLE sessions ADD COLUMN client_ip TEXT DEFAULT ''")

    cur.execute("PRAGMA table_info(journal_audit)")
    cols_aud = {r["name"] for r in cur.fetchall()}
    if "ip_source" not in cols_aud:
        cur.execute("ALTER TABLE journal_audit ADD COLUMN ip_source TEXT DEFAULT ''")

    # Ne créer les comptes d'essai que si seed_demo=True est explicitement demandé !
    # En mode normal (seed_demo=False), l'Assistant de Premier Lancement impose la création d'un mot de passe robuste (>= 8 car.).
    if seed_demo:
        cur.execute("SELECT COUNT(*) AS c FROM utilisateurs")
        if cur.fetchone()["c"] == 0:
            now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            default_users = [
                ("Directeur", "Le Directeur", "DIRECTEUR", hash_password("1234"), None, 1, now_s),
                ("Censeur", "Le Censeur", "CENSEUR", hash_password("2026"), None, 1, now_s),
                ("Intendant", "L'Intendant / Économe", "INTENDANT", hash_password("3030"), None, 1, now_s),
            ]
            for u in default_users:
                cur.execute(
                    """INSERT INTO utilisateurs (identifiant, nom_complet, role, password_hash, enseignant_id, actif, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    u,
                )

    # Migration de l'ancien rôle SCOLARITE vers CENSEUR et normalisation des identifiants par nom
    cur.execute("UPDATE utilisateurs SET identifiant = 'Directeur', nom_complet = 'Le Directeur' WHERE LOWER(identifiant) = 'directeur'")
    cur.execute("UPDATE utilisateurs SET identifiant = 'Censeur', role = 'CENSEUR', nom_complet = 'Le Censeur' WHERE role IN ('SCOLARITE', 'CENSEUR') AND LOWER(identifiant) IN ('scolarite', 'censeur')")
    cur.execute("UPDATE utilisateurs SET identifiant = 'Intendant', nom_complet = 'L''Intendant / Économe' WHERE role = 'INTENDANT' AND LOWER(identifiant) = 'intendant'")

    cur.execute("PRAGMA table_info(vie_scolaire)")
    cols_vs = {r["name"] for r in cur.fetchall()}
    if "conduite_statut" not in cols_vs:
        cur.execute("ALTER TABLE vie_scolaire ADD COLUMN conduite_statut TEXT DEFAULT 'RAS'")
        cur.execute("UPDATE vie_scolaire SET sanctions = '' WHERE sanctions = 'Convocation parentale d''encouragement'")

    for k, v in DEFAULT_PARAMS.items():
        cur.execute("INSERT OR IGNORE INTO parametres (cle, valeur) VALUES (?, ?)", (k, v))
    cur.execute("UPDATE parametres SET valeur = 'BIOLAB_VISION' WHERE cle = 'nom_logiciel'")

    # Forcer le défaut validé (T1 + T2 + T3) / 3 si jamais autre valeur obsolète
    cur.execute("UPDATE parametres SET valeur = 'SOMME_DIV_3' WHERE cle = 'formule_annuelle' AND valeur = 'SOMME_DIV_2'")
    cur.execute("UPDATE parametres SET valeur = '' WHERE cle = 'chef_etablissement_nom' AND valeur = 'Administration du CEG de Diabo'")
    cur.execute("DELETE FROM parametres WHERE cle IN ('inclure_conduite_bulletin', 'coef_conduite')")
    cur.execute("DELETE FROM classe_matieres WHERE matiere_id IN (SELECT id FROM matieres WHERE code = 'COND' OR LOWER(nom) LIKE '%conduite%')")
    cur.execute("DELETE FROM matieres WHERE code = 'COND' OR LOWER(nom) LIKE '%conduite%'")

    matieres_seed = [
        ("FR", "Français", "Littéraire", 1),
        ("MATH", "Mathématiques", "Scientifique", 2),
        ("ANG", "Anglais", "Littéraire", 3),
        ("HG", "Histoire-Géographie", "Littéraire", 4),
        ("SVT", "Sciences de la Vie et de la Terre (SVT)", "Scientifique", 5),
        ("PC", "Physique-Chimie", "Scientifique", 6),
        ("PHILO", "Philosophie", "Littéraire", 7),
        ("ALL", "Allemand (LV2)", "Littéraire", 8),
        ("ECM", "Éducation Civique et Morale (ECM)", "Transversale", 9),
        ("EPS", "Éducation Physique et Sportive (EPS)", "Sport", 10),
    ]
    for code, nom, cat, ordre in matieres_seed:
        cur.execute(
            "INSERT OR IGNORE INTO matieres (code, nom, categorie, ordre) VALUES (?, ?, ?, ?)",
            (code, nom, cat, ordre),
        )

    # Secret cryptographique HMAC-SHA256 aléatoire unique par établissement (jamais en dur dans le code)
    cur.execute(
        "INSERT OR IGNORE INTO parametres (cle, valeur) VALUES ('sync_master_secret', ?)",
        (secrets.token_hex(32),),
    )

    cur.execute("SELECT COUNT(*) AS c FROM classes")
    if cur.fetchone()["c"] == 0:
        if seed_demo:
            _seed_diabo_demo_data(conn)
        else:
            _seed_empty_school_structure(conn)

    if seed_demo:
        _migrate_v5_biolab_vision(conn)

    _force_change_of_legacy_weak_passwords(conn)

    conn.commit()
    conn.close()


LEGACY_WEAK_CODES = {
    "directeur": "1234", "censeur": "2026", "intendant": "3030", "m. ki": "KI2026", "m. ouédraogo": "MATH2026",
    "mme lompo": "FR2026", "m. thiombiano": "HG2026", "m. yonli": "SVT2026", "m. tindano": "PC2026",
    "mme kaboré": "ANG2026", "m. combary": "EPS2026", "m. sawadogo": "PHILO2026",
}


def _force_change_of_legacy_weak_passwords(conn):
    """
    Mise à niveau v7.3 -> v7.4 (exécutée une seule fois par base) : tout compte utilisant encore un ancien
    code d'essai public (1234, 2026, 3030, KI2026…) doit obligatoirement changer de mot de passe.
    """
    cur = conn.cursor()
    done = cur.execute("SELECT valeur FROM parametres WHERE cle = 'v74_audit_codes_faibles'").fetchone()
    if done and done[0] == "1":
        return
    for u in cur.execute("SELECT id, identifiant, password_hash FROM utilisateurs").fetchall():
        code = LEGACY_WEAK_CODES.get(str(u["identifiant"] or "").strip().lower())
        if code and u["password_hash"] and verify_password(code, u["password_hash"]):
            cur.execute("UPDATE utilisateurs SET must_change_password = 1 WHERE id = ?", (u["id"],))
    cur.execute(
        "INSERT INTO parametres (cle, valeur) VALUES ('v74_audit_codes_faibles', '1') "
        "ON CONFLICT(cle) DO UPDATE SET valeur = '1'"
    )


def _migrate_v5_biolab_vision(conn):
    """
    Garantit sur base neuve comme existante :
    - M. KI (professeur de SVT tenant exclusivement 5ème A, 4ème A et 3ème A) avec son accès codé personnel,
    - Attribution de 1 ou 2 matières par professeur, comptes individuels PROFESSEUR en leur nom,
    - Emplois du temps hebdomadaires initiaux par professeur.
    """
    cur = conn.cursor()
    cur.execute("SELECT id, code FROM matieres")
    mat_map = {r["code"]: r["id"] for r in cur.fetchall()}
    cur.execute("SELECT id, nom, salle FROM classes")
    cls_rows = cur.fetchall()
    class_map = {r["nom"]: r["id"] for r in cls_rows}
    salle_map = {r["nom"]: r["salle"] for r in cls_rows}
    if not class_map or not mat_map:
        return

    # 1. Créer M. KI s'il n'existe pas encore (SVT en 5e, 4e et 3e)
    cur.execute("SELECT id FROM enseignants WHERE matricule = 'ENS-009' OR UPPER(nom_complet) LIKE '%M. KI%'")
    row_ki = cur.fetchone()
    if not row_ki:
        cur.execute(
            """INSERT INTO enseignants
               (matricule, nom_complet, nom_utilisateur, sexe, telephone, specialite, matiere_id_1, matiere_id_2, statut, taux_horaire, heures_mois, actif)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
            ("ENS-009", "M. KI", "M. KI", "M", "+226 70 65 40 18", "SVT", mat_map["SVT"], None, "Fonctionnaire État", 0, 32),
        )
        ki_id = cur.lastrowid
    else:
        ki_id = row_ki["id"]
        cur.execute(
            "UPDATE enseignants SET nom_utilisateur = 'M. KI', matiere_id_1 = ? WHERE id = ? AND matiere_id_1 IS NULL",
            (mat_map["SVT"], ki_id),
        )

    # Affecter M. KI exclusivement aux classes 5ème A, 4ème A et 3ème A en SVT (si pas encore réaffecté)
    for cname in ("5ème A", "4ème A", "3ème A"):
        if cname in class_map:
            cur.execute(
                "UPDATE classe_matieres SET enseignant_id = ? WHERE classe_id = ? AND matiere_id = ?",
                (ki_id, class_map[cname], mat_map["SVT"]),
            )

    # 2. Mettre à jour matiere_id_1 / matiere_id_2 (jusqu'à 2 matières) et les comptes PROFESSEUR
    prof_specs = [
        ("ENS-009", "M. KI", "SVT", None, "KI2026"),
        ("ENS-001", "M. OUÉDRAOGO", "MATH", None, "MATH2026"),
        ("ENS-002", "Mme LOMPO", "FR", None, "FR2026"),
        ("ENS-003", "M. THIOMBIANO", "HG", "ECM", "HG2026"),
        ("ENS-004", "M. YONLI", "SVT", None, "SVT2026"),
        ("ENS-005", "M. TINDANO", "PC", None, "PC2026"),
        ("ENS-006", "Mme KABORÉ", "ANG", None, "ANG2026"),
        ("ENS-007", "M. COMBARY", "EPS", None, "EPS2026"),
        ("ENS-008", "M. SAWADOGO", "PHILO", "ALL", "PHILO2026"),
    ]
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for p_mat, u_name, m1, m2, default_pwd in prof_specs:
        cur.execute("SELECT id, nom_complet, matiere_id_1 FROM enseignants WHERE matricule = ?", (p_mat,))
        er = cur.fetchone()
        if not er:
            continue
        eid = er["id"]
        if er["matiere_id_1"] is None:
            cur.execute(
                "UPDATE enseignants SET nom_utilisateur = ?, matiere_id_1 = ?, matiere_id_2 = ? WHERE id = ?",
                (u_name, mat_map.get(m1), mat_map.get(m2) if m2 else None, eid),
            )
        cur.execute("SELECT id FROM utilisateurs WHERE enseignant_id = ?", (eid,))
        if not cur.fetchone():
            cur.execute(
                """INSERT OR IGNORE INTO utilisateurs
                   (identifiant, nom_complet, role, password_hash, enseignant_id, actif, created_at)
                   VALUES (?, ?, 'PROFESSEUR', ?, ?, 1, ?)""",
                (u_name, er["nom_complet"], hash_password(default_pwd), eid, now_s),
            )

    # 3. Pré-remplir les emplois du temps initiaux si la table est vide
    cur.execute("SELECT COUNT(*) AS c FROM emplois_du_temps")
    if cur.fetchone()["c"] == 0:
        edt_seed = [
            # Emploi du temps de M. KI (SVT : 5ème A, 4ème A, 3ème A)
            (ki_id, "3ème A", "SVT", "Lundi", "07h00 - 09h00", 1),
            (ki_id, "4ème A", "SVT", "Mardi", "08h00 - 10h00", 2),
            (ki_id, "5ème A", "SVT", "Mercredi", "07h00 - 09h00", 1),
            (ki_id, "3ème A", "SVT", "Jeudi", "10h15 - 11h15", 3),
            (ki_id, "4ème A", "SVT", "Vendredi", "15h00 - 16h00", 5),
        ]
        # Ajouter quelques créneaux pour M. THIOMBIANO (2 matières : HG & ECM) et M. OUÉDRAOGO (MATH)
        cur.execute("SELECT id, matricule FROM enseignants")
        pmap = {r["matricule"]: r["id"] for r in cur.fetchall()}
        if "ENS-003" in pmap:
            edt_seed.extend([
                (pmap["ENS-003"], "3ème A", "HG", "Lundi", "10h15 - 12h15", 3),
                (pmap["ENS-003"], "3ème A", "ECM", "Mercredi", "10h15 - 11h15", 3),
                (pmap["ENS-003"], "4ème A", "HG", "Jeudi", "07h00 - 09h00", 1),
            ])
        if "ENS-001" in pmap:
            edt_seed.extend([
                (pmap["ENS-001"], "3ème A", "MATH", "Mardi", "07h00 - 09h00", 1),
                (pmap["ENS-001"], "Tle D", "MATH", "Jeudi", "07h00 - 10h00", 1),
            ])
        for ens_id, cname, mcode, jour, creneau, ord_c in edt_seed:
            if cname in class_map and mcode in mat_map:
                cur.execute(
                    """INSERT INTO emplois_du_temps (enseignant_id, classe_id, matiere_id, jour, creneau, ordre_creneau, salle)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (ens_id, class_map[cname], mat_map[mcode], jour, creneau, ord_c, salle_map.get(cname, "")),
                )



def _seed_diabo_demo_data(conn):
    cur = conn.cursor()

    profs = [
        ("ENS-001", "M. OUÉDRAOGO Issouf", "M", "+226 70 41 22 10", "Mathématiques", "Fonctionnaire État", 0, 72),
        ("ENS-002", "Mme LOMPO Salimata", "F", "+226 76 18 45 90", "Français", "Fonctionnaire État", 0, 80),
        ("ENS-003", "M. THIOMBIANO Boureima", "M", "+226 71 33 09 84", "Histoire-Géographie & ECM", "Fonctionnaire État", 0, 68),
        ("ENS-004", "M. YONLI Hamadou", "M", "+226 78 52 11 63", "SVT", "Fonctionnaire État", 0, 64),
        ("ENS-005", "M. TINDANO Dieudonné", "M", "+226 70 89 64 12", "Physique-Chimie", "Vacataire APE", 2500, 44),
        ("ENS-006", "Mme KABORÉ Rasmata", "F", "+226 76 90 14 27", "Anglais", "Fonctionnaire État", 0, 66),
        ("ENS-007", "M. COMBARY Souleymane", "M", "+226 75 21 77 38", "EPS", "Vacataire Commune", 2000, 36),
        ("ENS-008", "M. SAWADOGO Adama", "M", "+226 70 15 82 49", "Philosophie & Allemand", "Vacataire APE", 3000, 32),
    ]
    for p in profs:
        cur.execute(
            """INSERT INTO enseignants (matricule, nom_complet, sexe, telephone, specialite, statut, taux_horaire, heures_mois)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            p,
        )

    cur.execute("SELECT id, matricule FROM enseignants")
    prof_map = {r["matricule"]: r["id"] for r in cur.fetchall()}

    classes_seed = [
        ("6ème A", "6ème", "Post-Primaire (1er Cycle)", "Général", "Salle B1", 70, 8000, 5000, prof_map["ENS-002"], 1),
        ("5ème A", "5ème", "Post-Primaire (1er Cycle)", "Général", "Salle B2", 70, 8000, 5000, prof_map["ENS-006"], 2),
        ("4ème A", "4ème", "Post-Primaire (1er Cycle)", "Général", "Salle B3", 65, 8000, 5000, prof_map["ENS-003"], 3),
        ("3ème A", "3ème", "Post-Primaire (1er Cycle)", "Général (BEPC)", "Salle B4", 65, 10000, 5000, prof_map["ENS-001"], 4),
        ("2nde C", "2nde", "Secondaire (2nd Cycle)", "Série C", "Salle L1", 55, 15000, 5000, prof_map["ENS-005"], 5),
        ("1ère D", "1ère", "Secondaire (2nd Cycle)", "Série D", "Salle L2", 55, 15000, 5000, prof_map["ENS-004"], 6),
        ("Tle A4", "Terminale", "Secondaire (2nd Cycle)", "Série A4 (BAC)", "Salle L3", 50, 17500, 5000, prof_map["ENS-008"], 7),
        ("Tle D", "Terminale", "Secondaire (2nd Cycle)", "Série D (BAC)", "Salle L4", 50, 17500, 5000, prof_map["ENS-001"], 8),
    ]
    for c in classes_seed:
        cur.execute(
            """INSERT INTO classes (nom, niveau, cycle, serie, salle, effectif_max, frais_scolarite, frais_ape, prof_principal_id, ordre)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            c,
        )

    cur.execute("SELECT id, nom FROM classes")
    class_map = {r["nom"]: r["id"] for r in cur.fetchall()}

    cur.execute("SELECT id, code FROM matieres")
    mat_map = {r["code"]: r["id"] for r in cur.fetchall()}

    coefs_by_class = {
        "6ème A": [("FR", 5, "ENS-002", 6), ("MATH", 4, "ENS-001", 5), ("ANG", 3, "ENS-006", 4), ("HG", 3, "ENS-003", 3), ("SVT", 2, "ENS-004", 2), ("ECM", 1, "ENS-003", 1), ("EPS", 2, "ENS-007", 2)],
        "5ème A": [("FR", 5, "ENS-002", 6), ("MATH", 4, "ENS-001", 5), ("ANG", 3, "ENS-006", 4), ("HG", 3, "ENS-003", 3), ("SVT", 2, "ENS-004", 2), ("ECM", 1, "ENS-003", 1), ("EPS", 2, "ENS-007", 2)],
        "4ème A": [("FR", 5, "ENS-002", 5), ("MATH", 4, "ENS-001", 5), ("PC", 4, "ENS-005", 4), ("ANG", 3, "ENS-006", 3), ("HG", 3, "ENS-003", 3), ("SVT", 3, "ENS-004", 3), ("ALL", 2, "ENS-008", 3), ("ECM", 1, "ENS-003", 1), ("EPS", 2, "ENS-007", 2)],
        "3ème A": [("FR", 5, "ENS-002", 5), ("MATH", 4, "ENS-001", 5), ("PC", 4, "ENS-005", 4), ("ANG", 3, "ENS-006", 3), ("HG", 3, "ENS-003", 3), ("SVT", 3, "ENS-004", 3), ("ECM", 1, "ENS-003", 1), ("EPS", 2, "ENS-007", 2)],
        "2nde C": [("MATH", 6, "ENS-001", 6), ("PC", 6, "ENS-005", 6), ("SVT", 4, "ENS-004", 4), ("FR", 3, "ENS-002", 4), ("ANG", 3, "ENS-006", 3), ("HG", 3, "ENS-003", 3), ("ECM", 1, "ENS-003", 1), ("EPS", 2, "ENS-007", 2)],
        "1ère D": [("MATH", 5, "ENS-001", 5), ("PC", 5, "ENS-005", 5), ("SVT", 5, "ENS-004", 5), ("FR", 3, "ENS-002", 4), ("PHILO", 2, "ENS-008", 3), ("HG", 3, "ENS-003", 3), ("ANG", 2, "ENS-006", 3), ("EPS", 2, "ENS-007", 2)],
        "Tle A4": [("PHILO", 5, "ENS-008", 6), ("FR", 5, "ENS-002", 5), ("ANG", 4, "ENS-006", 4), ("HG", 4, "ENS-003", 4), ("ALL", 3, "ENS-008", 3), ("MATH", 2, "ENS-001", 3), ("SVT", 2, "ENS-004", 2), ("EPS", 2, "ENS-007", 2)],
        "Tle D":  [("MATH", 5, "ENS-001", 6), ("PC", 5, "ENS-005", 6), ("SVT", 5, "ENS-004", 6), ("FR", 3, "ENS-002", 3), ("PHILO", 2, "ENS-008", 3), ("HG", 3, "ENS-003", 3), ("ANG", 2, "ENS-006", 2), ("EPS", 2, "ENS-007", 2)],
    }

    for cname, items in coefs_by_class.items():
        cid = class_map[cname]
        for mcode, coef, pmat, vh in items:
            mid = mat_map[mcode]
            cur.execute(
                """INSERT INTO classe_matieres (classe_id, matiere_id, coefficient, enseignant_id, volume_horaire)
                   VALUES (?, ?, ?, ?, ?)""",
                (cid, mid, coef, prof_map[pmat], vh),
            )
            nb_d = 1 if mcode == "ECM" else (3 if mcode in ("MATH", "FR") else 2)
            h_comp = 0 if mcode == "ECM" else 1
            cur.execute(
                """INSERT INTO config_eval_trimestre (classe_id, matiere_id, trimestre, nb_devoirs, has_compo)
                   VALUES (?, ?, 1, ?, ?)""",
                (cid, mid, nb_d, h_comp),
            )

    annexes_std = json.dumps([
        {"code": "APE", "designation": "Cotisation APE", "montant": 5000},
        {"code": "CARTE", "designation": "Carte d'identité scolaire & Photo", "montant": 1000},
        {"code": "MACARON", "designation": "Macaron / Écusson du Collège", "montant": 500},
    ], ensure_ascii=False)
    annexes_exam = json.dumps([
        {"code": "APE", "designation": "Cotisation APE", "montant": 5000},
        {"code": "CARTE", "designation": "Carte d'identité scolaire & Photo", "montant": 1000},
        {"code": "EXAMEN", "designation": "Frais de dossier Examen / Blancs (3e & Tle)", "montant": 3500},
    ], ensure_ascii=False)

    eleves_seed = [
        ("CEGD-2026-0001", "BF-IUE-88410", "LOMPO", "Wendyam Clarisse", "F", "2011-04-12", "Diabo", "3ème A", "Nouveau", "Affecté État", 0, "LOMPO Moussa", "+226 70 32 14 55", "Diabo Secteur 1", "2026-09-18", 10000, annexes_exam, 19500),
        ("CEGD-2026-0002", "BF-IUE-88411", "THIOMBIANO", "Yempabou Cédric", "M", "2010-11-03", "Fada N'Gourma", "3ème A", "Nouveau", "Affecté État", 0, "THIOMBIANO Ardjouma", "+226 76 44 81 20", "Diabo Centre", "2026-09-18", 10000, annexes_exam, 19500),
        ("CEGD-2026-0003", "BF-IUE-88412", "YONLI", "Bénéwendé Nadège", "F", "2011-07-25", "Diabo", "3ème A", "Nouveau", "Recruté Complémentaire", 0, "YONLI Taladi", "+226 71 19 60 33", "Tangaye (Diabo)", "2026-09-20", 25000, annexes_exam, 34500),
        ("CEGD-2026-0004", "BF-IUE-88413", "OUÉDRAOGO", "Abdoul Aziz", "M", "2010-02-19", "Koupéla", "3ème A", "Redoublant", "Affecté État", 1, "OUÉDRAOGO Rasmané", "+226 78 05 92 41", "Diabo Secteur 2", "2026-09-21", 10000, annexes_exam, 19500),
        ("CEGD-2026-0005", "BF-IUE-88414", "TINDANO", "Pougouni Estelle", "F", "2011-09-08", "Diabo", "3ème A", "Nouveau", "Affecté État", 0, "TINDANO Yamba", "+226 70 67 23 18", "Lantaogo (Diabo)", "2026-09-22", 10000, annexes_exam, 19500),
        ("CEGD-2026-0006", "BF-IUE-88415", "COMBARY", "Soumaïla", "M", "2010-06-30", "Matiacoali", "3ème A", "Transféré", "Affecté État", 1, "COMBARY Hamidou", "+226 76 58 30 09", "Diabo Secteur 3", "2026-09-25", 10000, annexes_exam, 19500),
        ("CEGD-2026-0007", "BF-IUE-91201", "OUOBA", "Balkissa", "F", "2014-03-14", "Diabo", "6ème A", "Nouveau", "Affecté État", 0, "OUOBA Djakaridja", "+226 70 11 48 72", "Diabo Centre", "2026-09-16", 8000, annexes_std, 14500),
        ("CEGD-2026-0008", "BF-IUE-91202", "KABORÉ", "Kiswendsida Kévin", "M", "2014-08-21", "Diabo", "6ème A", "Nouveau", "Affecté État", 0, "KABORÉ Désiré", "+226 76 83 29 15", "Diabo Secteur 1", "2026-09-16", 8000, annexes_std, 14500),
        ("CEGD-2026-0009", "BF-IUE-91203", "TANKOANO", "Diassibo Mariam", "F", "2013-12-05", "Tibga", "6ème A", "Nouveau", "Recruté Complémentaire", 0, "TANKOANO Larba", "+226 71 40 52 88", "Diabo", "2026-09-19", 20000, annexes_std, 26500),
        ("CEGD-2026-0010", "BF-IUE-90115", "IDANI", "Ousmane", "M", "2013-05-17", "Diabo", "5ème A", "Nouveau", "Affecté État", 0, "IDANI Boubacar", "+226 70 94 12 66", "Diabo", "2026-09-17", 8000, annexes_std, 14500),
        ("CEGD-2026-0011", "BF-IUE-89504", "SAWADOGO", "Nématou", "F", "2012-01-28", "Diabo", "4ème A", "Nouveau", "Affecté État", 0, "SAWADOGO Karim", "+226 78 33 71 04", "Diabo Secteur 2", "2026-09-19", 8000, annexes_std, 14500),
        ("CEGD-2026-0012", "BF-IUE-86320", "LOMPO", "Bendi Rodrigue", "M", "2009-10-11", "Diabo", "2nde C", "Nouveau", "Affecté État", 0, "LOMPO Moussa", "+226 70 32 14 55", "Diabo Secteur 1", "2026-09-23", 15000, annexes_std, 21500),
        ("CEGD-2026-0013", "BF-IUE-85109", "THIOMBIANO", "Aïcha", "F", "2008-06-15", "Fada N'Gourma", "1ère D", "Nouveau", "Affecté État", 0, "THIOMBIANO Salif", "+226 76 12 98 43", "Diabo Centre", "2026-09-24", 15000, annexes_std, 21500),
        ("CEGD-2026-0014", "BF-IUE-84022", "YONLI", "Parfait", "M", "2007-04-02", "Diabo", "Tle A4", "Nouveau", "Affecté État", 0, "YONLI Michel", "+226 70 77 35 19", "Diabo", "2026-09-24", 17500, annexes_exam, 27000),
        ("CEGD-2026-0015", "BF-IUE-84045", "COMPAORÉ", "Fati Prisca", "F", "2007-09-23", "Ouagadougou", "Tle D", "Nouveau", "Recruté Complémentaire", 0, "COMPAORÉ Norbert", "+226 70 50 61 80", "Diabo Centre", "2026-09-25", 35000, annexes_exam, 44500),
    ]

    for e in eleves_seed:
        cur.execute(
            """INSERT INTO eleves (
                matricule, iue, nom, prenom, sexe, date_naissance, lieu_naissance, classe_id,
                statut_pedagogique, regime_tarifaire, est_edi, parent_nom, parent_telephone,
                parent_localite, date_inscription, frais_scolarite_du, frais_annexes_json, total_frais_du
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                e[0], e[1], e[2].upper(), e[3], e[4], e[5], e[6], class_map[e[7]],
                e[8], e[9], e[10], e[11], e[12], e[13], e[14], e[15], e[16], e[17],
            ),
        )

    cur.execute("SELECT id, matricule, classe_id FROM eleves")
    eleve_map = {r["matricule"]: (r["id"], r["classe_id"]) for r in cur.fetchall()}

    notes_3e = {
        "CEGD-2026-0001": {
            "FR": ("15", "16", "14", "16", 0),
            "MATH": ("17", "16", "18", "17.5", 0),
            "PC": ("15.5", "16.5", "", "16", 0),
            "ANG": ("14", "15", "", "15", 0),
            "HG": ("16", "15", "", "15.5", 0),
            "SVT": ("16", "17", "", "16", 0),
            "ECM": ("17", "", "", "", 0),
            "EPS": ("15", "16", "", "15.5", 0),
        },
        "CEGD-2026-0002": {
            "FR": ("13", "12", "14", "13", 0),
            "MATH": ("14", "AJ", "12", "15", 0),
            "PC": ("13", "14", "", "12", 0),
            "ANG": ("12", "11", "", "13", 0),
            "HG": ("14", "13", "", "14", 0),
            "SVT": ("13", "15", "", "13", 0),
            "ECM": ("15", "", "", "", 0),
            "EPS": ("16", "17", "", "16.5", 0),
        },
        "CEGD-2026-0003": {
            "FR": ("14", "13", "15", "14", 0),
            "MATH": ("12", "13", "11", "12", 0),
            "PC": ("11", "13", "", "12", 0),
            "ANG": ("15", "14", "", "16", 0),
            "HG": ("13", "14", "", "13.5", 0),
            "SVT": ("14", "12", "", "13", 0),
            "ECM": ("14", "", "", "", 0),
            "EPS": ("", "", "", "", 1),
        },
        "CEGD-2026-0004": {
            "FR": ("12", "ANJ", "12", "11", 0),
            "MATH": ("10", "11", "9", "10", 0),
            "PC": ("9", "11", "", "10", 0),
            "ANG": ("10", "9", "", "11", 0),
            "HG": ("11", "12", "", "10.5", 0),
            "SVT": ("10", "12", "", "11", 0),
            "ECM": ("12", "", "", "", 0),
            "EPS": ("14", "15", "", "14.5", 0),
        },
        "CEGD-2026-0005": {
            "FR": ("11", "12", "10", "12", 0),
            "MATH": ("15", "AJ", "AJ", "13", 0),
            "PC": ("12", "11", "", "12.5", 0),
            "ANG": ("13", "12", "", "11.5", 0),
            "HG": ("12", "13", "", "12.5", 0),
            "SVT": ("11", "13", "", "12", 0),
            "ECM": ("13", "", "", "", 0),
            "EPS": ("13", "14", "", "13.5", 0),
        },
        "CEGD-2026-0006": {
            "FR": ("6", "5", "7", "6", 0),
            "MATH": ("7", "ANJ", "8", "6", 0),
            "PC": ("6", "7", "", "6.5", 0),
            "ANG": ("7", "6", "", "6.5", 0),
            "HG": ("7", "8", "", "6.5", 0),
            "SVT": ("6", "7", "", "6.5", 0),
            "ECM": ("8", "", "", "", 0),
            "EPS": ("10", "11", "", "10.5", 0),
        },
    }

    now_str = "2026-11-28 10:30"
    for mat_eleve, sub_dict in notes_3e.items():
        eid, cid = eleve_map[mat_eleve]
        for mcode, (d1, d2, d3, comp, disp) in sub_dict.items():
            cur.execute(
                """INSERT INTO notes (eleve_id, classe_id, matiere_id, trimestre, devoir1, devoir2, devoir3, composition, dispense, updated_at)
                   VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?)""",
                (eid, cid, mat_map[mcode], d1, d2, d3, comp, disp, now_str),
            )

    # Par défaut, RAS => Conduite 'Bonne' lorsque la vie scolaire ne signale rien !
    vs_seed = [
        ("CEGD-2026-0001", 1, 0, 0, 0, "RAS", ""),
        ("CEGD-2026-0002", 1, 4, 0, 1, "RAS", ""),
        ("CEGD-2026-0003", 1, 2, 0, 0, "RAS", ""),
        ("CEGD-2026-0004", 1, 0, 6, 3, "Passable", "Absence non justifiée au devoir de Français"),
        ("CEGD-2026-0005", 1, 8, 0, 0, "RAS", ""),
        ("CEGD-2026-0006", 1, 2, 4, 2, "RAS", ""),
    ]
    for mat_e, trim, aj_h, anj_h, ret, cond_st, sanc in vs_seed:
        eid, _ = eleve_map[mat_e]
        cur.execute(
            """INSERT INTO vie_scolaire (eleve_id, trimestre, absences_justifiees_h, absences_non_justifiees_h, retards, conduite_statut, sanctions)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (eid, trim, aj_h, anj_h, ret, cond_st, sanc),
        )

    paiements_seed = [
        ("REC-2026-0001", "CEGD-2026-0001", 19500, "2026-10-02", "Inscription + Cotisation APE + Frais BEPC (Soldé)", "Espèces", ""),
        ("REC-2026-0002", "CEGD-2026-0002", 15000, "2026-10-03", "Inscription + Cotisation APE (Acompte)", "Orange Money", "OM-261003-8841"),
        ("REC-2026-0003", "CEGD-2026-0003", 20000, "2026-10-05", "1ère Tranche Scolarité + APE", "Moov Money", "MM-261005-1192"),
        ("REC-2026-0004", "CEGD-2026-0007", 14500, "2026-10-08", "Inscription 6ème + APE + Carte & Macaron", "Espèces", ""),
        ("REC-2026-0005", "CEGD-2026-0008", 10000, "2026-10-12", "Acompte Inscription & APE", "Espèces", ""),
        ("REC-2026-0006", "CEGD-2026-0012", 21500, "2026-10-18", "Inscription 2nde C + APE + Carte (Soldé)", "Orange Money", "OM-261018-5520"),
        ("REC-2026-0007", "CEGD-2026-0014", 20000, "2026-11-04", "Inscription Tle A4 + APE", "Espèces", ""),
        ("REC-2026-0008", "CEGD-2026-0015", 30000, "2026-11-15", "1ère Tranche Tle D + APE + Examen", "Orange Money", "OM-261115-9034"),
        ("REC-2026-0009", "CEGD-2026-0009", 15000, "2026-11-26", "1er Versement 6ème A", "Espèces", ""),
        ("REC-2026-0010", "CEGD-2026-0011", 14500, "2026-12-02", "Règlement complet Inscription 4ème A & APE", "Espèces", ""),
    ]
    for rec_no, mat_e, mnt, dt_p, lib, mode, ref in paiements_seed:
        eid, _ = eleve_map[mat_e]
        cur.execute(
            """INSERT INTO paiements (numero_recu, eleve_id, montant, date_paiement, libelle, mode_paiement, reference, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (rec_no, eid, mnt, dt_p, lib, mode, ref, dt_p + " 09:15"),
        )

    depenses_seed = [
        ("DEP-2026-001", "2026-10-10", "Pédagogie & Fournitures", "Achat cartons de craies blanches/couleurs et registres d'appel", "Papeterie Moderne Fada", 32500, "Espèces"),
        ("DEP-2026-002", "2026-11-05", "Examens & Devoirs", "Rames de papier A4 & reprographie devoirs du 1er trimestre", "Imprimerie du Gourma", 48000, "Orange Money"),
        ("DEP-2026-003", "2026-11-22", "Entretien & Fonctionnement", "Réparation tables-bancs Salle B3 et serrures", "Atelier Menuiserie Diabo", 25000, "Espèces"),
    ]
    for dep in depenses_seed:
        cur.execute(
            """INSERT INTO depenses (reference_piece, date_depense, categorie, designation, beneficiaire, montant, mode_reglement)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            dep,
        )

    cur.execute(
        "INSERT INTO journal_audit (horodatage, utilisateur, action, details) VALUES (?, ?, ?, ?)",
        ("2026-12-02 08:00:00", "Système", "INITIALISATION", "Initialisation de la base locale du CEG de Diabo (DPEPS Gourma · Région de l'Est)."),
    )


if __name__ == "__main__":
    init_db(seed_demo=True)
    print("Base initialisée avec succès :", DB_PATH)
