# -*- coding: utf-8 -*-
"""
BIOLAB_VISION v7.7 — Tests des correctifs issus du document d'audit « Problème / Correctif ».

Chaque test reproduit le problème décrit et vérifie le correctif :
  arrondi exact · encaissements simultanés · trou de numérotation après synchronisation ·
  contrôles de saisie caisse · période clôturée · double annulation · import (doublons, matricules,
  classes inconnues, dates illisibles) · formules Excel · mot EFFACER et annulation complète ·
  recherche d'imprimantes limitée au réseau local · politique d'accès unique à refus par défaut ·
  copie de la sauvegarde vers la clé USB.
"""
import base64
import http.cookiejar
import io
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix="biolab_v77_")


def tearDownModule():
    shutil.rmtree(_TMP, ignore_errors=True)


# ============================================================================================
# 1. Règles pures (sans serveur)
# ============================================================================================
class TestReglesV77(unittest.TestCase):
    def test_01_arrondi_decimal_exact(self):
        from db_init import round_school
        self.assertEqual(round_school(8.575), 8.58)               # cas cité par l'audit (donnait 8,57)
        self.assertEqual(round_school((8.55 + 8.60) / 2), 8.58)
        self.assertEqual(round_school(2.675), 2.68)
        self.assertEqual(round_school(10.005), 10.01)
        self.assertEqual(round_school(12.344), 12.34)
        self.assertIsNone(round_school(None))
        bad = [c for c in range(0, 20001)
               if round_school(c / 1000) != float(Decimal(c).scaleb(-3).quantize(Decimal("0.01"), ROUND_HALF_UP))]
        self.assertEqual(bad, [], "toutes les valeurs à 3 décimales de 0 à 20 doivent être exactes")

    def test_02_controles_de_saisie(self):
        from core import caisse
        self.assertEqual(caisse.parse_montant("5 000"), 5000)
        for bad in (0, -100, "abc", "", None, 12.5, True):
            with self.assertRaises(ValueError):
                caisse.parse_montant(bad)
        self.assertEqual(caisse.parse_date_iso("2026-02-28"), "2026-02-28")
        for bad in ("2026-02-31", "31/12/2026", "hier", "1890-01-01",
                    (date.today() + timedelta(days=30)).strftime("%Y-%m-%d")):
            with self.assertRaises(ValueError):
                caisse.parse_date_iso(bad)

    def test_03_formules_excel_neutralisees(self):
        from openpyxl import Workbook, load_workbook
        from core.caisse import neutralize_workbook_formulas, csv_safe
        wb = Workbook()
        wb.active.append(["=HYPERLINK(\"http://x\",\"clic\")", "ZIDA", 12])
        self.assertEqual(neutralize_workbook_formulas(wb), 1)
        buf = io.BytesIO()
        wb.save(buf)
        c = load_workbook(io.BytesIO(buf.getvalue())).active["A1"]
        self.assertEqual(c.data_type, "s")
        self.assertTrue(str(c.value).startswith("=HYPERLINK"))
        self.assertEqual(csv_safe("=1+1"), "'=1+1")
        self.assertEqual(csv_safe("+226 70 12 34 56"), "+226 70 12 34 56")

    def test_04_imprimantes_reseau_local_uniquement(self):
        import server
        self.assertTrue(server.is_private_lan_ipv4("192.168.1.20"))
        self.assertTrue(server.is_private_lan_ipv4("10.2.3.4"))
        for ip in ("8.8.8.8", "127.0.0.1", "169.254.10.1", "172.32.0.1", "abc"):
            self.assertFalse(server.is_private_lan_ipv4(ip), ip)
        res = server.search_printers_fallback("8.8.8")
        self.assertTrue(res["refus_reseau"])
        self.assertFalse(any("8.8.8." in p.get("port", "") for p in res["printers"]))

    def test_05_politique_acces_unique_refus_par_defaut(self):
        import re
        from core import route_policy as rp
        from routes.registry import PUBLIC_API_PATHS
        self.assertIsNone(rp.required_roles("/api/route_inventee"))
        self.assertIsNone(rp.required_roles("/api/eleves/"))
        self.assertEqual(rp.required_roles("/api/classe_matieres/12"), ("DIRECTEUR", "CENSEUR"))
        self.assertFalse(rp.is_allowed("/api/backups", "PROFESSEUR"))
        self.assertFalse(rp.is_allowed("/api/backups/creer", "INTENDANT"))
        self.assertFalse(rp.is_allowed("/api/parametres", "PROFESSEUR"))   # année / trimestre actifs
        self.assertFalse(rp.is_allowed("/api/paiements", "CENSEUR"))
        # Toute route citée dans le code est déclarée (aucune route « oubliée » ouverte ou cassée)
        src = ""
        for f in ("server.py", "routes/petits_plus_routes.py", "routes/auth_routes.py"):
            src += open(os.path.join(ROOT, f), encoding="utf-8").read()
        paths = set(re.findall(r'["\'](/api/[A-Za-z0-9_./\-]+)["\']', src))
        undeclared = sorted(p for p in paths if p not in PUBLIC_API_PATHS and rp.required_roles(p) is None
                            and not p.endswith("/"))
        self.assertEqual(undeclared, [])

    def test_06_copie_usb_si_cle_preparee(self):
        from core import backup
        bdir = os.path.join(_TMP, "bk_usb")
        os.makedirs(bdir, exist_ok=True)
        old_dir = backup.BACKUP_DIR
        backup.BACKUP_DIR = bdir
        try:
            for d in ("2026-12-01", "2026-12-02"):
                with open(os.path.join(bdir, f"Auto_Quotidienne_{d}.db"), "wb") as f:
                    f.write(b"SQLite format 3\x00" + d.encode())
            cle_ok = os.path.join(_TMP, "cle_E")
            cle_inconnue = os.path.join(_TMP, "cle_F")
            os.makedirs(os.path.join(cle_ok, backup.USB_MARKER_DIR))
            os.makedirs(cle_inconnue)
            copied = backup.copy_daily_backups_to_usb(drives=[cle_ok, cle_inconnue], keep=14)
            self.assertEqual(len(copied), 1)
            self.assertTrue(os.path.isfile(os.path.join(cle_ok, backup.USB_MARKER_DIR, "Auto_Quotidienne_2026-12-02.db")))
            self.assertEqual(os.listdir(cle_inconnue), [], "aucune écriture sur une clé non préparée")
            self.assertEqual(backup.copy_daily_backups_to_usb(drives=[cle_ok], keep=14), [], "pas de recopie inutile")
        finally:
            backup.BACKUP_DIR = old_dir


