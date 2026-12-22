# -*- coding: utf-8 -*-
"""
Tests de l'appairage sécurisé par QR code (v7.12) : jetons à usage unique permettant de
connecter un téléphone sans ressaisir le mot de passe.
"""
import os
import shutil
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TMP_ROOT = tempfile.mkdtemp(prefix="biolab_qr_tests_")
os.environ["BIOLAB_DATA_DIR"] = os.path.join(_TMP_ROOT, "central")
os.environ["NO_BROWSER"] = "1"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import db_init  # noqa: E402
import server  # noqa: E402
from core import qr_pairing as qrp  # noqa: E402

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


def _directeur_id(conn):
    return conn.execute("SELECT id FROM utilisateurs WHERE role = 'DIRECTEUR' LIMIT 1").fetchone()["id"]


class TestQrPairing(unittest.TestCase):
    def test_generer_puis_valider(self):
        conn = _make_db()
        uid = _directeur_id(conn)
        token, validite = qrp.generer_token(conn, uid)
        conn.commit()
        self.assertTrue(token)
        self.assertGreater(validite, 0)

        resolved_uid, err = qrp.valider_token(conn, token, "192.168.1.9")
        conn.commit()
        self.assertEqual(err, "")
        self.assertEqual(resolved_uid, uid)
        conn.close()

    def test_jeton_a_usage_unique(self):
        conn = _make_db()
        uid = _directeur_id(conn)
        token, _ = qrp.generer_token(conn, uid)
        conn.commit()
        qrp.valider_token(conn, token, "192.168.1.9")
        conn.commit()

        resolved_uid, err = qrp.valider_token(conn, token, "192.168.1.9")
        self.assertIsNone(resolved_uid)
        self.assertIn("invalide ou déjà utilisé", err)
        conn.close()

    def test_jeton_inconnu_refuse(self):
        conn = _make_db()
        resolved_uid, err = qrp.valider_token(conn, "ce-jeton-n-existe-pas", "192.168.1.9")
        self.assertIsNone(resolved_uid)
        self.assertTrue(err)
        conn.close()

    def test_nouveau_jeton_invalide_le_precedent(self):
        """Un seul QR actif à la fois par compte : regénérer invalide l'ancien jeton non utilisé."""
        conn = _make_db()
        uid = _directeur_id(conn)
        token1, _ = qrp.generer_token(conn, uid)
        conn.commit()
        token2, _ = qrp.generer_token(conn, uid)
        conn.commit()
        self.assertNotEqual(token1, token2)

        resolved1, err1 = qrp.valider_token(conn, token1, "192.168.1.9")
        self.assertIsNone(resolved1)
        self.assertTrue(err1)

        resolved2, err2 = qrp.valider_token(conn, token2, "192.168.1.9")
        self.assertEqual(resolved2, uid)
        self.assertEqual(err2, "")
        conn.close()

    def test_jeton_expire_refuse(self):
        conn = _make_db()
        uid = _directeur_id(conn)
        token, _ = qrp.generer_token(conn, uid)
        conn.commit()
        # Forcer l'expiration en réécrivant la date directement (plus fiable qu'une vraie attente).
        conn.execute("UPDATE qr_pairings SET expires_at = '2000-01-01 00:00:00' WHERE token = ?", (token,))
        conn.commit()
        resolved_uid, err = qrp.valider_token(conn, token, "192.168.1.9")
        self.assertIsNone(resolved_uid)
        self.assertIn("expiré", err)
        conn.close()

    def test_etat_token_reserve_au_proprietaire(self):
        conn = _make_db()
        uid = _directeur_id(conn)
        autre_uid = conn.execute(
            "SELECT id FROM utilisateurs WHERE id != ? LIMIT 1", (uid,)
        ).fetchone()["id"]
        token, _ = qrp.generer_token(conn, uid)
        conn.commit()

        etat_proprio = qrp.etat_token(conn, token, uid)
        self.assertTrue(etat_proprio["existe"])
        self.assertFalse(etat_proprio["utilise"])

        etat_intrus = qrp.etat_token(conn, token, autre_uid)
        self.assertFalse(etat_intrus["existe"])

    def test_etat_token_detecte_usage(self):
        conn = _make_db()
        uid = _directeur_id(conn)
        token, _ = qrp.generer_token(conn, uid)
        conn.commit()
        self.assertFalse(qrp.etat_token(conn, token, uid)["utilise"])
        qrp.valider_token(conn, token, "192.168.1.9")
        conn.commit()
        self.assertTrue(qrp.etat_token(conn, token, uid)["utilise"])
        conn.close()


if __name__ == "__main__":
    unittest.main()
