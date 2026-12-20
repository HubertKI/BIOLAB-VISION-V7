"""
Tests pour le contrôle non interactif exécuté après une mise à jour (`python server.py --verifier-maj`).

Ce contrôle est appelé par l'installateur Windows juste après avoir copié une nouvelle version
par-dessus une installation existante, avant de proposer de rouvrir le logiciel. Il doit détecter
une base de données corrompue ou illisible et renvoyer un code de retour non nul, pour que
l'installateur puisse alors restaurer automatiquement la version précédente.
"""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER_PY = os.path.join(ROOT_DIR, "server.py")


def _run_verifier_maj(data_dir):
    env = dict(os.environ)
    env["BIOLAB_DATA_DIR"] = data_dir
    return subprocess.run(
        [sys.executable, SERVER_PY, "--verifier-maj"],
        cwd=ROOT_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


class TestVerificationApresMiseAJour(unittest.TestCase):
    def test_01_base_saine_renvoie_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = os.path.join(tmp, "data")
            result = _run_verifier_maj(data_dir)
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("[OK]", result.stdout)

    def test_02_base_corrompue_renvoie_non_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = os.path.join(tmp, "data")
            os.makedirs(data_dir, exist_ok=True)
            with open(os.path.join(data_dir, "ceg_diabo.db"), "w", encoding="utf-8") as fh:
                fh.write("ceci n'est pas une base sqlite")
            result = _run_verifier_maj(data_dir)
            self.assertNotEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("[ÉCHEC]", result.stdout)

    def test_03_relance_idempotente(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = os.path.join(tmp, "data")
            premier = _run_verifier_maj(data_dir)
            second = _run_verifier_maj(data_dir)
            self.assertEqual(premier.returncode, 0)
            self.assertEqual(second.returncode, 0)


if __name__ == "__main__":
    unittest.main()
