# -*- coding: utf-8 -*-
"""
BIOLAB_VISION v7.8 — Lot 1 « Pilotage » :
  2. alertes pédagogiques (chute de 1, 2, 3 ou 4 points, moyenne faible, absences, professeurs en retard)
  4. courbe de progression de l'élève
  11. journal des modifications lisible (avant → après), filtrable par élève
"""
import http.cookiejar
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix="biolab_v78_")


def tearDownModule():
    shutil.rmtree(_TMP, ignore_errors=True)


# ============================================================================================
# 1. Règles pures
# ============================================================================================
class TestPilotageRegles(unittest.TestCase):
    def setUp(self):
        from core.pilotage import MIGRATION_780, ensure_v78_defaults
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("CREATE TABLE parametres (cle TEXT PRIMARY KEY, valeur TEXT)")
        self.conn.executescript(MIGRATION_780["up_sql"])
        self.conn.execute("CREATE TABLE eleves (id INTEGER PRIMARY KEY, matricule TEXT)")
        self.conn.execute("CREATE TABLE journal_audit (id INTEGER PRIMARY KEY, horodatage TEXT, utilisateur TEXT, action TEXT, details TEXT)")
        self.conn.executemany("INSERT INTO eleves (id, matricule) VALUES (?, ?)", [(7, "CEGD-T-0007"), (8, "CEGD-T-0008")])
        ensure_v78_defaults(self.conn)

    def test_01_seuils_par_defaut_et_choix_1_a_4(self):
        from core import pilotage as pl
        s = pl.get_seuils(self.conn)
        self.assertEqual(s["alerte_chute_points"], 3)
        self.assertEqual(pl.CHUTE_CHOIX, (1, 2, 3, 4))
        for v in (1, 2, 3, 4):
            self.assertEqual(pl.save_seuils(self.conn, {"alerte_chute_points": v})["alerte_chute_points"], v)
        for bad in (0, 5, "abc", 2.5):
            with self.assertRaises(ValueError):
                pl.save_seuils(self.conn, {"alerte_chute_points": bad})
        self.assertEqual(pl.save_seuils(self.conn, {"alerte_moyenne_min": "9,5"})["alerte_moyenne_min"], 9.5)
        with self.assertRaises(ValueError):
            pl.save_seuils(self.conn, {"alerte_date_limite_notes": "31/12/2026"})

    def test_02_historique_ne_garde_que_les_vraies_differences(self):
        from core import pilotage as pl
        user = {"nom_complet": "Mme ZERBO Test", "role": "CENSEUR"}
        n = pl.record_row_diff(self.conn, {"devoir1": "12", "devoir2": "", "composition": "10"},
                               {"devoir1": "12.0", "devoir2": "14", "composition": "9"},
                               ("devoir1", "devoir2", "composition"), user=user, domaine="NOTES", eleve_id=7,
                               eleve_libelle="ZONGO Test", contexte="6ème A / Maths / T1")
        self.assertEqual(n, 2, "12 → 12.0 n'est pas une modification")
        h = pl.query_historique(self.conn, eleve_id=7)
        self.assertEqual({l["champ"] for l in h["lignes"]}, {"devoir2", "composition"})
        self.assertIn("Mme ZERBO Test", h["utilisateurs"])
        self.assertEqual(pl.query_historique(self.conn, eleve_id=8)["lignes"], [])


