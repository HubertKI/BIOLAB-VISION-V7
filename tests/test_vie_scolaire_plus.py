# -*- coding: utf-8 -*-
"""
Tests de la vie scolaire renforcée (v7.9) :
  - Retrait de points sur la note pondérée (absences non justifiées & sanctions disciplinaires)
  - Alerte Abandon ancrée sur l'absence réellement enregistrée (jamais sur le simple écoulement du temps)
  - Statistiques et classification des élèves à besoins particuliers (handicap, orphelins, EDI)
  - Intégration dans compute_class_bulletins (moyenne définitive, bilans Littéraire / Scientifique)
"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TMP_ROOT = tempfile.mkdtemp(prefix="biolab_vsplus_tests_")
os.environ["BIOLAB_DATA_DIR"] = os.path.join(_TMP_ROOT, "central")
os.environ["NO_BROWSER"] = "1"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import db_init  # noqa: E402
import server  # noqa: E402
from core import vie_scolaire_plus as vsp  # noqa: E402

_REAL_DATA_DIR = os.path.join(ROOT, "data")
assert not os.path.abspath(db_init.DB_PATH).startswith(_REAL_DATA_DIR), "Sécurité : les tests ne doivent jamais toucher la base réelle"


def tearDownModule():
    shutil.rmtree(_TMP_ROOT, ignore_errors=True)


def _make_db(sub, seed_demo=True):
    d = os.path.join(_TMP_ROOT, sub)
    os.makedirs(d, exist_ok=True)
    db_init.DB_DIR = d
    db_init.BACKUP_DIR = os.path.join(d, "backups")
    db_init.DB_PATH = os.path.join(d, "ceg_diabo.db")
    db_init.init_db(seed_demo=seed_demo)
    conn = db_init.get_connection()
    server.run_versioned_migrations(conn)
    return conn


class TestRetraitAbsences(unittest.TestCase):
    def test_zero_absence_zero_retrait(self):
        self.assertEqual(vsp.retrait_absences(0, 8), (0, 0.0))

    def test_journee_incomplete_non_comptee(self):
        jours, pts = vsp.retrait_absences(7, 8)  # 7h < 1 journée de 8h
        self.assertEqual(jours, 0)
        self.assertEqual(pts, 0.0)

    def test_trente_deux_heures_quatre_jours(self):
        jours, pts = vsp.retrait_absences(32, 8)
        self.assertEqual(jours, 4)
        self.assertEqual(pts, 2.0)  # 4 × 0,5


class TestSanctionsDisciplinaires(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = _make_db("sanctions")

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_bareme_officiel(self):
        self.assertEqual(vsp.SANCTION_BAREME["Avertissement"], 1.0)
        self.assertEqual(vsp.SANCTION_BAREME["Blame"], 2.0)
        self.assertEqual(vsp.SANCTION_BAREME["Exclusion_Temporaire"], 5.0)
        self.assertEqual(vsp.SANCTION_BAREME["Exclusion_Definitive"], 0.0)

    def test_ajout_et_cumul_et_annulation(self):
        eid = self.conn.execute("SELECT id FROM eleves LIMIT 1").fetchone()["id"]
        vsp.add_sanction(self.conn, eid, 1, "Avertissement", "Bavardage", "2026-10-01", "Test")
        sid2 = vsp.add_sanction(self.conn, eid, 1, "Blame", "Insolence", "2026-10-05", "Test")
        self.conn.commit()
        self.assertEqual(vsp.retrait_indiscipline(self.conn, eid, 1), 3.0)
        vsp.annuler_sanction(self.conn, sid2)
        self.conn.commit()
        self.assertEqual(vsp.retrait_indiscipline(self.conn, eid, 1), 1.0)

    def test_type_sanction_invalide_refuse(self):
        eid = self.conn.execute("SELECT id FROM eleves LIMIT 1").fetchone()["id"]
        with self.assertRaises(ValueError):
            vsp.add_sanction(self.conn, eid, 1, "Renvoi_Sauvage", "Motif", "2026-10-01", "Test")


class TestAlerteAbandon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = _make_db("abandon")

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_eleve_assidu_jamais_alerte(self):
        """Un élève sans la moindre absence enregistrée ne doit JAMAIS apparaître, quel que soit le temps écoulé."""
        # Connexion isolée : ce test ne doit pas voir les absences insérées par les autres
        # méthodes de cette classe de tests, qui partagent cls.conn.
        conn = _make_db("abandon_assidu")
        alertes = vsp.list_alertes_abandon(conn, heures_par_jour=8)
        self.assertEqual(alertes, [])
        conn.close()

    def test_absence_massive_declenche_alerte(self):
        eid = self.conn.execute("SELECT id FROM eleves LIMIT 1").fetchone()["id"]
        self.conn.execute(
            """INSERT INTO vie_scolaire (eleve_id, trimestre, absences_non_justifiees_h) VALUES (?, 1, 260)
               ON CONFLICT(eleve_id, trimestre) DO UPDATE SET absences_non_justifiees_h = 260""",
            (eid,),
        )
        self.conn.commit()
        alertes = vsp.list_alertes_abandon(self.conn, heures_par_jour=8)
        ids = [a["id"] for a in alertes]
        self.assertIn(eid, ids)
        alerte = next(a for a in alertes if a["id"] == eid)
        self.assertEqual(alerte["jours_absence_non_signalee"], 32)

    def test_signalement_efface_alerte_jusqu_a_nouvelle_absence(self):
        eid = self.conn.execute("SELECT id FROM eleves WHERE id NOT IN "
                                 "(SELECT eleve_id FROM vie_scolaire)").fetchone()["id"]
        self.conn.execute(
            "INSERT INTO vie_scolaire (eleve_id, trimestre, absences_non_justifiees_h) VALUES (?, 1, 400)",
            (eid,),
        )
        self.conn.commit()
        self.assertTrue(any(a["id"] == eid for a in vsp.list_alertes_abandon(self.conn, heures_par_jour=8)))

        vsp.signaler_contact(self.conn, eid, "Visite à domicile, famille contactée", "Test", heures_par_jour=8)
        self.conn.commit()
        self.assertFalse(any(a["id"] == eid for a in vsp.list_alertes_abandon(self.conn, heures_par_jour=8)))

        # De nouvelles absences au-delà du seuil redéclenchent l'alerte
        self.conn.execute(
            "UPDATE vie_scolaire SET absences_non_justifiees_h = 400 + 260 WHERE eleve_id = ? AND trimestre = 1",
            (eid,),
        )
        self.conn.commit()
        self.assertTrue(any(a["id"] == eid for a in vsp.list_alertes_abandon(self.conn, heures_par_jour=8)))

    def test_confirmer_abandon_change_statut_et_retire_de_la_liste(self):
        eid = self.conn.execute(
            "SELECT id FROM eleves WHERE id NOT IN (SELECT eleve_id FROM vie_scolaire)"
        ).fetchone()["id"]
        self.conn.execute(
            "INSERT INTO vie_scolaire (eleve_id, trimestre, absences_non_justifiees_h) VALUES (?, 1, 500)",
            (eid,),
        )
        self.conn.commit()
        self.assertTrue(any(a["id"] == eid for a in vsp.list_alertes_abandon(self.conn, heures_par_jour=8)))
        vsp.confirmer_abandon(self.conn, eid, "Abandon confirmé après enquête", "Test")
        self.conn.commit()
        row = self.conn.execute("SELECT statut_actif, motif_sortie FROM eleves WHERE id = ?", (eid,)).fetchone()
        self.assertEqual(row["statut_actif"], "Abandon")
        self.assertIn("Abandon confirmé", row["motif_sortie"])
        self.assertFalse(any(a["id"] == eid for a in vsp.list_alertes_abandon(self.conn, heures_par_jour=8)))


class TestBesoinsParticuliers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = _make_db("besoins")

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_etat_initial_zero_partout(self):
        stats = vsp.stats_besoins_particuliers(self.conn)
        self.assertEqual(stats["handicap"], {"Visuel": 0, "Moteur": 0, "Auditif": 0, "Mental": 0})
        self.assertEqual(stats["orphelins"], {"Pere": 0, "Mere": 0, "Total": 0})

    def test_update_et_stats_coherentes(self):
        eid = self.conn.execute("SELECT id FROM eleves LIMIT 1").fetchone()["id"]
        vsp.update_besoins_particuliers(self.conn, eid, "Visuel", "Pere", True)
        self.conn.commit()
        stats = vsp.stats_besoins_particuliers(self.conn)
        self.assertEqual(stats["handicap"]["Visuel"], 1)
        self.assertEqual(stats["orphelins"]["Pere"], 1)
        self.assertGreaterEqual(stats["deplaces_internes"], 1)
        liste = vsp.list_eleves_besoins_particuliers(self.conn)
        self.assertTrue(any(e["id"] == eid for e in liste))

    def test_valeur_invalide_repliee_sur_aucun(self):
        eid = self.conn.execute("SELECT id FROM eleves LIMIT 1").fetchone()["id"]
        vsp.update_besoins_particuliers(self.conn, eid, "Zombie", "Extraterrestre", False)
        self.conn.commit()
        row = self.conn.execute(
            "SELECT type_handicap, situation_orpheline FROM eleves WHERE id = ?", (eid,)
        ).fetchone()
        self.assertEqual(row["type_handicap"], "Aucun")
        self.assertEqual(row["situation_orpheline"], "Aucun")


class TestBulletinAvecRetraitsEtBilans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = _make_db("bulletins_retraits")

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def _classe_avec_notes(self):
        row = self.conn.execute(
            "SELECT classe_id, trimestre FROM notes GROUP BY classe_id, trimestre ORDER BY COUNT(*) DESC LIMIT 1"
        ).fetchone()
        return row["classe_id"], row["trimestre"]

    def test_sans_retrait_moyenne_definitive_egale_moyenne_brute(self):
        # Connexion isolée dédiée : ce test ne doit pas voir les retraits insérés par les autres
        # méthodes de cette classe de tests, qui partagent cls.conn.
        conn = _make_db("bulletins_sans_retrait")
        row = conn.execute(
            "SELECT classe_id, trimestre FROM notes GROUP BY classe_id, trimestre ORDER BY COUNT(*) DESC LIMIT 1"
        ).fetchone()
        res = server.compute_class_bulletins(conn, row["classe_id"], row["trimestre"])
        verifies = 0
        for b in res["bulletins"]:
            if b["moyenne_brute"] is not None:
                self.assertEqual(b["moyenne"], b["moyenne_brute"])
                self.assertEqual(b["retrait_absences_pts"], 0.0)
                self.assertEqual(b["retrait_indiscipline_pts"], 0.0)
                verifies += 1
        self.assertGreater(verifies, 0)
        conn.close()

    def test_retrait_absence_et_sanction_reduisent_la_moyenne(self):
        cid, trim = self._classe_avec_notes()
        eleve_id = self.conn.execute(
            "SELECT eleve_id FROM notes WHERE classe_id = ? AND trimestre = ? LIMIT 1", (cid, trim)
        ).fetchone()["eleve_id"]

        avant = server.compute_class_bulletins(self.conn, cid, trim)
        b_avant = next(b for b in avant["bulletins"] if b["eleve_id"] == eleve_id)
        self.assertIsNotNone(b_avant["moyenne_brute"])

        self.conn.execute(
            """INSERT INTO vie_scolaire (eleve_id, trimestre, absences_non_justifiees_h)
               VALUES (?, ?, 16) ON CONFLICT(eleve_id, trimestre) DO UPDATE SET absences_non_justifiees_h = 16""",
            (eleve_id, trim),
        )
        vsp.add_sanction(self.conn, eleve_id, trim, "Blame", "Test", "2026-10-01", "Test")
        self.conn.commit()

        apres = server.compute_class_bulletins(self.conn, cid, trim)
        b_apres = next(b for b in apres["bulletins"] if b["eleve_id"] == eleve_id)

        self.assertEqual(b_apres["retrait_absences_jours"], 2)
        self.assertEqual(b_apres["retrait_absences_pts"], 1.0)
        self.assertEqual(b_apres["retrait_indiscipline_pts"], 2.0)
        self.assertEqual(b_apres["moyenne_brute"], b_avant["moyenne_brute"])
        self.assertLess(b_apres["moyenne"], b_apres["moyenne_brute"])
        attendu_total = round(b_apres["total_points_brut"] - 3.0, 2)
        self.assertAlmostEqual(b_apres["total_points"], attendu_total, places=2)

    def test_bilans_litteraire_et_scientifique_presents(self):
        cid, trim = self._classe_avec_notes()
        res = server.compute_class_bulletins(self.conn, cid, trim)
        for b in res["bulletins"]:
            self.assertIn("bilan_litteraire", b)
            self.assertIn("bilan_scientifique", b)
            self.assertIn("moyenne", b["bilan_litteraire"])
            self.assertIn("moyenne", b["bilan_scientifique"])


if __name__ == "__main__":
    unittest.main()
