# -*- coding: utf-8 -*-
"""BIOLAB_VISION v7.8 — Messages d'erreur 100 % en français et bouton « Afficher / Masquer le mot de passe »."""
import json
import os
import re
import sqlite3
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.messages_fr import GENERIQUE, traduire_erreur, traduire_message  # noqa: E402


class TestMessagesFrancais(unittest.TestCase):
    def test_01_erreurs_python_traduites(self):
        self.assertEqual(traduire_message("invalid literal for int() with base 10: 'abc'"),
                         "Nombre entier attendu : « abc » n'est pas valide.")
        self.assertIn("Nombre attendu", traduire_message("could not convert string to float: 'x'"))
        self.assertIn("Date non valide", traduire_message("time data '31/02' does not match format '%Y-%m-%d'"))
        self.assertEqual(traduire_erreur(KeyError("classe_id")), "Champ obligatoire manquant : classe_id.")
        self.assertEqual(traduire_erreur(ZeroDivisionError("division by zero")), GENERIQUE)
        self.assertEqual(traduire_erreur(AttributeError("'NoneType' object has no attribute 'get'")), GENERIQUE)
        try:
            json.loads("{x")
        except ValueError as exc:
            self.assertIn("illisibles", traduire_erreur(exc))

    def test_02_erreurs_sqlite_traduites(self):
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE eleves (matricule TEXT UNIQUE NOT NULL)")
        c.execute("INSERT INTO eleves VALUES ('A1')")
        with self.assertRaises(sqlite3.IntegrityError) as ctx:
            c.execute("INSERT INTO eleves VALUES ('A1')")
        self.assertEqual(traduire_erreur(ctx.exception), "Doublon refusé : cette valeur existe déjà (matricule).")
        with self.assertRaises(sqlite3.IntegrityError) as ctx:
            c.execute("INSERT INTO eleves VALUES (NULL)")
        self.assertEqual(traduire_erreur(ctx.exception), "Champ obligatoire manquant : matricule.")
        self.assertIn("occupée", traduire_message("database is locked"))

    def test_03_messages_francais_inchanges(self):
        for m in ("Élève introuvable.", "Veuillez vous connecter.", "Montant invalide : 0",
                  "Route inconnue : /api/x", "La chute de moyenne doit être 1, 2, 3 ou 4 points."):
            self.assertEqual(traduire_message(m), m)

    def test_04_detail_technique_anglais_masque(self):
        self.assertEqual(traduire_message("Archive SQLite corrompue ou illisible : file is not a database"),
                         "Archive SQLite corrompue ou illisible : Ce fichier n'est pas une base BIOLAB_VISION valide.")
        self.assertNotIn("index", traduire_message("Import impossible : list index out of range"))
        self.assertEqual(traduire_message("'NoneType' object is not subscriptable"), GENERIQUE)

    def test_05_filet_de_securite_branche_au_serveur(self):
        src = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()
        self.assertIn('payload = {**payload, "error": traduire_message(payload["error"])}', src)
        self.assertNotIn('f"Erreur interne : {exc}"', src, "aucune exception brute (anglais) renvoyée à l'écran")

    def test_06_interface_bouton_oeil_et_traduction(self):
        html = open(os.path.join(ROOT, "static", "index.html"), encoding="utf-8").read()
        self.assertRegex(html, r'/js/francais_ux_v78\.js\?v=')
        # le module doit être chargé après toutes les autres scripts (il complète showToast / fetch)
        scripts = re.findall(r'<script src="([^"]+)"', html)
        self.assertTrue(scripts[-1].startswith("/js/francais_ux_v78.js"))
        js = open(os.path.join(ROOT, "static", "js", "francais_ux_v78.js"), encoding="utf-8").read()
        for attendu in ("Afficher le mot de passe", "Masquer le mot de passe", 'input[type="password"]',
                        "failed to fetch", "Connexion au logiciel impossible", "::-ms-reveal"):
            self.assertIn(attendu, js)


if __name__ == "__main__":
    unittest.main()
