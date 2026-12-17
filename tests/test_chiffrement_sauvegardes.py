# -*- coding: utf-8 -*-
"""
BIOLAB_VISION — Chiffrement automatique des sauvegardes (phrase fixe définie par le Directeur).

Principe testé : une fois la phrase configurée dans Paramètres > Sauvegardes, la tâche nocturne
(sauvegarde quotidienne + copie USB) et toute sauvegarde locale (manuelle, avant clôture d'année,
avant remise à neuf, secours avant restauration) sont automatiquement chiffrées (.biolab_enc),
sans qu'un humain doive retaper la phrase à chaque fois.

Couverture :
  1. La phrase (`backup_passphrase`) n'est jamais exposée au client (bootstrap, /api/parametres).
  2. Elle ne peut pas être définie via la route générique /api/parametres (réservée aux routes dédiées).
  3. Seul le Directeur peut la définir ou la désactiver.
  4. Une fois activée : sauvegarde manuelle, sauvegarde quotidienne automatique et vérification/
     consultation/restauration fonctionnent de bout en bout avec la phrase stockée, sans ressaisie.
  5. Une fois désactivée : les sauvegardes suivantes redeviennent en clair ; les anciennes sauvegardes
     chiffrées restent intactes et signalées comme telles.

Les tests travaillent EXCLUSIVEMENT dans des dossiers temporaires (BIOLAB_DATA_DIR) :
la base réelle data/ceg_diabo.db n'est jamais ouverte ni modifiée.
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
_VENDOR = os.path.join(ROOT, "vendor")
if os.path.isdir(_VENDOR) and _VENDOR not in sys.path:
    sys.path.insert(0, _VENDOR)

_TMP_ROOT = tempfile.mkdtemp(prefix="biolab_tests_chiffrement_")


def tearDownModule():
    shutil.rmtree(_TMP_ROOT, ignore_errors=True)


def _free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


# =====================================================================================
# 1. FONCTIONS BAS NIVEAU (lecture/écriture de la phrase, sans passer par le serveur HTTP)
# =====================================================================================
class TestFonctionsChiffrementBasNiveau(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("CREATE TABLE parametres (cle TEXT PRIMARY KEY, valeur TEXT)")

    def test_aucune_phrase_par_defaut(self):
        from core.backup import get_backup_passphrase
        self.assertEqual(get_backup_passphrase(self.conn), "")

    def test_definir_puis_lire_la_phrase(self):
        from core.backup import get_backup_passphrase, set_backup_passphrase
        set_backup_passphrase(self.conn, "Phrase-Robuste-2026")
        self.assertEqual(get_backup_passphrase(self.conn), "Phrase-Robuste-2026")

    def test_phrase_trop_courte_refusee(self):
        from core.backup import set_backup_passphrase
        with self.assertRaises(ValueError):
            set_backup_passphrase(self.conn, "court")

    def test_remplacer_la_phrase(self):
        from core.backup import get_backup_passphrase, set_backup_passphrase
        set_backup_passphrase(self.conn, "Premiere-Phrase-2026")
        set_backup_passphrase(self.conn, "Nouvelle-Phrase-2026")
        self.assertEqual(get_backup_passphrase(self.conn), "Nouvelle-Phrase-2026")

    def test_desactiver_conserve_la_phrase_pour_les_anciennes_sauvegardes(self):
        # Désactiver doit seulement arrêter de CHIFFRER les prochaines sauvegardes : la phrase reste
        # mémorisée, sinon les sauvegardes déjà chiffrées deviendraient illisibles pour toujours.
        from core.backup import (clear_backup_passphrase, get_active_backup_passphrase,
                                  get_backup_passphrase, is_backup_encryption_active, set_backup_passphrase)
        set_backup_passphrase(self.conn, "Phrase-A-Conserver-2026")
        self.assertTrue(is_backup_encryption_active(self.conn))
        clear_backup_passphrase(self.conn)
        self.assertFalse(is_backup_encryption_active(self.conn))
        self.assertEqual(get_backup_passphrase(self.conn), "Phrase-A-Conserver-2026",
                          "la phrase doit rester mémorisée pour pouvoir lire les anciennes sauvegardes")
        self.assertEqual(get_active_backup_passphrase(self.conn), "",
                          "mais ne doit plus être utilisée pour chiffrer de nouvelles sauvegardes")

    def test_cle_privee_jamais_exportable(self):
        from routes.sync_crypto import NON_IMPORTABLE_PARAM_KEYS, PRIVATE_PARAM_KEYS, strip_private_params
        self.assertIn("backup_passphrase", PRIVATE_PARAM_KEYS)
        self.assertIn("backup_passphrase", NON_IMPORTABLE_PARAM_KEYS)
        self.assertNotIn("backup_passphrase", strip_private_params({"backup_passphrase": "x", "ville": "Diabo"}))

    def test_sauvegarde_quotidienne_bascule_extension_selon_la_phrase(self):
        from core import backup as backup_mod
        tmp_dir = tempfile.mkdtemp(prefix="biolab_daily_")
        old_backup_dir, old_db_path = backup_mod.BACKUP_DIR, backup_mod.DB_PATH
        backup_mod.BACKUP_DIR = tmp_dir
        backup_mod.DB_PATH = os.path.join(tmp_dir, "ceg_diabo.db")
        try:
            src = sqlite3.connect(backup_mod.DB_PATH)
            src.execute("CREATE TABLE parametres (cle TEXT PRIMARY KEY, valeur TEXT)")
            src.commit()

            res_plain = backup_mod.ensure_daily_automatic_backup(conn=src, keep_days=14)
            self.assertTrue(res_plain["created"])
            self.assertFalse(res_plain["encrypted"])
            self.assertTrue(res_plain["daily_file"].endswith(".db"))

            backup_mod.set_backup_passphrase(src, "Phrase-Quotidienne-2026")
            src.commit()
            for fn in os.listdir(tmp_dir):
                os.remove(os.path.join(tmp_dir, fn)) if fn.startswith("Auto_Quotidienne_") else None
            res_enc = backup_mod.ensure_daily_automatic_backup(conn=src, keep_days=14)
            self.assertTrue(res_enc["created"])
            self.assertTrue(res_enc["encrypted"])
            self.assertTrue(res_enc["daily_file"].endswith(".biolab_enc"))
            fpath = os.path.join(tmp_dir, res_enc["daily_file"])
            with open(fpath, "rb") as f:
                blob = f.read()
            self.assertNotIn(b"SQLite format 3", blob[:64])
            decrypted = backup_mod.decrypt_backup_bytes(blob, "Phrase-Quotidienne-2026")
            self.assertTrue(decrypted.startswith(b"SQLite format 3"))
            src.close()
        finally:
            backup_mod.BACKUP_DIR, backup_mod.DB_PATH = old_backup_dir, old_db_path
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_copie_usb_recopie_le_fichier_chiffre_tel_quel(self):
        from core import backup as backup_mod
        tmp_dir = tempfile.mkdtemp(prefix="biolab_usb_enc_")
        old_backup_dir = backup_mod.BACKUP_DIR
        backup_mod.BACKUP_DIR = tmp_dir
        try:
            enc_name = "Auto_Quotidienne_2026-12-17.biolab_enc"
            with open(os.path.join(tmp_dir, enc_name), "wb") as f:
                f.write(b"BIOLAB_ENC_V1\ncontenu-chiffre-simule")
            cle = os.path.join(tmp_dir, "cle_usb")
            os.makedirs(os.path.join(cle, backup_mod.USB_MARKER_DIR))
            copied = backup_mod.copy_daily_backups_to_usb(drives=[cle], keep=14)
            self.assertEqual(len(copied), 1)
            self.assertTrue(os.path.isfile(os.path.join(cle, backup_mod.USB_MARKER_DIR, enc_name)))
        finally:
            backup_mod.BACKUP_DIR = old_backup_dir
            shutil.rmtree(tmp_dir, ignore_errors=True)


# =====================================================================================
# 2. PARCOURS COMPLET VIA LE SERVEUR HTTP (activation, usage quotidien, désactivation)
# =====================================================================================
class TestChiffrementAutoSauvegardesHTTP(unittest.TestCase):
    PWD_DIR = "Diabo-Chiffrement-2026!"

    @classmethod
    def setUpClass(cls):
        cls.data_dir = os.path.join(_TMP_ROOT, "central")
        os.makedirs(cls.data_dir, exist_ok=True)
        cls.port = _free_port()
        env = dict(os.environ, BIOLAB_DATA_DIR=cls.data_dir, NO_BROWSER="1", PYTHONIOENCODING="utf-8")
        cls.log = open(os.path.join(_TMP_ROOT, "server.log"), "w")
        cls.proc = subprocess.Popen(
            [sys.executable, "-u", "server.py", "--port", str(cls.port), "--bind", "127.0.0.1"],
            cwd=ROOT, env=env, stdout=cls.log, stderr=subprocess.STDOUT,
        )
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
        c, j, _ = cls.req("POST", "/api/auth/first_run_setup",
                           {"identifiant": "Directeur", "nom_complet": "M. le Directeur",
                            "password": cls.PWD_DIR, "charger_jeu_essai": True}, jar=cls.dir_jar)
        assert c == 200, j

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except Exception:
            cls.proc.kill()
        cls.log.close()

    @classmethod
    def req(cls, method, path, body=None, jar=None):
        h = {"Content-Type": "application/json", "X-Requested-With": "BIOLAB-NEBULA"}
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(cls.base + path, data=data, headers=h, method=method)
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)) if jar is not None else urllib.request.build_opener()
        try:
            resp = opener.open(r, timeout=15)
            code, txt = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            code, txt = e.code, e.read()
        try:
            return code, json.loads(txt or b"{}"), None
        except ValueError:
            return code, {"_raw": txt[:200]}, None

    # ---------- tests (ordre alphabétique = ordre d'exécution) ----------

    def test_01_phrase_jamais_exposee_au_client(self):
        c, j, _ = self.req("GET", "/api/bootstrap", jar=self.dir_jar)
        self.assertEqual(c, 200)
        self.assertNotIn("backup_passphrase", json.dumps(j))

    def test_02_definir_phrase_refusee_si_trop_courte(self):
        c, j, _ = self.req("POST", "/api/nebula/backups/phrase_auto",
                            {"action": "definir", "passphrase": "court"}, jar=self.dir_jar)
        self.assertEqual(c, 400)

    def test_03_route_generique_parametres_ignore_la_phrase(self):
        c, j, _ = self.req("POST", "/api/parametres",
                            {"backup_passphrase": "Tentative-Par-La-Bande-99"}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        self.assertNotIn("backup_passphrase", json.dumps(j))
        c, j, _ = self.req("GET", "/api/nebula/archives", jar=self.dir_jar)
        self.assertFalse(j.get("chiffrement_auto_actif"))

    def test_04_role_non_directeur_refuse(self):
        c, j, _ = self.req("POST", "/api/utilisateurs",
                            {"identifiant": "CenseurChiff", "nom_complet": "Mme la Censeure",
                             "role": "CENSEUR", "password": "Censorat-Chiffrement-1"}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        jar = http.cookiejar.CookieJar()
        c, j, _ = self.req("POST", "/api/auth/login",
                            {"identifiant": "CenseurChiff", "password": "Censorat-Chiffrement-1"}, jar=jar)
        self.assertEqual(c, 200, j)
        c, _, _ = self.req("POST", "/api/auth/change_password",
                            {"ancien_mdp": "Censorat-Chiffrement-1", "nouveau_mdp": "Censorat-Chiffrement-Change-1"}, jar=jar)
        self.assertEqual(c, 200)
        c, j, _ = self.req("POST", "/api/nebula/backups/phrase_auto",
                            {"action": "definir", "passphrase": "Peu-Importe-1234"}, jar=jar)
        self.assertEqual(c, 403)

    def test_05_activation_chiffre_les_sauvegardes_manuelles(self):
        c, j, _ = self.req("POST", "/api/backups/creer", {}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        self.assertTrue(j["filename"].endswith(".db"), "avant activation : sauvegarde en clair")

        c, j, _ = self.req("POST", "/api/nebula/backups/phrase_auto",
                            {"action": "definir", "passphrase": "Phrase-Fixe-Diabo-2026"}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        self.assertTrue(j["configuree"])

        c, j, _ = self.req("GET", "/api/nebula/archives", jar=self.dir_jar)
        self.assertEqual(c, 200)
        self.assertTrue(j["chiffrement_auto_actif"])

        c, j, _ = self.req("POST", "/api/backups/creer", {}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        enc_name = j["filename"]
        self.assertTrue(enc_name.endswith(".biolab_enc"), enc_name)
        with open(os.path.join(self.data_dir, "backups", enc_name), "rb") as f:
            blob = f.read()
        self.assertNotIn(b"SQLite format 3", blob[:64], "jamais écrit en clair une fois le chiffrement actif")
        type(self).enc_filename = enc_name

    def test_06_verifier_et_consulter_une_sauvegarde_chiffree(self):
        c, j, _ = self.req("POST", "/api/nebula/backups/verifier",
                            {"filename": self.enc_filename}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        self.assertTrue(j["ok"])
        self.assertTrue(j["encrypted"])
        self.assertEqual(j["integrity"], "ok")

        c, j, _ = self.req("GET", f"/api/nebula/archives/consulter?filename={self.enc_filename}", jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        self.assertTrue(j.get("ok"))
        self.assertGreater(len(j.get("eleves", [])), 0)
        self.assertEqual(j["filename"], self.enc_filename, "le nom affiché reste celui du fichier chiffré")

        c, j, _ = self.req("GET", "/api/nebula/archives", jar=self.dir_jar)
        entry = next(a for a in j["archives"] if a["filename"] == self.enc_filename)
        self.assertTrue(entry["encrypted"])
        self.assertTrue(entry["integrity_ok"])

    def test_07_sauvegarde_quotidienne_automatique_devient_chiffree(self):
        # core.backup.DB_PATH / BACKUP_DIR sont figés à l'import dans CE processus de test, qui n'a pas
        # BIOLAB_DATA_DIR=self.data_dir (seul le sous-processus serveur l'a). On les repointe temporairement
        # vers la même base que le serveur de test, pour appeler la tâche automatique en conditions réelles.
        from core import backup as backup_mod
        old_backup_dir, old_db_path = backup_mod.BACKUP_DIR, backup_mod.DB_PATH
        backup_mod.BACKUP_DIR = os.path.join(self.data_dir, "backups")
        backup_mod.DB_PATH = os.path.join(self.data_dir, "ceg_diabo.db")
        try:
            res = backup_mod.ensure_daily_automatic_backup(keep_days=14)
            self.assertTrue(res["encrypted"])
            self.assertTrue(res["daily_file"].endswith(".biolab_enc"))
            with open(os.path.join(backup_mod.BACKUP_DIR, res["daily_file"]), "rb") as f:
                blob = f.read()
            self.assertNotIn(b"SQLite format 3", blob[:64])
        finally:
            backup_mod.BACKUP_DIR, backup_mod.DB_PATH = old_backup_dir, old_db_path

    def test_08_restauration_depuis_une_sauvegarde_chiffree(self):
        c, j, _ = self.req("POST", "/api/parametres",
                            {"nom_etablissement": "ETABLISSEMENT MODIFIE APRES LA SAUVEGARDE"}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)

        c, j, _ = self.req("POST", "/api/nebula/backups/restaurer",
                            {"filename": self.enc_filename}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        self.assertTrue(j["safety_backup"].endswith(".biolab_enc"), "la sauvegarde de secours doit aussi être chiffrée")
        self.assertTrue(j["verification"]["encrypted"])

        c, j, _ = self.req("GET", "/api/bootstrap", jar=self.dir_jar)
        self.assertEqual(c, 200)
        self.assertNotEqual(j["parametres"]["nom_etablissement"], "ETABLISSEMENT MODIFIE APRES LA SAUVEGARDE")

    def test_09_desactivation_revient_a_des_sauvegardes_en_clair(self):
        c, j, _ = self.req("POST", "/api/nebula/backups/phrase_auto", {"action": "desactiver"}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        self.assertFalse(j["configuree"])

        c, j, _ = self.req("POST", "/api/backups/creer", {}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)
        self.assertTrue(j["filename"].endswith(".db"))

        c, j, _ = self.req("GET", "/api/nebula/archives", jar=self.dir_jar)
        self.assertFalse(j["chiffrement_auto_actif"])
        entry = next(a for a in j["archives"] if a["filename"] == self.enc_filename)
        self.assertTrue(entry["encrypted"], "l'ancienne sauvegarde chiffrée reste intacte et signalée comme telle")
        self.assertTrue(entry["integrity_ok"],
                         "la phrase doit rester mémorisée après désactivation : l'ancienne sauvegarde reste lisible")

        # La restauration depuis cette ancienne sauvegarde chiffrée doit aussi continuer de fonctionner
        c, j, _ = self.req("POST", "/api/nebula/backups/restaurer", {"filename": self.enc_filename}, jar=self.dir_jar)
        self.assertEqual(c, 200, j)

    def test_10_action_inconnue_refusee(self):
        c, j, _ = self.req("POST", "/api/nebula/backups/phrase_auto", {"action": "autre_chose"}, jar=self.dir_jar)
        self.assertEqual(c, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