# ============================================================================================
# 2. Serveur réel sur base isolée (jeu d'essai)
# ============================================================================================
def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class TestCorrectifsHTTP(unittest.TestCase):
    PWD = "Diabo-Direction-2026!"

    @classmethod
    def setUpClass(cls):
        cls.data_dir = os.path.join(_TMP, "http")
        os.makedirs(cls.data_dir, exist_ok=True)
        cls.port = _free_port()
        env = dict(os.environ, BIOLAB_DATA_DIR=cls.data_dir, NO_BROWSER="1", PYTHONIOENCODING="utf-8")
        cls.log = open(os.path.join(_TMP, "server77.log"), "w")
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
        # Compte Intendant (période clôturée)
        c, j = cls._req("POST", "/api/utilisateurs", {"identifiant": "intendant77", "nom_complet": "L'Intendant",
                                                      "role": "INTENDANT", "password": "Provisoire-2026"})
        assert c == 200, j
        cls.jar_int = http.cookiejar.CookieJar()
        cls._req("POST", "/api/auth/login", {"identifiant": "intendant77", "password": "Provisoire-2026"}, cls.jar_int)
        c, j = cls._req("POST", "/api/auth/change_password", {"ancien_mdp": "Provisoire-2026", "nouveau_mdp": "Intendance-2026!"}, cls.jar_int)
        assert c == 200, j
        c, el = cls._req("GET", "/api/eleves")
        cls.eleves = el.get("eleves") or el.get("items")
        cls.eid = cls.eleves[0]["id"]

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
            resp = opener.open(r, timeout=30)
            code, txt = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            code, txt = e.code, e.read()
        try:
            return code, json.loads(txt or b"{}")
        except ValueError:
            return code, {"_raw": txt[:200]}

    def req(self, method, path, body=None, jar=None):
        return self._req(method, path, body, jar)

    def _db(self):
        return sqlite3.connect(os.path.join(self.data_dir, "ceg_diabo.db"), timeout=10)

    # ----------------------------------------------------------------------------------------
    def test_10_douze_encaissements_simultanes(self):
        results = []

        def pay(i):
            jar = self.jar  # même session Directeur, requêtes parallèles
            results.append(self.req("POST", "/api/paiements", {"eleve_id": self.eid, "montant": 500 + i, "libelle": f"Test simultané {i}"}, jar))

        threads = [threading.Thread(target=pay, args=(i,)) for i in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(30)
        codes = [c for c, _ in results]
        self.assertEqual(codes, [200] * 12, [j for c, j in results if c != 200])
        nums = [j["numero_recu"] for _, j in results]
        self.assertEqual(len(set(nums)), 12, "numéros de reçu uniques")

    def test_11_trou_de_numerotation_apres_synchronisation(self):
        c, j = self.req("POST", "/api/paiements", {"eleve_id": self.eid, "montant": 1000})
        self.assertEqual(c, 200, j)
        prefix, n = j["numero_recu"].rsplit("-", 1)
        # Simule un reçu arrivé par synchronisation avec un numéro « en avance » (trou)
        with self._db() as db:
            db.execute("INSERT INTO paiements (numero_recu, eleve_id, montant, date_paiement, libelle, mode_paiement, reference, created_at)"
                       " VALUES (?, ?, 700, date('now'), 'Synchro', 'Espèces', '', datetime('now'))",
                       (f"{prefix}-{int(n) + 5:04d}", self.eid))
        c, j2 = self.req("POST", "/api/paiements", {"eleve_id": self.eid, "montant": 1000})
        self.assertEqual(c, 200, j2)
        self.assertEqual(j2["numero_recu"], f"{prefix}-{int(n) + 6:04d}", "dernier numéro + 1")

    def test_12_controles_caisse(self):
        cases = [
            ("/api/paiements", {"eleve_id": self.eid, "montant": 0}),
            ("/api/paiements", {"eleve_id": self.eid, "montant": 1000, "date_paiement": "2026-02-30"}),
            ("/api/paiements", {"eleve_id": 999999, "montant": 1000}),
            ("/api/depenses", {"montant": -5000, "designation": "Craie"}),
            ("/api/depenses", {"montant": 5000, "designation": ""}),
            ("/api/depenses", {"montant": 5000, "designation": "Craie", "date_depense": "12/13/2026"}),
        ]
        for path, body in cases:
            c, j = self.req("POST", path, body)
            self.assertEqual(c, 400, (path, body, j))
        c, j = self.req("POST", "/api/depenses", {"montant": 5000, "designation": "Craie blanche", "beneficiaire": "Librairie"})
        self.assertEqual(c, 200, j)
        self.assertTrue(j["reference_piece"].startswith("DEP-"))

    def test_13_periode_cloturee_et_double_annulation(self):
        d = (date.today() - timedelta(days=40)).strftime("%Y-%m-%d")
        c, p = self.req("POST", "/api/paiements", {"eleve_id": self.eid, "montant": 2500, "date_paiement": d})
        self.assertEqual(c, 200, p)
        c, cl = self.req("POST", "/api/nebula/clotures_financieres",
                         {"periode_debut": (date.today() - timedelta(days=60)).strftime("%Y-%m-%d"),
                          "periode_fin": (date.today() - timedelta(days=20)).strftime("%Y-%m-%d")})
        self.assertEqual(c, 200, cl)
        # Intendant : refusé dans la période clôturée
        c, j = self.req("POST", "/api/paiements", {"eleve_id": self.eid, "montant": 1000, "date_paiement": d}, self.jar_int)
        self.assertEqual(c, 403, j)
        c, j = self.req("POST", "/api/depenses", {"montant": 1000, "designation": "Craie", "date_depense": d}, self.jar_int)
        self.assertEqual(c, 403, j)
        c, j = self.req("POST", f"/api/paiements/{p['paiement_id']}/annuler", {"motif": "Erreur"}, self.jar_int)
        self.assertEqual(c, 403, j)
        # Intendant : autorisé hors période clôturée
        c, j = self.req("POST", "/api/paiements", {"eleve_id": self.eid, "montant": 1000}, self.jar_int)
        self.assertEqual(c, 200, j)
        # Directeur : autorisé et tracé
        c, j = self.req("POST", f"/api/paiements/{p['paiement_id']}/annuler", {"motif": "Erreur de classe"})
        self.assertEqual(c, 200, j)
        c, j = self.req("POST", f"/api/paiements/{p['paiement_id']}/annuler", {"motif": "Encore"})
        self.assertEqual(c, 400, j)
        self.assertIn("déjà annulé", j["error"])
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM journal_audit WHERE action = 'OPERATION_PERIODE_CLOTUREE'").fetchone()[0]
        self.assertGreaterEqual(n, 1)

    def _import(self, rows, name="import.csv"):
        txt = "Nom;Prénom;Sexe;Date de naissance;Lieu;Classe;IUE\n" + "\n".join(";".join(r) for r in rows)
        b64 = base64.b64encode(txt.encode("utf-8")).decode()
        return self.req("POST", "/api/import/eleves_xlsx", {"filename": name, "content_b64": b64})

    def test_14_import_doublons_matricules_classes_dates(self):
        with self._db() as db:
            cname = db.execute("SELECT nom FROM classes ORDER BY ordre LIMIT 1").fetchone()[0]
        rows = [["ZIGANI", "Salif", "M", "12/05/2013", "Diabo", cname, ""],
                ["YAMEOGOTEST", "Awa", "F", "31/02/2013", "Diabo", cname, ""],          # date inexistante
                ["DIPAMA", "Ali", "M", "2013-01-09", "Diabo", "7ème Z", ""]]      # classe inconnue
        # Trou dans les matricules : un matricule très « en avance » existe déjà
        with self._db() as db:
            annee = db.execute("SELECT valeur FROM parametres WHERE cle='annee_scolaire'").fetchone()[0][:4]
            db.execute("UPDATE eleves SET matricule = ? WHERE id = ?", (f"CEGD-{annee}-0950", self.eleves[-1]["id"]))
        c, j = self._import(rows)
        self.assertEqual(c, 200, j)
        self.assertEqual(j["imported"], 3)
        txt = " ".join(j["avertissements"])
        self.assertIn("31/02/2013", txt)
        self.assertIn("7ème Z", txt)
        # Réimport du même fichier : aucun doublon (élèves sans IUE)
        c, j2 = self._import(rows)
        self.assertEqual(c, 200, j2)
        self.assertEqual(j2["imported"], 0)
        self.assertEqual(j2["skipped"], 3)
        with self._db() as db:
            mats = [r[0] for r in db.execute("SELECT matricule FROM eleves WHERE nom IN ('ZIGANI','YAMEOGOTEST','DIPAMA')")]
        self.assertEqual(len(mats), 3)
        self.assertTrue(all(int(m.rsplit("-", 1)[1]) > 950 for m in mats), mats)

    def test_14b_apercu_import_sans_ecriture(self):
        with self._db() as db:
            cname = db.execute("SELECT nom FROM classes ORDER BY ordre LIMIT 1").fetchone()[0]
            count_avant = db.execute("SELECT COUNT(*) FROM eleves").fetchone()[0]
        rows = [["APERCU", "Test1", "M", "12/05/2013", "Diabo", cname, ""],
                ["APERCU", "Test1", "M", "12/05/2013", "Diabo", cname, ""],   # doublon interne au fichier
                ["SANSNOM", "", "F", "", "", cname, ""]]                     # prénom manquant -> erreur
        txt = "Nom;Prénom;Sexe;Date de naissance;Lieu;Classe;IUE\n" + "\n".join(";".join(r) for r in rows)
        b64 = base64.b64encode(txt.encode("utf-8")).decode()
        c, j = self.req("POST", "/api/import/eleves_xlsx_apercu", {"filename": "apercu.csv", "content_b64": b64})
        self.assertEqual(c, 200, j)
        self.assertTrue(j.get("dry_run"))
        self.assertEqual(j["resume"], {"valides": 1, "doublons": 1, "erreurs": 1, "total_lignes": 3})
        self.assertEqual(len(j["lignes"]), 3)
        statuts = {l["ligne"]: l["statut"] for l in j["lignes"]}
        self.assertEqual(statuts[2], "valide")
        self.assertEqual(statuts[3], "doublon")
        self.assertEqual(statuts[4], "erreur")
        self.assertTrue(j["lignes"][0]["matricule"])
        # Rien n'est écrit par l'aperçu
        with self._db() as db:
            count_apres = db.execute("SELECT COUNT(*) FROM eleves").fetchone()[0]
        self.assertEqual(count_avant, count_apres, "L'aperçu ne doit écrire aucune ligne dans la base.")
        # Un second aperçu du même fichier donne exactement le même résultat (lecture seule, reproductible)
        c2, j2 = self.req("POST", "/api/import/eleves_xlsx_apercu", {"filename": "apercu.csv", "content_b64": b64})
        self.assertEqual(j2["resume"], j["resume"])
        # L'import réel confirme ensuite le même nombre de lignes valides que l'aperçu annonçait
        c3, j3 = self._import(rows)
        self.assertEqual(c3, 200, j3)
        self.assertEqual(j3["imported"], 1)
        self.assertEqual(j3["skipped"], 2)
        with self._db() as db:
            count_final = db.execute("SELECT COUNT(*) FROM eleves").fetchone()[0]
        self.assertEqual(count_final, count_avant + 1)

    def test_14c_apercu_refuse_a_lintendant(self):
        txt = "Nom;Prénom;Sexe;Date de naissance;Lieu;Classe;IUE\nTEST;Refus;M;;;;"
        b64 = base64.b64encode(txt.encode("utf-8")).decode()
        c, j = self.req("POST", "/api/import/eleves_xlsx_apercu", {"filename": "x.csv", "content_b64": b64}, jar=self.jar_int)
        self.assertEqual(c, 403, j)

    def test_14d_bulletins_de_tout_letablissement(self):
        c, j = self.req("GET", "/api/bulletins_etablissement?trimestre=1")
        self.assertEqual(c, 200, j)
        self.assertGreater(j["total_classes"], 0)
        self.assertGreater(j["total_eleves"], 0)
        self.assertEqual(sum(len(cl["bulletins"]) for cl in j["classes"]), j["total_eleves"])
        # Même calcul que l'impression par classe (compute_class_bulletins réutilisé à l'identique)
        premiere = j["classes"][0]
        c2, ref = self.req("GET", f"/api/bulletins?classe_id={premiere['classe']['id']}&trimestre=1")
        self.assertEqual(c2, 200, ref)
        self.assertEqual(premiere["bulletins"], ref["bulletins"])
        self.assertEqual(premiere["stats_classe"], ref["stats_classe"])
        # Structure exploitable par l'impression (buildSingleBulletinHtml attend classe + eleve)
        un_bulletin = premiere["bulletins"][0]
        self.assertIn("eleve", un_bulletin)
        self.assertIn("matricule", un_bulletin["eleve"])
        # Rôles non autorisés
        c3, j3 = self.req("GET", "/api/bulletins_etablissement?trimestre=1", jar=self.jar_int)
        self.assertEqual(c3, 403, j3)

    def test_15_export_excel_nom_formule(self):
        c, j = self.req("PUT", f"/api/eleves/{self.eid}", dict(self.eleves[0], nom="=1+1", prenom="Test"))
        if c != 200:
            with self._db() as db:
                db.execute("UPDATE eleves SET nom = '=1+1' WHERE id = ?", (self.eid,))
        h = {"X-Requested-With": "BIOLAB-NEBULA"}
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        raw = opener.open(urllib.request.Request(self.base + "/api/export/eleves.xlsx", headers=h), timeout=30).read()
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(raw))
        cells = [cell for ws in wb.worksheets for row in ws.iter_rows() for cell in row if cell.value == "=1+1"]
        self.assertTrue(cells, "le nom doit figurer dans l'export")
        self.assertTrue(all(cell.data_type == "s" for cell in cells), "conservé comme texte, jamais comme formule")

    def test_16_effacement_exige_mot_effacer(self):
        c, j = self.req("POST", "/api/reset_vierge", {})
        self.assertEqual(c, 400, j)
        self.assertIn("EFFACER", j["error"])
        c, j = self.req("POST", "/api/nebula/basculer_base_vierge_production", {"annee_scolaire": "2027-2028"})
        self.assertEqual(c, 400, j)
        self.assertIn("EFFACER", j["error"])
        c, el = self.req("GET", "/api/eleves")
        self.assertTrue(el.get("eleves") or el.get("items"), "rien n'a été effacé sans le mot EFFACER")

    def test_17_route_non_declaree_refusee(self):
        c, j = self.req("GET", "/api/route_inventee_v77")
        self.assertEqual(c, 403, j)
        c, j = self.req("POST", "/api/imprimantes/rechercher", {"query": "8.8.8.8"})
        self.assertEqual(c, 200, j)
        self.assertTrue(j.get("refus_reseau"))

    def test_99_remise_a_neuf_avec_effacer(self):
        c, j = self.req("POST", "/api/reset_vierge", {"confirmation": "EFFACER"})
        self.assertEqual(c, 200, j)
        self.assertTrue(j.get("backup"))
        with self._db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM eleves").fetchone()[0], 0)
            self.assertGreater(db.execute("SELECT COUNT(*) FROM classes").fetchone()[0], 0)


class TestEffacementAtomique(unittest.TestCase):
    def test_tout_ou_rien(self):
        from core.caisse import purge_tables_atomic
        fp = os.path.join(_TMP, "atomic.db")
        conn = sqlite3.connect(fp)
        conn.executescript("CREATE TABLE a(x); CREATE TABLE b(y); INSERT INTO a VALUES (1),(2); INSERT INTO b VALUES (3);"
                           "CREATE TRIGGER t BEFORE DELETE ON b BEGIN SELECT RAISE(ABORT, 'disque plein simulé'); END;")
        conn.commit()
        with self.assertRaises(RuntimeError) as ctx:
            purge_tables_atomic(conn, ["a", "b"])
        self.assertIn("ANNULÉ", str(ctx.exception))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM a").fetchone()[0], 2, "la table a ne doit pas être à moitié vidée")
        conn.close()


if __name__ == "__main__":
    unittest.main()
