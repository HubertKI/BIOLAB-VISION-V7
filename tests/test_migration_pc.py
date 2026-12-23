# -*- coding: utf-8 -*-
"""
BIOLAB_VISION — Export/Import complet pour migration PC · Tests automatisés (serveur HTTP réel)

Couverture :
  - téléchargement de la base active (/api/backup/ceg_diabo.db, déjà existant) ;
  - import d'un fichier .db valide sur un second serveur isolé (/api/nebula/backups/importer_fichier) ;
  - le fichier importé apparaît dans la liste des sauvegardes restaurables et peut être restauré ;
  - une extension non autorisée est rejetée ;
  - un contenu corrompu est rejeté et nettoyé (aucun fichier laissé dans backups/).
"""
import base64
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
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix="biolab_migration_pc_")
DIRECTEUR_PWD = "Diabo-Migration-2026!"


def tearDownModule():
    shutil.rmtree(_TMP, ignore_errors=True)


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _start_server(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    port = _free_port()
    env = dict(os.environ, BIOLAB_DATA_DIR=data_dir, NO_BROWSER="1", PYTHONIOENCODING="utf-8")
    log = open(os.path.join(data_dir, "server.log"), "w")
    args = [sys.executable, "-u", "server.py", "--port", str(port), "--bind", "127.0.0.1", "--demo"]
    proc = subprocess.Popen(args, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "/api/auth/public_profiles", timeout=1)
            break
        except Exception:
            time.sleep(0.15)
    else:
        proc.terminate()
        log.close()
        raise RuntimeError("Serveur de test migration PC non démarré")
    return proc, log, base


def _login_directeur(base):
    headers = {"Content-Type": "application/json", "X-Requested-With": "BIOLAB-NEBULA"}

    def _try(password):
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        body = json.dumps({"mode": "standard", "identifiant": "Directeur", "password": password}).encode()
        req = urllib.request.Request(base + "/api/auth/login", data=body, headers=headers, method="POST")
        resp = opener.open(req, timeout=20)
        return opener, json.loads(resp.read())

    try:
        opener, payload = _try("1234")
    except urllib.error.HTTPError:
        opener, payload = _try(DIRECTEUR_PWD)
        assert payload.get("ok"), payload
        return opener

    assert payload.get("ok"), payload
    if payload.get("must_change_password"):
        change_body = json.dumps({"ancien_mdp": "1234", "nouveau_mdp": DIRECTEUR_PWD}).encode()
        change_req = urllib.request.Request(base + "/api/auth/change_password", data=change_body, headers=headers, method="POST")
        opener.open(change_req, timeout=20)
    return opener


def _post_json(base, opener, path, payload):
    headers = {"Content-Type": "application/json", "X-Requested-With": "BIOLAB-NEBULA"}
    body = json.dumps(payload).encode()
    req = urllib.request.Request(base + path, data=body, headers=headers, method="POST")
    try:
        resp = opener.open(req, timeout=20)
        return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def _get_bytes(base, opener, path):
    headers = {"X-Requested-With": "BIOLAB-NEBULA"}
    req = urllib.request.Request(base + path, headers=headers, method="GET")
    resp = opener.open(req, timeout=20)
    return resp.read()


class TestMigrationPC(unittest.TestCase):
    """Deux serveurs isolés : l' « ancien poste » (source) et le « nouveau poste » (destination)."""

    @classmethod
    def setUpClass(cls):
        cls.old_dir = os.path.join(_TMP, "ancien_poste")
        cls.new_dir = os.path.join(_TMP, "nouveau_poste")
        cls.old_proc, cls.old_log, cls.old_base = _start_server(cls.old_dir)
        cls.new_proc, cls.new_log, cls.new_base = _start_server(cls.new_dir)
        cls.old_opener = _login_directeur(cls.old_base)
        cls.new_opener = _login_directeur(cls.new_base)

    @classmethod
    def tearDownClass(cls):
        for proc, log in ((cls.old_proc, cls.old_log), (cls.new_proc, cls.new_log)):
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
            log.close()

    def test_01_telecharger_depuis_ancien_poste(self):
        raw = _get_bytes(self.old_base, self.old_opener, "/api/backup/ceg_diabo.db")
        self.assertGreater(len(raw), 1000)
        self.__class__.old_db_bytes = raw

    def test_02_importer_sur_le_nouveau_poste(self):
        contenu_b64 = base64.b64encode(self.old_db_bytes).decode("ascii")
        status, payload = _post_json(
            self.new_base, self.new_opener, "/api/nebula/backups/importer_fichier",
            {"filename": "Sauvegarde_CEG_Diabo.db", "contenu_base64": contenu_b64},
        )
        self.assertEqual(status, 200, payload)
        self.assertTrue(payload.get("ok"), payload)
        self.assertTrue(payload["filename"].startswith("Importe_"))
        self.assertGreater(payload.get("nb_eleves", 0), 0)
        self.__class__.imported_filename = payload["filename"]

    def test_03_extension_non_autorisee_refusee(self):
        status, payload = _post_json(
            self.new_base, self.new_opener, "/api/nebula/backups/importer_fichier",
            {"filename": "fichier.txt", "contenu_base64": base64.b64encode(b"peu importe").decode()},
        )
        self.assertEqual(status, 400)
        self.assertFalse(payload.get("ok"))

    def test_04_contenu_corrompu_refuse_et_nettoye(self):
        contenu_b64 = base64.b64encode(b"CECI N'EST PAS UNE BASE SQLITE VALIDE").decode("ascii")
        status, payload = _post_json(
            self.new_base, self.new_opener, "/api/nebula/backups/importer_fichier",
            {"filename": "corrompu.db", "contenu_base64": contenu_b64},
        )
        self.assertEqual(status, 400)
        self.assertFalse(payload.get("ok"))
        backups_dir = os.path.join(self.new_dir, "backups")
        leftover = [f for f in os.listdir(backups_dir) if "corrompu" in f.lower()]
        self.assertEqual(leftover, [])

    def test_05_fichier_importe_liste_et_restaurable(self):
        # Test destructif placé en dernier : la restauration remplace la session en cours,
        # tout appel authentifié après celui-ci échouerait avec 401 (comportement normal).
        headers = {"X-Requested-With": "BIOLAB-NEBULA"}
        req = urllib.request.Request(self.new_base + "/api/nebula/archives", headers=headers, method="GET")
        resp = self.new_opener.open(req, timeout=20)
        data = json.loads(resp.read())
        names = [a["filename"] for a in data.get("archives", [])]
        self.assertIn(self.imported_filename, names)

        status, payload = _post_json(
            self.new_base, self.new_opener, "/api/nebula/backups/restaurer",
            {"filename": self.imported_filename},
        )
        self.assertEqual(status, 200, payload)
        self.assertTrue(payload.get("ok"), payload)


if __name__ == "__main__":
    unittest.main()
