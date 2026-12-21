# -*- coding: utf-8 -*-
"""
Tests du cahier de textes numérique (v7.10) : programme de référence par chapitre,
journal des séances données, et calcul de la progression.

Chaque test utilise sa propre base isolée (pas de connexion partagée entre méthodes) pour
éviter toute dépendance à l'ordre d'exécution des tests.
"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TMP_ROOT = tempfile.mkdtemp(prefix="biolab_cahier_tests_")
os.environ["BIOLAB_DATA_DIR"] = os.path.join(_TMP_ROOT, "central")
os.environ["NO_BROWSER"] = "1"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import db_init  # noqa: E402
import server  # noqa: E402
from core import cahier_textes as ct  # noqa: E402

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


def _premiere_classe_matiere(conn):
    row = conn.execute("SELECT classe_id, matiere_id FROM classe_matieres LIMIT 1").fetchone()
    return row["classe_id"], row["matiere_id"]


class TestProgrammeEtSeances(unittest.TestCase):
    def test_programme_vide_au_depart(self):
        conn = _make_db()
        cid, mid = _premiere_classe_matiere(conn)
        self.assertEqual(ct.list_programme(conn, cid, mid), [])
        prog = ct.compute_progression(conn, cid, mid)
        self.assertEqual(prog["nb_chapitres"], 0)
        self.assertIsNone(prog["pct_progression"])
        conn.close()

    def test_ajout_chapitre_sans_titre_refuse(self):
        conn = _make_db()
        cid, mid = _premiere_classe_matiere(conn)
        with self.assertRaises(ValueError):
            ct.add_chapitre(conn, cid, mid, "   ", 2, None, "Test")
        conn.close()

    def test_cycle_complet_chapitre_et_seances(self):
        conn = _make_db()
        cid, mid = _premiere_classe_matiere(conn)
        cid_ch = ct.add_chapitre(conn, cid, mid, "Les fractions", 4, 1, "M. Test")
        conn.commit()
        programme = ct.list_programme(conn, cid, mid)
        self.assertEqual(len(programme), 1)
        self.assertEqual(programme[0]["nb_seances_faites"], 0)
        self.assertEqual(programme[0]["pct_progression"], 0.0)
        self.assertFalse(programme[0]["termine"])

        ct.add_seance(conn, cid, mid, None, cid_ch, 1, "2026-10-01", "Addition de fractions", "", 1, "M. Test")
        ct.add_seance(conn, cid, mid, None, cid_ch, 1, "2026-10-08", "Soustraction de fractions", "", 1, "M. Test")
        conn.commit()

        programme = ct.list_programme(conn, cid, mid)
        self.assertEqual(programme[0]["nb_seances_faites"], 2)
        self.assertEqual(programme[0]["pct_progression"], 50.0)
        self.assertFalse(programme[0]["termine"])

        prog = ct.compute_progression(conn, cid, mid)
        self.assertEqual(prog["total_seances_prevues"], 4)
        self.assertEqual(prog["total_seances_faites"], 2)
        self.assertEqual(prog["pct_progression"], 50.0)
        self.assertEqual(prog["nb_chapitres_termines"], 0)
        conn.close()

    def test_chapitre_termine_quand_toutes_les_seances_sont_faites(self):
        conn = _make_db()
        cid, mid = _premiere_classe_matiere(conn)
        cid_ch = ct.add_chapitre(conn, cid, mid, "La photosynthèse", 1, None, "M. Test")
        ct.add_seance(conn, cid, mid, None, cid_ch, 1, "2026-10-15", "Séance unique", "", 1, "M. Test")
        conn.commit()
        chap = next(c for c in ct.list_programme(conn, cid, mid) if c["id"] == cid_ch)
        self.assertTrue(chap["termine"])
        self.assertEqual(chap["pct_progression"], 100.0)
        conn.close()

    def test_progression_globale_plafonnee_par_chapitre_en_cas_de_surcomptage(self):
        """Si un enseignant saisit plus de séances que prévu pour un chapitre, la progression
        globale ne doit jamais dépasser 100 % (chaque chapitre est plafonné à son propre total prévu)."""
        conn = _make_db()
        cid, mid = _premiere_classe_matiere(conn)
        cid_ch = ct.add_chapitre(conn, cid, mid, "Chapitre unique", 1, None, "Test")
        ct.add_seance(conn, cid, mid, None, cid_ch, 1, "2026-10-01", "Séance 1", "", 1, "Test")
        ct.add_seance(conn, cid, mid, None, cid_ch, 1, "2026-10-08", "Séance 2 (en trop)", "", 1, "Test")
        conn.commit()
        prog = ct.compute_progression(conn, cid, mid)
        self.assertEqual(prog["total_seances_prevues"], 1)
        self.assertEqual(prog["total_seances_faites"], 1)  # plafonné, pas 2
        self.assertEqual(prog["pct_progression"], 100.0)
        conn.close()

    def test_suppression_chapitre_detache_les_seances_sans_les_supprimer(self):
        conn = _make_db()
        cid, mid = _premiere_classe_matiere(conn)
        cid_ch = ct.add_chapitre(conn, cid, mid, "Chapitre à supprimer", 1, None, "Test")
        ct.add_seance(conn, cid, mid, None, cid_ch, 1, "2026-10-20", "Séance liée", "", 1, "Test")
        conn.commit()
        ct.supprimer_chapitre(conn, cid_ch)
        conn.commit()
        seances = ct.list_seances(conn, cid, mid)
        self.assertTrue(any(s["titre_seance"] == "Séance liée" and s["chapitre_id"] is None for s in seances))
        conn.close()

    def test_suppression_seance(self):
        conn = _make_db()
        cid, mid = _premiere_classe_matiere(conn)
        sid = ct.add_seance(conn, cid, mid, None, None, 1, "2026-11-01", "Séance éphémère", "", 1, "Test")
        conn.commit()
        self.assertTrue(any(s["id"] == sid for s in ct.list_seances(conn, cid, mid)))
        ct.supprimer_seance(conn, sid)
        conn.commit()
        self.assertFalse(any(s["id"] == sid for s in ct.list_seances(conn, cid, mid)))
        conn.close()


if __name__ == "__main__":
    unittest.main()
