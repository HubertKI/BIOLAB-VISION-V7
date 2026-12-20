# -*- coding: utf-8 -*-
"""
BIOLAB_VISION 7.0 NEBULA — v7.4 Hardened · Suite de tests automatisés (unittest, 100 % hors-ligne)

Lancement (depuis le dossier ceg-diabo) :
    python -m unittest discover -s tests -v

Les tests travaillent EXCLUSIVEMENT dans des dossiers temporaires (variable BIOLAB_DATA_DIR) :
la base réelle data/ceg_diabo.db n'est jamais ouverte ni modifiée.

Couverture :
  1. Formule officielle Diabo (devoirs, AJ, ANJ, composition, dispense, arrondi, appréciations)
  2. Bulletins (moyenne générale pondérée = Σ(moy×coef)/Σcoef, rangs, verrou trimestriel)
  3. Clôture financière (totaux recettes/dépenses = SQL, solde, écart)
  4. Sécurité `.biolab` (signature par portée, falsification, aucun hash exporté, rôle forcé,
     usurpation d'un autre professeur, pack auto-signé refusé sur le poste central)
  5. Contrôles d'accès HTTP (premier lancement, CSRF, Origin strict, cookie HttpOnly, RBAC,
     changement de mot de passe obligatoire, révocation, verrouillage après 5 échecs)
"""
import http.cookiejar
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TMP_ROOT = tempfile.mkdtemp(prefix="biolab_tests_")
os.environ["BIOLAB_DATA_DIR"] = os.path.join(_TMP_ROOT, "central")
os.environ["NO_BROWSER"] = "1"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
_VENDOR = os.path.join(ROOT, "vendor")
if os.path.isdir(_VENDOR) and _VENDOR not in sys.path:
    sys.path.insert(0, _VENDOR)

import db_init  # noqa: E402
import server  # noqa: E402
from core.authentication import hash_password_pbkdf2  # noqa: E402
from routes import sync_crypto  # noqa: E402

assert os.path.abspath(db_init.DB_PATH).startswith(_TMP_ROOT), "Sécurité : les tests ne doivent jamais toucher la base réelle"


def _make_db(sub, seed_demo):
    """Crée une base isolée dans <tmp>/<sub> et retourne une connexion."""
    d = os.path.join(_TMP_ROOT, sub)
    os.makedirs(d, exist_ok=True)
    db_init.DB_DIR = d
    db_init.BACKUP_DIR = os.path.join(d, "backups")
    db_init.DB_PATH = os.path.join(d, "ceg_diabo.db")
    db_init.init_db(seed_demo=seed_demo)
    conn = db_init.get_connection()
    server.run_versioned_migrations(conn)
    return conn


def tearDownModule():
    shutil.rmtree(_TMP_ROOT, ignore_errors=True)


# =====================================================================================
# 1. FORMULE OFFICIELLE DU CEG DE DIABO
# =====================================================================================
class TestFormuleDiabo(unittest.TestCase):
    g = staticmethod(db_init.compute_diabo_subject_grade)

    def test_deux_devoirs_et_compo(self):
        r = self.g("12", "14", "", "10", nb_devoirs=2, has_compo=1)
        self.assertEqual(r["moy_devoirs"], 13.0)
        self.assertEqual(r["moy_trim"], 11.2)  # (13 × 0.4) + (10 × 0.6)

    def test_absence_justifiee_ignoree(self):
        r = self.g("AJ", "16", "", "12", nb_devoirs=2, has_compo=1)
        self.assertEqual(r["moy_devoirs"], 16.0)
        self.assertEqual(r["moy_trim"], 13.6)  # (16 × 0.4) + (12 × 0.6)

    def test_absence_non_justifiee_vaut_zero(self):
        r = self.g("ANJ", "16", "", "12", nb_devoirs=2, has_compo=1)
        self.assertEqual(r["moy_devoirs"], 8.0)
        self.assertEqual(r["moy_trim"], 10.4)  # (8 × 0.4) + (12 × 0.6)

    def test_sans_composition(self):
        r = self.g("9", "11", "13", "", nb_devoirs=3, has_compo=0)
        self.assertEqual(r["moy_trim"], 11.0)

    def test_un_seul_devoir(self):
        r = self.g("15", "4", "", "", nb_devoirs=1, has_compo=0)
        self.assertEqual(r["moy_trim"], 15.0)

    def test_compo_anj_vaut_zero(self):
        r = self.g("12", "12", "", "ANJ", nb_devoirs=2, has_compo=1)
        self.assertEqual(r["moy_trim"], 4.8)  # (12 × 0.4) + (0 × 0.6)

    def test_dispense(self):
        r = self.g("12", "12", "", "12", is_dispense=1)
        self.assertEqual(r["status"], "DISP")
        self.assertIsNone(r["moy_trim"])

    def test_virgule_et_bornes(self):
        r = self.g("12,5", "25", "", "", nb_devoirs=2, has_compo=0)
        self.assertEqual(r["moy_trim"], 16.25)  # 25 est borné à 20

    def test_arrondi_scolaire(self):
        self.assertEqual(db_init.round_school(10.125), 10.13)
        self.assertEqual(db_init.round_school(9.994), 9.99)

    def test_appreciations_et_decisions(self):
        a = db_init.appreciation_for_grade
        self.assertEqual([a(6.99), a(7), a(10), a(13), a(16)], ["Faible", "Insuffisant", "Passable", "Bien", "Très bien"])
        self.assertTrue(db_init.decision_annuelle(10).startswith("Admis"))
        self.assertTrue(db_init.decision_annuelle(7).startswith("Autorisé"))