# ============================================================================================
# 2. Serveur réel sur base isolée (jeu d'essai)
# ============================================================================================
def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class TestPilotageHTTP(unittest.TestCase):
    PWD = "Diabo-Direction-2026!"

    @classmethod
    def setUpClass(cls):
        cls.data_dir = os.path.join(_TMP, "http")
        os.makedirs(cls.data_dir, exist_ok=True)
        cls.port = _free_port()
        env = dict(os.environ, BIOLAB_DATA_DIR=cls.data_dir, NO_BROWSER="1", PYTHONIOENCODING="utf-8")
        cls.log = open(os.path.join(_TMP, "server78.log"), "w")
        cls.proc = subprocess.Popen([sys.executable, "-u", "server.py", "--port", str(cls.port), "--bind", "127.0.0.1"],
                                    cwd=ROOT, env=env, stdout=cls.log, stderr=subprocess.STDOUT)
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(100):
            try:
                urllib.request.urlopen(cls.base + "/api/auth/public_profiles", timeout=1)
                break
            except Exception:
                time.sleep(0.15)
        else:
            raise RuntimeError("Serveur de test non démarré")
        cls.jar = http.cookiejar.CookieJar()
        c, j = cls._req("POST", "/api/auth/first_run_setup",
                        {"identifiant": "Directeur", "nom_complet": "M. le Directeur", "password": cls.PWD, "charger_jeu_essai": True})
        assert c == 200, j
        c, j = cls._req("POST", "/api/utilisateurs", {"identifiant": "censeur78", "nom_complet": "Le Censeur",
                                                      "role": "CENSEUR", "password": "Provisoire-2026"})
        assert c == 200, j
        cls.jar_cens = http.cookiejar.CookieJar()
        cls._req("POST", "/api/auth/login", {"identifiant": "censeur78", "password": "Provisoire-2026"}, cls.jar_cens)
        c, j = cls._req("POST", "/api/auth/change_password", {"ancien_mdp": "Provisoire-2026", "nouveau_mdp": "Censorat-2026!"}, cls.jar_cens)
        assert c == 200, j
        cls._prepare_t2()

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except Exception:
            cls.proc.kill()
        cls.log.close()

    @classmethod
    def _req(cls, method, path, body=None, jar=None):
        h = {"Content-Type": "application/json", "X-Requested-With": "BIOLAB-NEBULA"}
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(cls.base + path, data=data, headers=h, method=method)
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar if jar is not None else cls.jar))
        try:
            resp = opener.open(r, timeout=60)
            code, txt = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            code, txt = e.code, e.read()
        try:
            return code, json.loads(txt or b"{}")
        except ValueError:
            return code, {"_raw": txt[:200]}

    @classmethod
    def _db(cls):
        c = sqlite3.connect(os.path.join(cls.data_dir, "ceg_diabo.db"), timeout=10)
        c.row_factory = sqlite3.Row
        return c

    @classmethod
    def _prepare_t2(cls):
        """Recopie les notes T1 vers T2 avec −4,5 points pour un élève (chute supérieure à 4 points)."""
        db = cls._db()
        cls.cid = db.execute("SELECT classe_id FROM notes WHERE trimestre=1 GROUP BY classe_id ORDER BY COUNT(*) DESC LIMIT 1").fetchone()[0]
        cls.mats = [r[0] for r in db.execute("SELECT matiere_id FROM classe_matieres WHERE classe_id=?", (cls.cid,))]
        els = [dict(r) for r in db.execute("SELECT id FROM eleves WHERE classe_id=? AND statut_actif='Actif' ORDER BY id", (cls.cid,))]
        cls.eid_chute = els[0]["id"]
        cls.eid_abs = els[1]["id"]
        for mid in cls.mats:
            rows = []
            for e in els:
                n = db.execute("SELECT * FROM notes WHERE eleve_id=? AND matiere_id=? AND trimestre=1", (e["id"], mid)).fetchone()
                if not n:
                    continue

                def adj(v, first=e["id"] == cls.eid_chute):
                    try:
                        x = float(str(v).replace(",", "."))
                    except (TypeError, ValueError):
                        return v
                    return str(max(0.0, x - 4.5)) if first else v
                rows.append({"eleve_id": e["id"], "devoir1": adj(n["devoir1"]), "devoir2": adj(n["devoir2"]),
                             "devoir3": n["devoir3"], "composition": adj(n["composition"])})
            if rows:
                c, j = cls._req("POST", "/api/notes_grille", {"classe_id": cls.cid, "matiere_id": mid, "trimestre": 2,
                                                              "nb_devoirs": 2, "has_compo": True, "lignes": rows})
                assert c == 200, j
        db.close()

    # ---------------------------------------------------------------- 2. alertes
    def test_10_chute_selon_le_seuil_choisi(self):
        trouves = {}
        for v in (1, 2, 3, 4):
            c, j = self._req("POST", "/api/pilotage/alertes/seuils", {"alerte_chute_points": v, "alerte_moyenne_min": 1})
            self.assertEqual(c, 200, j)
            c, a = self._req("GET", "/api/pilotage/alertes?trimestre=2")
            self.assertEqual(c, 200, a)
            trouves[v] = any(e["eleve_id"] == self.eid_chute and any(m["code"] == "CHUTE" for m in e["motifs"]) for e in a["eleves"])
        self.assertTrue(all(trouves.values()), f"une chute de plus de 4 points doit déclencher les seuils 1 à 4 : {trouves}")
        c, j = self._req("POST", "/api/pilotage/alertes/seuils", {"alerte_chute_points": 5})
        self.assertEqual(c, 400)

    def test_11_absences_et_professeurs_en_retard(self):
        c, j = self._req("POST", "/api/pilotage/alertes/seuils", {"alerte_absences_nj_h": 6, "alerte_completude_min": 100})
        self.assertEqual(c, 200, j)
        c, j = self._req("POST", "/api/vie_scolaire", {"trimestre": 2, "classe_id": self.cid, "lignes": [
            {"eleve_id": self.eid_abs, "absences_justifiees_h": 0, "absences_non_justifiees_h": 9, "retards": 0, "conduite_statut": "RAS", "sanctions": ""}]})
        self.assertEqual(c, 200, j)
        c, a = self._req("GET", "/api/pilotage/alertes?trimestre=2")
        self.assertTrue(any(e["eleve_id"] == self.eid_abs and any(m["code"] == "ABSENCES" for m in e["motifs"]) for e in a["eleves"]))
        self.assertGreater(a["resume"]["nb_professeurs"], 0, "le jeu d'essai n'a pas toutes les notes : des professeurs sont en retard")
        for p in a["professeurs"]:
            self.assertLess(p["pct_complet"], 100)
            self.assertTrue(p["salles"])

    def test_12_droits(self):
        self.assertEqual(self._req("GET", "/api/pilotage/alertes", jar=self.jar_cens)[0], 200)
        self.assertEqual(self._req("POST", "/api/pilotage/alertes/seuils", {"alerte_chute_points": 2}, jar=self.jar_cens)[0], 403)
        self.assertEqual(self._req("GET", "/api/pilotage/historique", jar=self.jar_cens)[0], 403)
        anon = http.cookiejar.CookieJar()
        self.assertEqual(self._req("GET", "/api/pilotage/alertes", jar=anon)[0], 401)

    # ---------------------------------------------------------------- 4. progression
    def test_20_progression(self):
        c, d = self._req("GET", f"/api/pilotage/progression?eleve_id={self.eid_chute}")
        self.assertEqual(c, 200, d)
        t = {x["trimestre"]: x for x in d["trimestres"]}
        self.assertIsNotNone(t[1]["moyenne"])
        self.assertIsNotNone(t[2]["moyenne"])
        self.assertLess(t[2]["moyenne"], t[1]["moyenne"])
        self.assertAlmostEqual(d["evolution_generale"], round(t[2]["moyenne"] - t[1]["moyenne"], 2), places=2)
        self.assertTrue(d["matieres"])
        self.assertEqual(self._req("GET", "/api/pilotage/progression?eleve_id=999999")[0], 404)

    # ---------------------------------------------------------------- 11. journal lisible
    def test_30_historique_notes_fiche_caisse(self):
        db = self._db()
        mid = self.mats[0]
        n = db.execute("SELECT * FROM notes WHERE eleve_id=? AND matiere_id=? AND trimestre=2", (self.eid_chute, mid)).fetchone()
        el = dict(db.execute("SELECT * FROM eleves WHERE id=?", (self.eid_chute,)).fetchone())
        db.close()
        c, j = self._req("POST", "/api/notes_grille", {"classe_id": self.cid, "matiere_id": mid, "trimestre": 2, "nb_devoirs": 2, "has_compo": True,
                                                      "lignes": [{"eleve_id": self.eid_chute, "devoir1": "3.5", "devoir2": n["devoir2"],
                                                                  "devoir3": n["devoir3"], "composition": n["composition"]}]})
        self.assertEqual(c, 200, j)
        el["lieu_naissance"] = "Kantchari-Test78"
        self.assertEqual(self._req("PUT", f"/api/eleves/{self.eid_chute}", el)[0], 200)
        c, pay = self._req("POST", "/api/paiements", {"eleve_id": self.eid_chute, "montant": 1500, "libelle": "Test v7.8"})
        self.assertEqual(c, 200, pay)
        c, j = self._req("POST", f"/api/paiements/{pay['paiement_id']}/annuler", {"motif": "Erreur test"})
        self.assertEqual(c, 200, j)

        c, h = self._req("GET", f"/api/pilotage/historique?eleve_id={self.eid_chute}")
        self.assertEqual(c, 200, h)
        champs = {(l["domaine"], l["champ"]) for l in h["lignes"]}
        self.assertIn(("NOTES", "devoir1"), champs)
        self.assertIn(("FICHE_ELEVE", "lieu_naissance"), champs)
        self.assertIn(("CAISSE", "paiement"), champs)
        self.assertIn(("CAISSE", "annulation"), champs)
        d1 = next(l for l in h["lignes"] if l["champ"] == "devoir1" and l["nouvelle_valeur"] == "3.5")
        self.assertEqual(d1["utilisateur"], "M. le Directeur")
        self.assertNotEqual(d1["ancienne_valeur"], "3.5")
        for l in h["lignes"]:
            self.assertEqual(l["eleve_id"], self.eid_chute, "le filtre élève ne doit montrer que cet élève")
        c, h2 = self._req("GET", "/api/pilotage/historique?domaine=FICHE_ELEVE&q=Kantchari-Test78")
        self.assertEqual(len(h2["lignes"]), 1)
        c, h3 = self._req("GET", "/api/pilotage/historique?date_debut=2000-01-01&date_fin=2000-12-31")
        self.assertEqual(h3["lignes"], [])

    def test_31_historique_vie_scolaire(self):
        c, j = self._req("POST", "/api/vie_scolaire", {"trimestre": 3, "classe_id": self.cid, "lignes": [
            {"eleve_id": self.eid_abs, "absences_justifiees_h": 0, "absences_non_justifiees_h": 4, "retards": 2, "conduite_statut": "RAS", "sanctions": ""}]})
        self.assertEqual(c, 200, j)
        c, h = self._req("GET", f"/api/pilotage/historique?eleve_id={self.eid_abs}&domaine=VIE_SCOLAIRE")
        vals = {(l["champ"], l["nouvelle_valeur"]) for l in h["lignes"] if l["contexte"] == "Trimestre 3"}
        self.assertIn(("absences_non_justifiees_h", "4"), vals)
        self.assertIn(("retards", "2"), vals)


if __name__ == "__main__":
    unittest.main()
