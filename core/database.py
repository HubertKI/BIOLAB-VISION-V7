"""
BIOLAB NEBULA 7.0 — Core Database & Versioned Non-Destructive Migrations
Respecte strictement la Règle Technique n°2 (Section 8) :
Aucune modification destructive des 17 tables v6.0 ; migrations versionnées et réversibles.
"""

import os
import sqlite3
from datetime import datetime

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("BIOLAB_DATA_DIR") or os.path.join(ROOT_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "ceg_diabo.db")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")

# Liste canonique des 17 tables historiques v6.0 préservées à l'identique
V6_CANONICAL_TABLES = (
    "classe_matieres",
    "classes",
    "config_eval_trimestre",
    "depenses",
    "eleves",
    "emplois_du_temps",
    "enseignants",
    "journal_audit",
    "journal_synchronisations",
    "matieres",
    "notes",
    "paiements",
    "parametres",
    "sessions",
    "trimestres_verrouilles",
    "utilisateurs",
    "vie_scolaire",
)

# Migrations additives versionnées & réversibles pour BIOLAB NEBULA 7.0
VERSIONED_MIGRATIONS = [
    {
        "version": "7.1.0",
        "description": "Ajout non destructif des tables clotures_financieres et archives_documentaires (Espaces 04 Finances & 05 Documents)",
        "up_sql": """
            CREATE TABLE IF NOT EXISTS clotures_financieres (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reference TEXT UNIQUE NOT NULL,
                periode_debut TEXT NOT NULL,
                periode_fin TEXT NOT NULL,
                total_recettes INTEGER NOT NULL DEFAULT 0,
                total_depenses INTEGER NOT NULL DEFAULT 0,
                solde_theorique INTEGER NOT NULL DEFAULT 0,
                solde_physique INTEGER NOT NULL DEFAULT 0,
                ecart INTEGER NOT NULL DEFAULT 0,
                observations TEXT DEFAULT '',
                cree_par TEXT NOT NULL,
                statut TEXT NOT NULL DEFAULT 'Validée',
                cree_le TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS archives_documentaires (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reference_doc TEXT UNIQUE NOT NULL,
                type_document TEXT NOT NULL,
                titre TEXT NOT NULL,
                concerne_label TEXT DEFAULT '',
                classe_nom TEXT DEFAULT '',
                annee_scolaire TEXT DEFAULT '',
                contenu_html TEXT NOT NULL,
                cree_par TEXT NOT NULL,
                cree_par_role TEXT NOT NULL,
                cree_le TEXT NOT NULL
            );
        """,
        "rollback_sql": """
            DROP TABLE IF EXISTS archives_documentaires;
            DROP TABLE IF EXISTS clotures_financieres;
        """,
    },
    {
        "version": "7.2.0",
        "description": "Ajout non destructif de la table photos_eleves (Photos d'identité hors-ligne pour dossiers & cartes scolaires)",
        "up_sql": """
            CREATE TABLE IF NOT EXISTS photos_eleves (
                eleve_id INTEGER PRIMARY KEY,
                photo_data_uri TEXT NOT NULL,
                updated_by TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """,
        "rollback_sql": """
            DROP TABLE IF EXISTS photos_eleves;
        """,
    },
    {
        "version": "7.3.0",
        "description": "Ajout non destructif des tables examens_candidats (BEPC/BAC & Orientation) et billets_vie_scolaire (Billets d'entrée & Convocations parents)",
        "up_sql": """
            CREATE TABLE IF NOT EXISTS examens_candidats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                eleve_id INTEGER NOT NULL,
                annee_scolaire TEXT NOT NULL,
                type_examen TEXT NOT NULL,
                numero_pv TEXT DEFAULT '',
                centre_examen TEXT DEFAULT 'Centre du CEG de Diabo',
                aptitude_eps TEXT DEFAULT 'Apte',
                voeu_orientation_1 TEXT DEFAULT '',
                voeu_orientation_2 TEXT DEFAULT '',
                avis_conseil_orientation TEXT DEFAULT '',
                note_2nd_tour_ecrit1 REAL,
                note_2nd_tour_ecrit2 REAL,
                mis_a_jour_par TEXT DEFAULT '',
                mis_a_jour_le TEXT DEFAULT '',
                UNIQUE(eleve_id, annee_scolaire, type_examen)
            );
            CREATE TABLE IF NOT EXISTS billets_vie_scolaire (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reference_billet TEXT UNIQUE NOT NULL,
                eleve_id INTEGER NOT NULL,
                annee_scolaire TEXT NOT NULL,
                trimestre INTEGER NOT NULL DEFAULT 1,
                type_billet TEXT NOT NULL,
                date_evenement TEXT NOT NULL,
                motif TEXT NOT NULL,
                decision_censorat TEXT DEFAULT '',
                date_rdv_parent TEXT DEFAULT '',
                cree_par TEXT NOT NULL,
                cree_le TEXT NOT NULL
            );
        """,
        "rollback_sql": """
            DROP TABLE IF EXISTS billets_vie_scolaire;
            DROP TABLE IF EXISTS examens_candidats;
        """,
    },
    {
        "version": "7.4.0",
        "description": "Durcissement sécurité v7.4 : anti-bruteforce (auth_tentatives) et alertes critiques Directeur (alertes_securite)",
        "up_sql": """
            CREATE TABLE IF NOT EXISTS auth_tentatives (
                cle TEXT PRIMARY KEY,
                echecs INTEGER NOT NULL DEFAULT 0,
                bloque_jusqu_a TEXT DEFAULT '',
                derniere_ip TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS alertes_securite (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                horodatage TEXT NOT NULL,
                niveau TEXT NOT NULL DEFAULT 'CRITIQUE',
                categorie TEXT NOT NULL,
                message TEXT NOT NULL,
                ip_source TEXT DEFAULT '',
                utilisateur TEXT DEFAULT '',
                acquittee INTEGER NOT NULL DEFAULT 0
            );
        """,
        "rollback_sql": """
            DROP TABLE IF EXISTS alertes_securite;
            DROP TABLE IF EXISTS auth_tentatives;
        """,
    },
]

