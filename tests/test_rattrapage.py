# -*- coding: utf-8 -*-
"""
Tests du rattrapage ciblé par compétence/chapitre (v7.11) : séances de rattrapage rattachées
à un chapitre du cahier de textes, suivi individuel des résultats des élèves concernés.
"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TMP_ROOT = tempfile.mkdtemp(prefix="biolab_rattrapage_tests_")
os.environ["BIOLAB_DATA_DIR"] = os.path.join(_TMP_ROOT, "central")
os.environ["NO_BROWSER"] = "1"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import db_init  # noqa: E402
import server  # noqa: E402
from core import cahier_textes as ct  # noqa: E402
from core import rattrapage as rtg  # noqa: E402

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
    return conn


def _classe_avec_notes(conn):
    row = conn.execute(
        "SELECT classe_id, matiere_id, trimestre FROM notes GROUP BY classe_id, matiere_id, trimestre "
        "ORDER BY COUNT(*) DESC LIMIT 1"
    ).fetchone()
    return row["classe_id"], row["matiere_id"], row["trimestre"]


class TestCandidatsRattrapage(unittest.TestCase):
    def test_candidats_sont_sous_la_moyenne(self):
        conn = _make_db()
        cid, mid, trim = _classe_avec_notes(conn)
        candidats = rtg.list_candidats_rattrapage(conn, cid, mid, trim)
        for c in candidats:
            self.assertLess(c["moyenne"], 10.0)
        conn.close()


class TestCycleRattrapage(unittest.TestCase):
    def test_rattrapage_sans_chapitre_refuse(self):
        conn = _make_db()
        cid, mid, trim = _classe_avec_notes(conn)
        eleve_id = conn.execute(
            "SELECT eleve_id FROM notes WHERE classe_id=? AND matiere_id=? AND trimestre=? LIMIT 1", (cid, mid, trim)
        ).fetchone()["eleve_id"]
        with self.assertRaises(ValueError):
            rtg.create_rattrapage(conn, cid, mid, None, trim, "2026-10-01", "Objectif", [eleve_id], "Test")
        conn.close()

    def test_rattrapage_sans_eleve_refuse(self):
        conn = _make_db()
        cid, mid, trim = _classe_avec_notes(conn)
        cid_ch = ct.add_chapitre(conn, cid, mid, "Chapitre test", 2, None, "Test")
        conn.commit()
        with self.assertRaises(ValueError):
            rtg.create_rattrapage(conn, cid, mid, cid_ch, trim, "2026-10-01", "Objectif", [], "Test")
        conn.close()

    def test_cycle_complet(self):
        conn = _make_db()
        cid, mid, trim = _classe_avec_notes(conn)
        eleve_id = conn.execute(
            "SELECT eleve_id FROM notes WHERE classe_id=? AND matiere_id=? AND trimestre=? LIMIT 1", (cid, mid, trim)
        ).fetchone()["eleve_id"]
        cid_ch = ct.add_chapitre(conn, cid, mid, "Les fractions", 2, None, "Test")
        conn.commit()

        rid = rtg.create_rattrapage(conn, cid, mid, cid_ch, trim, "2026-10-15", "Revoir les bases", [eleve_id], "M. Test")
        conn.commit()

        rattrapages = rtg.list_rattrapages(conn, cid, mid)
        self.assertEqual(len(rattrapages), 1)
        self.assertEqual(rattrapages[0]["chapitre_titre"], "Les fractions")
        self.assertEqual(rattrapages[0]["nb_eleves"], 1)
        self.assertEqual(rattrapages[0]["nb_acquis"], 0)

        detail = rtg.get_rattrapage_detail(conn, rid)
        self.assertEqual(len(detail["eleves"]), 1)
        self.assertEqual(detail["eleves"][0]["resultat"], "Non évalué")

        rtg.update_resultat_eleve(conn, rid, eleve_id, True, "Acquis", "Bonne participation")
        conn.commit()
        detail = rtg.get_rattrapage_detail(conn, rid)
        self.assertEqual(detail["eleves"][0]["resultat"], "Acquis")
        self.assertEqual(detail["eleves"][0]["present"], 1)
        self.assertEqual(detail["eleves"][0]["observation"], "Bonne participation")

        rattrapages = rtg.list_rattrapages(conn, cid, mid)
        self.assertEqual(rattrapages[0]["nb_acquis"], 1)
        conn.close()

    def test_resultat_invalide_replie_sur_non_evalue(self):
        conn = _make_db()
        cid, mid, trim = _classe_avec_notes(conn)
        eleve_id = conn.execute(
            "SELECT eleve_id FROM notes WHERE classe_id=? AND matiere_id=? AND trimestre=? LIMIT 1", (cid, mid, trim)
        ).fetchone()["eleve_id"]
        cid_ch = ct.add_chapitre(conn, cid, mid, "Chapitre test", 1, None, "Test")
        rid = rtg.create_rattrapage(conn, cid, mid, cid_ch, trim, "2026-10-01", "", [eleve_id], "Test")
        conn.commit()
        rtg.update_resultat_eleve(conn, rid, eleve_id, True, "Valeur Inconnue", "")
        conn.commit()
        detail = rtg.get_rattrapage_detail(conn, rid)
        self.assertEqual(detail["eleves"][0]["resultat"], "Non évalué")
        conn.close()

    def test_suppression_rattrapage_supprime_les_resultats(self):
        conn = _make_db()
        cid, mid, trim = _classe_avec_notes(conn)
        eleve_id = conn.execute(
            "SELECT eleve_id FROM notes WHERE classe_id=? AND matiere_id=? AND trimestre=? LIMIT 1", (cid, mid, trim)
        ).fetchone()["eleve_id"]
        cid_ch = ct.add_chapitre(conn, cid, mid, "Chapitre à supprimer", 1, None, "Test")
        rid = rtg.create_rattrapage(conn, cid, mid, cid_ch, trim, "2026-10-01", "", [eleve_id], "Test")
        conn.commit()
        rtg.supprimer_rattrapage(conn, rid)
        conn.commit()
        self.assertIsNone(rtg.get_rattrapage_detail(conn, rid))
        self.assertEqual(
            conn.execute("SELECT COUNT(*) FROM rattrapage_eleves WHERE rattrapage_id = ?", (rid,)).fetchone()[0], 0
        )
        conn.close()

    def test_classe_matiere_of_rattrapage(self):
        conn = _make_db()
        cid, mid, trim = _classe_avec_notes(conn)
        eleve_id = conn.execute(
            "SELECT eleve_id FROM notes WHERE classe_id=? AND matiere_id=? AND trimestre=? LIMIT 1", (cid, mid, trim)
        ).fetchone()["eleve_id"]
        cid_ch = ct.add_chapitre(conn, cid, mid, "Chapitre", 1, None, "Test")
        rid = rtg.create_rattrapage(conn, cid, mid, cid_ch, trim, "2026-10-01", "", [eleve_id], "Test")
        conn.commit()
        found_cid, found_mid = rtg.classe_matiere_of_rattrapage(conn, rid)
        self.assertEqual((found_cid, found_mid), (cid, mid))
        self.assertEqual(rtg.classe_matiere_of_rattrapage(conn, 999999), (0, 0))
        conn.close()


if __name__ == "__main__":
    unittest.main()
