# -*- coding: utf-8 -*-
"""
Tests du tableau de bord santé système (v7.13) : espace disque disponible ajouté à
build_technical_health_status, en plus des indicateurs déjà existants (intégrité, sauvegardes,
migrations, volumétrie).
"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TMP_ROOT = tempfile.mkdtemp(prefix="biolab_sante_tests_")
os.environ["BIOLAB_DATA_DIR"] = os.path.join(_TMP_ROOT, "central")
os.environ["NO_BROWSER"] = "1"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import db_init  # noqa: E402
import server  # noqa: E402
from core import audit as audit_mod  # noqa: E402
from core.audit import build_technical_health_status  # noqa: E402

_REAL_DATA_DIR = os.path.join(ROOT, "data")
assert not os.path.abspath(db_init.DB_PATH).startswith(_REAL_DATA_DIR), "Sécurité : les tests ne doivent jamais toucher la base réelle"


def tearDownModule():
    shutil.rmtree(_TMP_ROOT, ignore_errors=True)


def _make_db():
    d = os.path.join(_TMP_ROOT, "db1")
    os.makedirs(d, exist_ok=True)
    db_init.DB_DIR = d
    db_init.BACKUP_DIR = os.path.join(d, "backups")
    db_init.DB_PATH = os.path.join(d, "ceg_diabo.db")
    db_init.init_db(seed_demo=True)
    conn = db_init.get_connection()
    server.run_versioned_migrations(conn)
    # core.audit importe DB_PATH/BACKUP_DIR par valeur au chargement du module : on les
    # resynchronise explicitement sur le dossier de test, sinon build_technical_health_status
    # continuerait de pointer vers le DB_PATH calculé au tout premier import (jamais créé ici).
    audit_mod.DB_PATH = db_init.DB_PATH
    audit_mod.BACKUP_DIR = db_init.BACKUP_DIR
    return conn


class TestSanteSysteme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = _make_db()
        cls.et = build_technical_health_status(cls.conn)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_espace_disque_present_et_coherent(self):
        self.assertIsNotNone(self.et["disk_free_mb"])
        self.assertIsNotNone(self.et["disk_total_mb"])
        self.assertGreater(self.et["disk_total_mb"], 0)
        self.assertGreaterEqual(self.et["disk_free_mb"], 0)
        self.assertLessEqual(self.et["disk_free_mb"], self.et["disk_total_mb"])

    def test_pourcentage_disque_coherent(self):
        attendu = round(100.0 * self.et["disk_free_mb"] / self.et["disk_total_mb"], 1)
        self.assertAlmostEqual(self.et["disk_free_pct"], attendu, delta=1.0)

    def test_disk_low_false_sur_sandbox_normal(self):
        # Le bac à sable de test dispose toujours de largement plus de 200 Mo libres.
        self.assertFalse(self.et["disk_low"])

    def test_indicateurs_existants_toujours_presents(self):
        for key in ("integrity_check", "quick_check", "db_size_kb", "backups_count", "migrations", "v6_17_tables_preserved"):
            self.assertIn(key, self.et)


if __name__ == "__main__":
    unittest.main()