# v7.5 « Les Petits Plus » : migration additive (tables nouvelles uniquement, aucune table v6.0 modifiée)
from core.petits_plus import MIGRATION_750, ensure_v75_defaults  # noqa: E402

VERSIONED_MIGRATIONS.append(MIGRATION_750)

# v7.8 « Pilotage » : historique structuré des modifications (table nouvelle uniquement)
from core.pilotage import MIGRATION_780, ensure_v78_defaults  # noqa: E402

VERSIONED_MIGRATIONS.append(MIGRATION_780)

# v7.9 « Vie scolaire renforcée » : retraits de points, alerte Abandon, besoins particuliers
from core.vie_scolaire_plus import MIGRATION_790, ensure_v79_defaults  # noqa: E402

VERSIONED_MIGRATIONS.append(MIGRATION_790)

# v7.10 « Cahier de textes numérique » : programme de référence et journal des séances
from core.cahier_textes import MIGRATION_7100  # noqa: E402

VERSIONED_MIGRATIONS.append(MIGRATION_7100)

# v7.11 « Rattrapage ciblé » : séances de rattrapage rattachées à un chapitre du programme
from core.rattrapage import MIGRATION_7110  # noqa: E402

VERSIONED_MIGRATIONS.append(MIGRATION_7110)

# v7.12 « Appairage QR » : jetons d'appairage à usage unique pour connecter un téléphone
from core.qr_pairing import MIGRATION_7120  # noqa: E402

VERSIONED_MIGRATIONS.append(MIGRATION_7120)


def get_db_connection(db_path=None):
    target = db_path or DB_PATH
    conn = sqlite3.connect(target, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 10000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def open_readonly_db(db_file_path):
    uri_ro = f"file:{os.path.abspath(db_file_path)}?mode=ro"
    conn = sqlite3.connect(uri_ro, uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    return conn


def run_versioned_migrations(conn):
    """Applique les migrations additives non destructives et consigne leur SQL de rollback."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL,
            description TEXT NOT NULL,
            rollback_sql TEXT NOT NULL
        )
        """
    )
    applied = {
        r[0] for r in conn.execute("SELECT version FROM schema_migrations").fetchall()
    }
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    newly_applied = []
    for mig in VERSIONED_MIGRATIONS:
        ver = mig["version"]
        if ver not in applied:
            conn.executescript(mig["up_sql"])
            conn.execute(
                "INSERT OR IGNORE INTO schema_migrations (version, applied_at, description, rollback_sql) VALUES (?, ?, ?, ?)",
                (ver, now_s, mig["description"], mig["rollback_sql"].strip()),
            )
            newly_applied.append(ver)
    # Paramètres et verrous par défaut v7.5 (INSERT OR IGNORE : aucune valeur existante n'est écrasée)
    try:
        ensure_v75_defaults(conn)
        ensure_v78_defaults(conn)
        ensure_v79_defaults(conn)
        conn.commit()
    except sqlite3.OperationalError:
        pass
    if newly_applied:
        conn.commit()
    return newly_applied


def list_applied_migrations(conn):
    try:
        rows = conn.execute(
            "SELECT version, applied_at, description FROM schema_migrations ORDER BY version ASC"
        ).fetchall()
        return [dict(r) for r in rows]
    except Exception:
        return []