# =====================================================================================
# 2 & 3. BULLETINS ET CLÔTURE FINANCIÈRE (base de démonstration isolée)
# =====================================================================================
class TestBulletinsEtFinances(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = _make_db("calc", seed_demo=True)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def _classe_avec_notes(self):
        row = self.conn.execute(
            "SELECT classe_id, trimestre FROM notes GROUP BY classe_id, trimestre ORDER BY COUNT(*) DESC LIMIT 1"
        ).fetchone()
        self.assertIsNotNone(row, "La base de démonstration doit contenir des notes")
        return row["classe_id"], row["trimestre"]

    def test_moyenne_generale_ponderee(self):
        cid, trim = self._classe_avec_notes()
        res = server.compute_class_bulletins(self.conn, cid, trim)
        self.assertTrue(res["bulletins"])
        verifies = 0
        for b in res["bulletins"]:
            lignes = [l for l in b.get("lignes", []) if l.get("moyenne") is not None and l.get("status") != "DISP"]
            if not lignes or b.get("moyenne") is None:
                continue
            tot_c = sum(float(l["coefficient"]) for l in lignes)
            attendu = db_init.round_school(sum(float(l["moyenne"]) * float(l["coefficient"]) for l in lignes) / tot_c)
            self.assertEqual(int(b["total_coef"]), int(tot_c))
            self.assertAlmostEqual(float(b["moyenne"]), attendu, places=2, msg=b["eleve"]["nom"])
            for l in lignes:
                self.assertEqual(l["appreciation"], db_init.appreciation_for_grade(l["moyenne"]))
            verifies += 1
        self.assertGreater(verifies, 0)

    def test_rangs_coherents(self):
        cid, trim = self._classe_avec_notes()
        res = server.compute_class_bulletins(self.conn, cid, trim)
        notes = [b for b in res["bulletins"] if b.get("moyenne") is not None]
        self.assertTrue(notes)
        notes.sort(key=lambda b: -float(b["moyenne"]))
        self.assertEqual(notes[0]["rang_num"], 1)
        for a, b in zip(notes, notes[1:]):
            self.assertLessEqual(a["rang_num"], b["rang_num"])

    def test_parametres_prives_absents_du_bulletin(self):
        cid, trim = self._classe_avec_notes()
        res = server.compute_class_bulletins(self.conn, cid, trim)
        self.assertNotIn("sync_master_secret", res["parametres"])

    def test_cloture_financiere(self):
        from core.spaces_services import compute_financial_period_summary, create_financial_closure
        rec = self.conn.execute("SELECT COALESCE(SUM(montant),0) FROM paiements WHERE annule = 0").fetchone()[0]
        dep = self.conn.execute("SELECT COALESCE(SUM(montant),0) FROM depenses WHERE annule = 0").fetchone()[0]
        s = compute_financial_period_summary(self.conn, "2000-01-01", "2099-12-31")
        self.assertEqual(s["total_recettes"], rec)
        self.assertEqual(s["total_depenses"], dep)
        self.assertEqual(s["solde_theorique"], rec - dep)
        # v7.7 : une clôture ne peut pas s'étendre dans le futur (elle bloquerait les saisies à venir)
        from datetime import date as _d
        fin = _d.today().strftime("%Y-%m-%d")
        s2 = compute_financial_period_summary(self.conn, "2000-01-01", fin)
        with self.assertRaises(ValueError):
            create_financial_closure(self.conn, {"periode_debut": "2000-01-01", "periode_fin": "2099-12-31"}, "Test")
        res = create_financial_closure(self.conn, {"periode_debut": "2000-01-01", "periode_fin": fin,
                                                   "solde_physique": s2["solde_theorique"] - 500}, "Test")
        self.assertEqual(res["closure"]["ecart"], -500)
        self.assertTrue(res["closure"]["reference"].startswith("PV-CAISSE-"))


# =====================================================================================
# 4. SÉCURITÉ DES FICHIERS .biolab
# =====================================================================================
class TestSecuriteBiolab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.central = _make_db("pack_central", seed_demo=True)
        cls.central.commit()
        cls.directeur = dict(cls.central.execute("SELECT * FROM utilisateurs WHERE role='DIRECTEUR' LIMIT 1").fetchone())
        row = cls.central.execute(
            """SELECT e.id, e.matricule, u.identifiant, u.nom_complet, u.id AS uid FROM enseignants e
               JOIN utilisateurs u ON u.enseignant_id = e.id AND u.role='PROFESSEUR'
               JOIN classe_matieres cm ON cm.enseignant_id = e.id
               ORDER BY e.id LIMIT 1"""
        ).fetchone()
        cls.prof = dict(row)
        cls.autre_prof = dict(cls.central.execute(
            "SELECT id, matricule FROM enseignants WHERE id != ? ORDER BY id LIMIT 1", (cls.prof["id"],)).fetchone())
        cls.pack = server.build_school_reference_pack(cls.central, cls.directeur, target_enseignant_id=cls.prof["id"])
        cls.central.commit()
        cls.home = _make_db("pack_home", seed_demo=False)

    @classmethod
    def tearDownClass(cls):
        cls.central.close()
        cls.home.close()

    def test_01_pack_sans_hash_ni_secret(self):
        txt = json.dumps(self.pack, ensure_ascii=False)
        self.assertNotIn("password_hash", txt)
        self.assertNotIn("pbkdf2", txt.lower())
        self.assertNotIn("sync_master_secret", txt)
        self.assertEqual(self.pack["key_scope"], "ENS:" + self.prof["matricule"])
        self.assertTrue(all(c["role"] == "PROFESSEUR" for c in self.pack["comptes"]))
        self.assertTrue(all(c.get("ens_matricule") == self.prof["matricule"] for c in self.pack["comptes"]))

    def test_02_secret_maitre_aleatoire_par_ecole(self):
        s1 = sync_crypto.get_or_create_master_sync_secret(self.central)
        self.assertEqual(len(s1), 64)
        other = _make_db("pack_other_school", seed_demo=False)
        try:
            self.assertNotEqual(s1, sync_crypto.get_or_create_master_sync_secret(other))
        finally:
            other.close()

    def test_03_pack_auto_signe_refuse_sur_poste_central(self):
        # Un pack embarque sa clé : il ne doit jamais être accepté comme preuve sur le poste central
        forged = dict(self.pack)
        forged["eleves"] = []
        forged = {k: v for k, v in forged.items() if k != "signature_hmac"}
        forged["signature_hmac"] = sync_crypto._hmac_hex(bytes.fromhex(self.pack["home_pack_token"]), forged)
        self.assertFalse(sync_crypto.verify_biolab_pack_secure(self.central, forged))

    def test_04_pack_falsifie_refuse_sur_poste_domicile(self):
        tampered = json.loads(json.dumps(self.pack))
        tampered["annee_scolaire"] = "1999-2000"
        with self.assertRaises(ValueError):
            server.apply_school_reference_pack(self.home, tampered, actor_name="Test")
        self.home.rollback()

    def test_05_import_domicile_role_force_et_comptes_injectes_ignores(self):
        pkg = json.loads(json.dumps(self.pack))
        # Tentative d'élévation : injection d'un compte DIRECTEUR et du compte d'un autre professeur
        pkg["comptes"].append({"identifiant": "Pirate", "nom_complet": "Pirate", "role": "DIRECTEUR",
                               "ens_matricule": self.prof["matricule"], "password_hash": "x"})
        pkg["comptes"].append({"identifiant": "Collegue", "nom_complet": "Collègue", "role": "PROFESSEUR",
                               "ens_matricule": self.autre_prof["matricule"]})
        pkg["parametres"]["reseau_local_autorise"] = "1"
        pkg = {k: v for k, v in pkg.items() if k != "signature_hmac"}
        pkg["signature_hmac"] = sync_crypto._hmac_hex(bytes.fromhex(self.pack["home_pack_token"]), pkg)
        server.apply_school_reference_pack(self.home, pkg, actor_name="Test")
        self.home.commit()
        roles = {r["identifiant"]: r["role"] for r in self.home.execute("SELECT identifiant, role FROM utilisateurs")}
        self.assertEqual(set(roles.values()), {"PROFESSEUR"}, roles)
        self.assertNotIn("Collegue", roles)
        hashes = [r[0] for r in self.home.execute("SELECT password_hash FROM utilisateurs")]
        self.assertTrue(all((h or "") == "" for h in hashes), "Aucun hash ne doit être importé")
        lan = self.home.execute("SELECT valeur FROM parametres WHERE cle='reseau_local_autorise'").fetchone()
        self.assertTrue(lan is None or lan[0] != "1", "Un pack ne doit jamais ouvrir le réseau local")
        self.assertFalse(sync_crypto.is_central_station(self.home))

    def test_06_travail_domicile_accepte_puis_usurpation_refusee(self):
        if not self.home.execute("SELECT 1 FROM parametres WHERE cle='home_pack_scope'").fetchone():
            self.test_05_import_domicile_role_force_et_comptes_injectes_ignores()
        u = dict(self.home.execute("SELECT * FROM utilisateurs WHERE role='PROFESSEUR' LIMIT 1").fetchone())
        work = server.build_work_package(self.home, u)
        self.assertEqual(work["key_scope"], "ENS:" + self.prof["matricule"])
        self.assertNotIn("home_pack_token", work)
        self.assertTrue(sync_crypto.verify_biolab_pack_secure(self.central, work))

        # Usurpation : se faire passer pour un autre professeur avec SA propre clé
        spoof = {k: v for k, v in work.items() if k != "signature_hmac"}
        spoof["prof_matricule"] = self.autre_prof["matricule"]
        spoof["signature_hmac"] = sync_crypto._hmac_hex(bytes.fromhex(self.pack["home_pack_token"]), spoof)
        self.assertFalse(sync_crypto.verify_biolab_pack_secure(self.central, spoof))

        # Élévation : se déclarer CENSEUR
        esc = {k: v for k, v in work.items() if k != "signature_hmac"}
        esc["author_role"] = "CENSEUR"
        esc["signature_hmac"] = sync_crypto._hmac_hex(bytes.fromhex(self.pack["home_pack_token"]), esc)
        self.assertFalse(sync_crypto.verify_biolab_pack_secure(self.central, esc))

        # Modification d'une note après signature
        if work.get("notes"):
            mod = json.loads(json.dumps(work))
            mod["notes"][0]["composition"] = "20"
            self.assertFalse(sync_crypto.verify_biolab_pack_secure(self.central, mod))

    def test_07_fusion_limitee_aux_classes_du_professeur(self):
        u = dict(self.home.execute("SELECT * FROM utilisateurs WHERE role='PROFESSEUR' LIMIT 1").fetchone()) \
            if self.home.execute("SELECT 1 FROM utilisateurs WHERE role='PROFESSEUR'").fetchone() else None
        if u is None:
            self.skipTest("poste domicile non initialisé")
        work = server.build_work_package(self.home, u)
        allowed = {(r["classe_nom"], r["matiere_code"]) for r in self.central.execute(
            """SELECT c.nom AS classe_nom, m.code AS matiere_code FROM classe_matieres cm
               JOIN classes c ON c.id=cm.classe_id JOIN matieres m ON m.id=cm.matiere_id WHERE cm.enseignant_id=?""",
            (self.prof["id"],))}
        foreign = self.central.execute(
            """SELECT c.nom AS classe_nom, m.code AS matiere_code FROM classe_matieres cm
               JOIN classes c ON c.id=cm.classe_id JOIN matieres m ON m.id=cm.matiere_id
               WHERE cm.enseignant_id != ? LIMIT 1""", (self.prof["id"],)).fetchone()
        el = self.central.execute("SELECT e.matricule, e.nom, e.prenom FROM eleves e JOIN classes c ON c.id=e.classe_id WHERE c.nom=? LIMIT 1",
                                  (foreign["classe_nom"],)).fetchone()
        intrus = {"classe_nom": foreign["classe_nom"], "matiere_code": foreign["matiere_code"], "trimestre": 1,
                  "eleve_matricule": el["matricule"], "eleve_nom": el["nom"], "eleve_prenom": el["prenom"],
                  "devoir1": "20", "devoir2": "20", "devoir3": "", "composition": "20", "dispense": 0,
                  "appreciation_perso": "", "updated_at": "2099-01-01 00:00"}
        self.assertNotIn((foreign["classe_nom"], foreign["matiere_code"]), allowed)
        pkg = {k: v for k, v in work.items() if k != "signature_hmac"}
        pkg["notes"] = list(pkg.get("notes") or []) + [intrus]
        pkg["signature_hmac"] = sync_crypto._hmac_hex(bytes.fromhex(self.pack["home_pack_token"]), pkg)
        before = self.central.execute(
            """SELECT n.composition FROM notes n JOIN eleves e ON e.id=n.eleve_id JOIN matieres m ON m.id=n.matiere_id
               WHERE e.matricule=? AND m.code=? AND n.trimestre=1""", (el["matricule"], foreign["matiere_code"])).fetchone()
        try:
            server.merge_work_package(self.central, pkg, self.directeur)
        except ValueError:
            pass
        after = self.central.execute(
            """SELECT n.composition FROM notes n JOIN eleves e ON e.id=n.eleve_id JOIN matieres m ON m.id=n.matiere_id
               WHERE e.matricule=? AND m.code=? AND n.trimestre=1""", (el["matricule"], foreign["matiere_code"])).fetchone()
        self.central.rollback()
        self.assertEqual(before[0] if before else None, after[0] if after else None,
                         "Une note hors des classes du professeur ne doit jamais être fusionnée")


# =====================================================================================
# 5. CONTRÔLES D'ACCÈS HTTP (serveur réel lancé sur un port libre, base vierge isolée)
# =====================================================================================
def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class TestControlesHTTP(unittest.TestCase):
    PWD_DIR = "Diabo-Direction-2026!"

    @classmethod
    def setUpClass(cls):
        cls.data_dir = os.path.join(_TMP_ROOT, "http")
        os.makedirs(cls.data_dir, exist_ok=True)
        cls.port = _free_port()
        env = dict(os.environ, BIOLAB_DATA_DIR=cls.data_dir, NO_BROWSER="1", PYTHONIOENCODING="utf-8")
        cls.log = open(os.path.join(_TMP_ROOT, "http_server.log"), "w")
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
            raise RuntimeError("Le serveur de test n'a pas démarré")
        cls.dir_jar = http.cookiejar.CookieJar()

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except Exception:
            cls.proc.kill()
        cls.log.close()

    # ---------- utilitaire ----------
    def req(self, method, path, body=None, jar=None, csrf=True, origin=None, raw=False):
        h = {"Content-Type": "application/json"}
        if csrf:
            h["X-Requested-With"] = "BIOLAB-NEBULA"
        if origin:
            h["Origin"] = origin
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(self.base + path, data=data, headers=h, method=method)
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)) if jar is not None else urllib.request.build_opener()
        try:
            resp = opener.open(r, timeout=15)
            code, txt, hd = resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as e:
            code, txt, hd = e.code, e.read(), e.headers
        if raw:
            return code, txt, hd
        try:
            return code, json.loads(txt or b"{}"), hd
        except ValueError:
            return code, {"_raw": txt[:200]}, hd

    def _db(self):
        import sqlite3
        c = sqlite3.connect(os.path.join(self.data_dir, "ceg_diabo.db"), timeout=10)
        c.row_factory = sqlite3.Row
        return c

    # ---------- tests (ordre alphabétique = ordre d'exécution) ----------
    def test_01_base_vierge_et_profils_masques(self):
        c, j, _ = self.req("GET", "/api/auth/public_profiles")
        self.assertEqual(c, 200)
        self.assertTrue(j["setup_required"])
        self.assertEqual(j["profiles"], [], "Aucun identifiant ne doit être listé avant connexion")
        self.assertEqual(j["min_password_length"], 8)
        db = self._db()
        self.assertEqual(db.execute("SELECT COUNT(*) FROM eleves").fetchone()[0], 0)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM utilisateurs").fetchone()[0], 0)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM classes").fetchone()[0], 8)
        db.close()

    def test_02_assistant_premier_lancement(self):
        c, j, _ = self.req("POST", "/api/auth/first_run_setup", {"identifiant": "Directeur", "password": "court"})
        self.assertEqual(c, 400)
        c, j, hd = self.req("POST", "/api/auth/first_run_setup",
                            {"identifiant": "Directeur", "nom_complet": "M. le Directeur", "password": self.PWD_DIR,
                             "charger_jeu_essai": True}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        self.assertIn("user", j)
        cookie = hd.get("Set-Cookie", "")
        self.assertIn("ceg_session=", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertNotIn("token", j, "Le jeton ne doit jamais être exposé au JavaScript")
        c, j, _ = self.req("POST", "/api/auth/first_run_setup", {"identifiant": "X", "password": "AutreMotDePasse9"})
        self.assertEqual(c, 400, "L'assistant ne doit fonctionner qu'une seule fois")

    def test_03_directeur_accede_aux_donnees(self):
        c, j, hd = self.req("GET", "/api/eleves", jar=self.dir_jar)
        self.assertEqual(c, 200)
        self.assertGreater(len(j.get("eleves", j.get("items", []))), 0)
        self.assertEqual(hd.get("X-Frame-Options", "").upper() in ("DENY", "SAMEORIGIN"), True)
        c, j, _ = self.req("GET", "/api/bootstrap", jar=self.dir_jar)
        self.assertEqual(c, 200)
        self.assertNotIn("sync_master_secret", json.dumps(j))
        self.assertNotIn("password_hash", json.dumps(j))

    def test_04_csrf_et_origin_stricts(self):
        # Toute requête modifiante sans l'en-tête anti-CSRF est refusée (les GET restent protégés par
        # le cookie SameSite=Strict + contrôle strict de l'Origin)
        for m, p in (("POST", "/api/eleves"), ("PUT", "/api/eleves/1"), ("DELETE", "/api/eleves/1"), ("POST", "/api/auth/login")):
            c, _, _ = self.req(m, p, body={} if m != "DELETE" else None, jar=self.dir_jar, csrf=False)
            self.assertEqual(c, 403, f"{m} {p} sans X-Requested-With")
        for evil in ("http://evil.com", f"http://127.0.0.1:{self.port}.evil.com", "http://10.evil.org", "null",
                     f"http://evil.com@127.0.0.1:{self.port}", "http://127.0.0.1.nip.io", "http://192.168.1.20:8088"):
            c, _, _ = self.req("GET", "/api/eleves", jar=self.dir_jar, origin=evil)
            self.assertEqual(c, 403, evil)
        c, _, _ = self.req("GET", "/api/eleves", jar=self.dir_jar, origin=f"http://127.0.0.1:{self.port}")
        self.assertEqual(c, 200)
        c, _, hd = self.req("OPTIONS", "/api/eleves", origin="http://evil.com")
        self.assertEqual(c, 403)
        self.assertNotEqual(hd.get("Access-Control-Allow-Origin"), "*")

    def test_05_tous_les_verbes_proteges(self):
        for m, p in (("GET", "/api/eleves"), ("POST", "/api/eleves"), ("PUT", "/api/eleves/1"),
                     ("DELETE", "/api/eleves/1"), ("GET", "/api/backup/ceg_diabo.db"), ("GET", "/api/caisse")):
            c, _, _ = self.req(m, p, body={} if m in ("POST", "PUT") else None)
            self.assertEqual(c, 401, f"{m} {p}")

    def test_06_mot_de_passe_obligatoire_puis_rbac(self):
        c, j, _ = self.req("POST", "/api/utilisateurs", {"identifiant": "Censeur", "nom_complet": "M. le Censeur",
                                                          "role": "CENSEUR", "password": "court"}, jar=self.dir_jar)
        self.assertEqual(c, 400, "Mot de passe provisoire < 8 caractères refusé")
        c, j, _ = self.req("POST", "/api/utilisateurs", {"identifiant": "Censeur", "nom_complet": "M. le Censeur",
                                                          "role": "CENSEUR", "password": "Provisoire-1"}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        ident = "Censeur"
        jar = http.cookiejar.CookieJar()
        c, j, _ = self.req("POST", "/api/auth/login", {"identifiant": ident, "password": "Provisoire-1"}, jar=jar)
        self.assertEqual(c, 200, j)
        self.assertTrue(j["must_change_password"])
        c, j, _ = self.req("GET", "/api/eleves", jar=jar)
        self.assertEqual(c, 403)
        self.assertTrue(j.get("must_change_password"))
        c, _, _ = self.req("POST", "/api/auth/change_password", {"ancien_mdp": "Provisoire-1", "nouveau_mdp": "1234567"}, jar=jar)
        self.assertEqual(c, 400)
        c, j, _ = self.req("POST", "/api/auth/change_password", {"ancien_mdp": "Provisoire-1", "nouveau_mdp": "Censorat-Diabo-26"}, jar=jar)
        self.assertEqual(c, 200, j)
        self.assertEqual(self.req("GET", "/api/eleves", jar=jar)[0], 200)
        # RBAC : le Censeur n'a accès ni à la caisse, ni aux sauvegardes, ni aux clôtures financières
        self.assertEqual(self.req("GET", "/api/caisse", jar=jar)[0], 403)
        self.assertEqual(self.req("GET", "/api/backup/ceg_diabo.db", jar=jar, raw=True)[0], 403)
        self.assertEqual(self.req("POST", "/api/nebula/clotures_financieres", {}, jar=jar)[0], 403)
        type(self).censeur_jar = jar

    def test_07_professeur_limite_a_ses_classes(self):
        db = self._db()
        try:
            row, other = self._prepare_prof(db)
        finally:
            db.close()
        jar = http.cookiejar.CookieJar()
        self._prof_checks(row, other, jar)

    def _prepare_prof(self, db):
        row = db.execute(
            """SELECT u.identifiant, cm.enseignant_id, cm.classe_id, cm.matiere_id FROM utilisateurs u
               JOIN classe_matieres cm ON cm.enseignant_id = u.enseignant_id WHERE u.role='PROFESSEUR' LIMIT 1""").fetchone()
        other = db.execute("SELECT classe_id, matiere_id FROM classe_matieres WHERE enseignant_id != ? LIMIT 1",
                           (row["enseignant_id"],)).fetchone()
        db.execute("UPDATE utilisateurs SET password_hash=?, must_change_password=0 WHERE identifiant=?",
                   (hash_password_pbkdf2("Prof-Diabo-2026"), row["identifiant"]))
        db.commit()
        return row, other

    def _prof_checks(self, row, other, jar):
        c, j, _ = self.req("POST", "/api/auth/login", {"identifiant": row["identifiant"], "password": "Prof-Diabo-2026"}, jar=jar)
        self.assertEqual(c, 200, j)
        self.assertEqual(self.req("GET", f"/api/notes_grille?classe_id={row['classe_id']}&matiere_id={row['matiere_id']}&trimestre=1", jar=jar)[0], 200)
        self.assertEqual(self.req("GET", f"/api/notes_grille?classe_id={other['classe_id']}&matiere_id={other['matiere_id']}&trimestre=1", jar=jar)[0], 403)
        self.assertEqual(self.req("POST", "/api/notes_grille", {"classe_id": other["classe_id"], "matiere_id": other["matiere_id"],
                                                                "trimestre": 1, "lignes": []}, jar=jar)[0], 403)
        for p in ("/api/caisse", "/api/enseignants", "/api/utilisateurs", "/api/nebula/alertes_securite"):
            self.assertIn(self.req("GET", p, jar=jar)[0], (403, 404), p)

    def test_08_audit_ancienne_nouvelle_valeur_et_alerte_post_verrou(self):
        db = self._db()
        try:
            cm = db.execute("SELECT classe_id, matiere_id FROM classe_matieres LIMIT 1").fetchone()
            el = db.execute("SELECT id FROM eleves WHERE classe_id=? AND statut_actif='Actif' LIMIT 1", (cm["classe_id"],)).fetchone()
        finally:
            db.close()
        cid, mid = cm["classe_id"], cm["matiere_id"]
        self.assertEqual(self.req("POST", "/api/trimestre_verrou", {"classe_id": cid, "trimestre": 1, "verrouille": True}, jar=self.dir_jar)[0], 200)
        c, j, _ = self.req("POST", "/api/notes_grille", {"classe_id": cid, "matiere_id": mid, "trimestre": 1,
                                                         "lignes": [{"eleve_id": el["id"], "devoir1": "11"}]}, jar=self.dir_jar)
        self.assertEqual(c, 403, "Trimestre verrouillé : modification refusée")
        self.assertEqual(self.req("POST", "/api/trimestre_verrou", {"classe_id": cid, "trimestre": 1, "verrouille": False}, jar=self.dir_jar)[0], 200)
        for vals in (("12", "9", "13"), ("17.5", "9", "13")):  # saisie, puis MODIFICATION d'une note existante
            c, j, _ = self.req("POST", "/api/notes_grille", {"classe_id": cid, "matiere_id": mid, "trimestre": 1, "nb_devoirs": 2,
                                                             "lignes": [{"eleve_id": el["id"], "devoir1": vals[0], "devoir2": vals[1],
                                                                         "composition": vals[2]}]}, jar=self.dir_jar)
            self.assertEqual(c, 200, j)
        # Un élève d'une autre classe ne peut pas être injecté dans cette grille
        db = self._db()
        try:
            intrus = db.execute("SELECT id FROM eleves WHERE classe_id != ? LIMIT 1", (cid,)).fetchone()
        finally:
            db.close()
        if intrus:
            self.req("POST", "/api/notes_grille", {"classe_id": cid, "matiere_id": mid, "trimestre": 1,
                                                   "lignes": [{"eleve_id": intrus["id"], "devoir1": "20"}]}, jar=self.dir_jar)
            db = self._db()
            try:
                n = db.execute("SELECT COUNT(*) FROM notes WHERE eleve_id=? AND classe_id=?", (intrus["id"], cid)).fetchone()[0]
            finally:
                db.close()
            self.assertEqual(n, 0)
        db = self._db()
        aud = db.execute("SELECT * FROM journal_audit ORDER BY id DESC LIMIT 20").fetchall()
        db.close()
        self.assertTrue(any("→" in (a["details"] or "") or "->" in (a["details"] or "") for a in aud), "Audit ancienne→nouvelle valeur attendu")
        self.assertTrue(any((a["ip_source"] or "") == "127.0.0.1" for a in aud), "IP source attendue dans le journal")
        c, j, _ = self.req("GET", "/api/nebula/alertes_securite", jar=self.dir_jar)
        self.assertEqual(c, 200)
        self.assertTrue(any(a.get("categorie") == "NOTES_APRES_DEVERROUILLAGE" for a in j.get("alertes", [])), j)

    def test_09_pack_ecole_par_enseignant(self):
        c, j, _ = self.req("GET", "/api/sync/export_pack_ecole", jar=self.dir_jar)
        self.assertEqual(c, 400, "Un Pack École doit cibler un enseignant précis")
        db = self._db()
        eid = db.execute("SELECT id FROM enseignants LIMIT 1").fetchone()[0]
        db.close()
        c, txt, _ = self.req("GET", f"/api/sync/export_pack_ecole?enseignant_id={eid}", jar=self.dir_jar, raw=True)
        self.assertEqual(c, 200)
        body = txt.decode("utf-8")
        self.assertNotIn("password_hash", body)
        self.assertNotIn("pbkdf2", body.lower())
        self.assertNotIn("sync_master_secret", body)
        # Ré-import du propre pack sur le poste central : refusé (clé embarquée)
        c, j, _ = self.req("POST", "/api/sync/fusionner_fichiers", {"packages": [body]}, jar=self.dir_jar)
        ok_any = c == 200 and any(r.get("ok") for r in j.get("resultats", []))
        self.assertFalse(ok_any, j)

    def test_10_sauvegarde_chiffree(self):
        c, j, _ = self.req("POST", "/api/nebula/backups/chiffrer_usb", {"passphrase": "court"}, jar=self.dir_jar)
        self.assertEqual(c, 400)
        c, j, _ = self.req("POST", "/api/nebula/backups/chiffrer_usb", {"passphrase": "Phrase-Secrete-USB-2026"}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        self.assertTrue(j.get("filename", "").endswith(".biolabsave") or j.get("filename"))
        from core.backup import decrypt_backup_bytes
        path = None
        for root, _, files in os.walk(self.data_dir):
            if j["filename"] in files:
                path = os.path.join(root, j["filename"])
        self.assertIsNotNone(path)
        blob = open(path, "rb").read()
        self.assertNotIn(b"SQLite format 3", blob[:64])
        self.assertTrue(decrypt_backup_bytes(blob, "Phrase-Secrete-USB-2026").startswith(b"SQLite format 3"))
        with self.assertRaises(Exception):
            decrypt_backup_bytes(blob, "Mauvaise-Phrase-2026")

    def test_10b_restauration_usb_cli(self):
        enc = [f for f in os.listdir(os.path.join(self.data_dir, "backups")) if f.endswith(".biolab_enc")]
        self.assertTrue(enc)
        src = os.path.join(self.data_dir, "backups", enc[0])
        env = dict(os.environ, BIOLAB_DATA_DIR=self.data_dir)
        code = ("import server,sys; sys.exit(server._cli_restore_encrypted_usb(sys.argv[1], sys.argv[2]))")
        bad = subprocess.run([sys.executable, "-c", code, src, "Mauvaise-Phrase-2026"], cwd=ROOT, env=env, capture_output=True, timeout=60)
        self.assertEqual(bad.returncode, 3)
        ok = subprocess.run([sys.executable, "-c", code, src, "Phrase-Secrete-USB-2026"], cwd=ROOT, env=env, capture_output=True, timeout=60)
        self.assertEqual(ok.returncode, 0, ok.stdout.decode("utf-8", "replace"))
        self.assertTrue(any(f.startswith("Restauree_USB_") for f in os.listdir(os.path.join(self.data_dir, "backups"))))

    def test_11_revocation_de_session(self):
        jar = getattr(type(self), "censeur_jar", None)
        if jar is None:
            self.skipTest("session censeur absente")
        self.assertEqual(self.req("POST", "/api/auth/logout", {}, jar=jar)[0], 200)
        self.assertEqual(self.req("GET", "/api/eleves", jar=jar)[0], 401)

    def test_99_verrouillage_apres_5_echecs(self):
        ident = "Intendant"
        c, j, _ = self.req("POST", "/api/utilisateurs", {"identifiant": ident, "nom_complet": "M. l'Intendant",
                                                          "role": "INTENDANT", "password": "Caisse-Diabo-26"}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        for i in range(5):
            c, _, _ = self.req("POST", "/api/auth/login", {"identifiant": ident, "password": f"faux{i}xxxx"})
            self.assertEqual(c, 401 if i < 4 else 429, f"tentative {i + 1}")
        c, j, _ = self.req("POST", "/api/auth/login", {"identifiant": ident, "password": "Caisse-Diabo-26"})
        self.assertEqual(c, 429, "Même le bon mot de passe est refusé pendant 5 minutes")
        self.assertTrue(j.get("locked"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
