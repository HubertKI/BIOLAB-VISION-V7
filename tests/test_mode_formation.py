# -*- coding: utf-8 -*-
"""
BIOLAB_VISION 7.0 NEBULA — Mode Formation (base d'entraînement séparée) · Tests automatisés

Lancement (depuis le dossier BIOLAB-VISION-V7) :
    python -m unittest discover -s tests -v

Couverture :
  - par défaut (sans --formation), /api/bootstrap renvoie mode_formation = False ;
  - avec --formation, /api/bootstrap renvoie mode_formation = True, sur une base entièrement
    isolée (BIOLAB_DATA_DIR séparé) ;
  - le drapeau est bien lu depuis la ligne de commande (_parse_cli_options) sans affecter les
    autres options existantes.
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
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import server as server_mod  # noqa: E402

_TMP = tempfile.mkdtemp(prefix="biolab_formation_")


def tearDownModule():
    shutil.rmtree(_TMP, ignore_errors=True)


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class TestParseCliOptionsFormation(unittest.TestCase):
    """Vérifie l'analyse de --formation sans dépendre d'un serveur réel."""

    def test_formation_absent_par_defaut(self):
        opts = server_mod._parse_cli_options(["--demo", "--port", "8088"])
        self.assertFalse(opts["mode_formation"])
        self.assertTrue(opts["seed_demo"])
        self.assertEqual(opts["port"], 8088)

    def test_formation_detectee(self):
        opts = server_mod._parse_cli_options(["--formation", "--demo"])
        self.assertTrue(opts["mode_formation"])
        self.assertTrue(opts["seed_demo"])

    def test_formation_n_affecte_pas_les_autres_options(self):
        opts = server_mod._parse_cli_options(["--bind", "0.0.0.0", "--formation", "--preview"])
        self.assertTrue(opts["mode_formation"])
        self.assertTrue(opts["preview"])
        self.assertEqual(opts["bind"], "0.0.0.0")


def _start_server(data_dir, extra_args=None):
    os.makedirs(data_dir, exist_ok=True)
    port = _free_port()
    env = dict(os.environ, BIOLAB_DATA_DIR=data_dir, NO_BROWSER="1", PYTHONIOENCODING="utf-8")
    log = open(os.path.join(data_dir, "server.log"), "w")
    args = [sys.executable, "-u", "server.py", "--port", str(port), "--bind", "127.0.0.1", "--demo"]
    args.extend(extra_args or [])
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
        raise RuntimeError("Serveur de test Mode Formation non démarré")
    return proc, log, base


DIRECTEUR_PWD = "Diabo-Formation-2026!"


def _login_directeur(base):
    """Première connexion : mot de passe d'essai par défaut (1234), changement obligatoire immédiat.

    Idempotent : si le mot de passe a déjà été changé par un test précédent sur ce même
    serveur, retente directement avec le nouveau mot de passe connu (DIRECTEUR_PWD).
    """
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


def _get_bootstrap(base, opener):
    headers = {"X-Requested-With": "BIOLAB-NEBULA"}
    req = urllib.request.Request(base + "/api/bootstrap", headers=headers, method="GET")
    resp = opener.open(req, timeout=20)
    return json.loads(resp.read())


class TestModeFormationHTTP(unittest.TestCase):
    """Vérifie, sur deux serveurs réels isolés, que le bandeau Mode Formation reflète le drapeau."""

    @classmethod
    def setUpClass(cls):
        cls.normal_dir = os.path.join(_TMP, "normal")
        cls.formation_dir = os.path.join(_TMP, "formation")
        cls.normal_proc, cls.normal_log, cls.normal_base = _start_server(cls.normal_dir)
        cls.formation_proc, cls.formation_log, cls.formation_base = _start_server(
            cls.formation_dir, extra_args=["--formation"]
        )

    @classmethod
    def tearDownClass(cls):
        for proc, log in ((cls.normal_proc, cls.normal_log), (cls.formation_proc, cls.formation_log)):
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
            log.close()

    def test_01_sans_drapeau_bandeau_absent(self):
        opener = _login_directeur(self.normal_base)
        data = _get_bootstrap(self.normal_base, opener)
        self.assertIn("mode_formation", data)
        self.assertFalse(data["mode_formation"])

    def test_02_avec_drapeau_bandeau_actif(self):
        opener = _login_directeur(self.formation_base)
        data = _get_bootstrap(self.formation_base, opener)
        self.assertIn("mode_formation", data)
        self.assertTrue(data["mode_formation"])

    def test_03_bases_totalement_isolees(self):
        """Les deux dossiers de données ne doivent jamais se mélanger."""
        self.assertTrue(os.path.isfile(os.path.join(self.normal_dir, "ceg_diabo.db")))
        self.assertTrue(os.path.isfile(os.path.join(self.formation_dir, "ceg_diabo.db")))
        self.assertNotEqual(
            os.path.realpath(os.path.join(self.normal_dir, "ceg_diabo.db")),
            os.path.realpath(os.path.join(self.formation_dir, "ceg_diabo.db")),
        )

    def test_04_professeur_voit_aussi_le_drapeau(self):
        """La branche PROFESSEUR de /api/bootstrap doit aussi renvoyer mode_formation."""
        dir_opener = _login_directeur(self.formation_base)
        headers = {"Content-Type": "application/json", "X-Requested-With": "BIOLAB-NEBULA"}

        boot = _get_bootstrap(self.formation_base, dir_opener)
        matiere_id = boot["matieres"][0]["id"]
        body = json.dumps({
            "nom_complet": "M. TEST Formation", "nom_utilisateur": "prof_formation_test",
            "mot_de_passe_prof": "Prof-Formation-2026!", "matiere_id_1": matiere_id,
        }).encode()
        req = urllib.request.Request(self.formation_base + "/api/enseignants", data=body, headers=headers, method="POST")
        resp = dir_opener.open(req, timeout=20)
        self.assertEqual(resp.status, 200)

        prof_opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        login_body = json.dumps({
            "mode": "standard", "identifiant": "prof_formation_test", "password": "Prof-Formation-2026!",
        }).encode()
        login_req = urllib.request.Request(self.formation_base + "/api/auth/login", data=login_body, headers=headers, method="POST")
        login_resp = json.loads(prof_opener.open(login_req, timeout=20).read())
        self.assertTrue(login_resp.get("must_change_password"))
        change_body = json.dumps({"ancien_mdp": "Prof-Formation-2026!", "nouveau_mdp": "Prof-Formation-Change-2026!"}).encode()
        change_req = urllib.request.Request(self.formation_base + "/api/auth/change_password", data=change_body, headers=headers, method="POST")
        prof_opener.open(change_req, timeout=20)

        data = _get_bootstrap(self.formation_base, prof_opener)
        self.assertIn("mode_formation", data)
        self.assertTrue(data["mode_formation"])


if __name__ == "__main__":
    unittest.main()
