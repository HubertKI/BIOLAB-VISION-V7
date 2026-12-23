# -*- coding: utf-8 -*-
"""
Tests du contrôle d'intégrité périodique en fonctionnement (v7.13) : server._run_periodic_integrity_check.
Sur une base saine, aucune alerte n'est créée. Sur une base corrompue mais encore ouvrable en écriture,
une alerte CRITIQUE est déposée pour le Directeur (table alertes_securite).
"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TMP_ROOT = tempfile.mkdtemp(prefix="biolab_integrite_tests_")
os.environ["BIOLAB_DATA_DIR"] = os.path.join(_TMP_ROOT, "central")
os.environ["NO_BROWSER"] = "1"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import db_init  # noqa: E402
import server  # noqa: E402

_REAL_DATA_DIR = os.path.join(ROOT, "data")
assert not os.path.abspath(db_init.DB_PATH).startswith(_REAL_DATA_DIR), "Sécurité : les tests ne doivent jamais toucher la base réelle"

_COUNTER = [0]


def tearDownModule():
    shutil.rmtree(_TMP_ROOT, ignore_errors=True)


def _make_db(seed_demo=True):
    _COUNTER[0] += 1
    d = os.path.join(_TMP_ROOT, f"db{_COUNTER[0]}")
    os.makedirs(d, exist_ok=True)
    db_init.DB_DIR = d
    db_init.BACKUP_DIR = os.path.join(d, "backups")
    db_init.DB_PATH = os.path.join(d, "ceg_diabo.db")
    db_init.init_db(seed_demo=seed_demo)
    conn = db_init.get_connection()
    server.run_versioned_migrations(conn)
    conn.close()
    # server.py importe DB_PATH par valeur au chargement du module : on le resynchronise
    # explicitement, sinon _run_periodic_integrity_check continuerait de viser l'ancien chemin.
    server.DB_PATH = db_init.DB_PATH
    return db_init.DB_PATH


def _count_active_alerts():
    conn = db_init.get_connection()
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "alertes_securite" not in tables:
            return 0
        return conn.execute("SELECT COUNT(*) FROM alertes_securite WHERE acquittee = 0").fetchone()[0]
    finally:
        conn.close()


class TestIntegritePeriodique(unittest.TestCase):
    def test_base_saine_aucune_alerte(self):
        _make_db()
        server._run_periodic_integrity_check()
        self.assertEqual(_count_active_alerts(), 0)

    def test_base_corrompue_mais_ouvrable_declenche_alerte(self):
        db_path = _make_db()
        # Corruption logique détectable par PRAGMA integrity_check, sans empêcher l'ouverture en écriture :
        # on casse une page de données réelle plutôt que l'en-tête ou la fin du fichier.
        with open(db_path, "r+b") as f:
            f.seek(4096 * 3)
            f.write(b"\xff" * 200)
        server._run_periodic_integrity_check()
        self.assertEqual(_count_active_alerts(), 1)
        conn = db_init.get_connection()
        try:
            row = conn.execute(
                "SELECT categorie, niveau FROM alertes_securite WHERE acquittee = 0"
            ).fetchone()
            self.assertEqual(row["categorie"], "INTEGRITE_BASE")
            self.assertEqual(row["niveau"], "CRITIQUE")
        finally:
            conn.close()

    def test_fonction_ne_leve_jamais_sur_fichier_illisible(self):
        """Robustesse : même si la base est totalement illisible, la fonction ne doit jamais planter l'appelant."""
        conn = _try_make_unreadable_db()
        try:
            server._run_periodic_integrity_check()
        except Exception as exc:
            self.fail(f"_run_periodic_integrity_check a levé une exception au lieu de l'absorber : {exc}")


def _try_make_unreadable_db():
    db_path = _make_db()
    with open(db_path, "wb") as f:
        f.write(b"CECI N'EST PAS UNE BASE SQLITE")


if __name__ == "__main__":
    unittest.main()
