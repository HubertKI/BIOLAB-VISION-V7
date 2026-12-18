# -*- coding: utf-8 -*-
"""
BIOLAB_VISION 7.0 NEBULA — v7.5 « Les Petits Plus » · Tests automatisés (unittest, 100 % hors-ligne)

Lancement (depuis le dossier ceg-diabo) :
    python -m unittest discover -s tests -v

Couverture :
  1. Barème officiel Fiche B, créneaux horaires et chevauchements
  2. HTTP (serveur réel, base isolée avec jeu d'essai) :
     libellés mémorisés · établissement d'origine & chronologie · verrous d'édition (423, mot de passe,
     réouverture, revalidation) · affectations dès la création + historique · créneaux & conflits ·
     suivi des enseignants · Fiche B · actes administratifs numérotés · À propos · activation locale refusée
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

from core import petits_plus as pp  # noqa: E402

_TMP = tempfile.mkdtemp(prefix="biolab_v75_")


def tearDownModule():
    shutil.rmtree(_TMP, ignore_errors=True)


class TestReglesPetitsPlus(unittest.TestCase):
    def test_bareme_fiche_b(self):
        b = pp.bareme_realisation_attentes
        self.assertEqual(b(0), 1)
        self.assertEqual(b(10.99), 1)
        self.assertEqual(b(11), 2)
        self.assertEqual(b(20.99), 2)
        self.assertEqual(b(55.5), 6)
        self.assertEqual(b(90.99), 9)
        self.assertEqual(b(91), 10)
        self.assertEqual(b(100), 10)
        self.assertIsNone(b(None))

    def test_creneaux_officiels(self):
        cours = [f"{s['debut']} - {s['fin']}" for s in pp.DEFAULT_CRENEAUX if s["type"] == "cours"]
        self.assertEqual(cours[:5], ["07h00 - 07h55", "07h55 - 08h55", "08h55 - 09h55", "10h10 - 11h05", "11h05 - 12h00"])
        self.assertIn("15h00 - 16h00", cours)
        self.assertIn("16h00 - 17h00", cours)
        pauses = [s for s in pp.DEFAULT_CRENEAUX if s["type"] == "pause"]
        self.assertEqual((pauses[0]["debut"], pauses[0]["fin"]), ("09h55", "10h10"))

    def test_chevauchements(self):
        r = pp.parse_slot_range
        self.assertEqual(r("07h00 - 08h55"), (420, 535))
        self.assertTrue(pp.ranges_overlap(r("07h00 - 08h55"), r("07h55 - 08h55")))
        self.assertFalse(pp.ranges_overlap(r("07h00 - 07h55"), r("07h55 - 08h55")))
        with self.assertRaises(ValueError):
            pp.validate_creneaux([{"debut": "08h00", "fin": "09h00"}, {"debut": "08h30", "fin": "09h30"}])


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class TestPetitsPlusHTTP(unittest.TestCase):
    PWD = "Diabo-Direction-2026!"

    @classmethod
    def setUpClass(cls):
        cls.data_dir = os.path.join(_TMP, "http")
        os.makedirs(cls.data_dir, exist_ok=True)
        cls.port = _free_port()
        env = dict(os.environ, BIOLAB_DATA_DIR=cls.data_dir, NO_BROWSER="1", PYTHONIOENCODING="utf-8")
        cls.log = open(os.path.join(_TMP, "server.log"), "w")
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
        c, j = cls._req_cls("POST", "/api/auth/first_run_setup",
                            {"identifiant": "Directeur", "nom_complet": "M. le Directeur", "password": cls.PWD, "charger_jeu_essai": True})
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
    def _req_cls(cls, method, path, body=None, jar=None):
        h = {"Content-Type": "application/json", "X-Requested-With": "BIOLAB-NEBULA"}
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(cls.base + path, data=data, headers=h, method=method)
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar if jar is not None else cls.jar))
        try:
            resp = opener.open(r, timeout=20)
            code, txt = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            code, txt = e.code, e.read()
        try:
            return code, json.loads(txt or b"{}")
        except ValueError:
            return code, {"_raw": txt[:200]}

    def req(self, method, path, body=None, jar=None):
        return self._req_cls(method, path, body, jar)

    # ------------------------------------------------------------------
    def test_01_libelles_memorises(self):
        c, j = self.req("GET", "/api/libelles?categorie=versement")
        self.assertEqual(c, 200)
        self.assertIn("Cotisation APE", [x["libelle"] for x in j["libelles"]])
        c, el = self.req("GET", "/api/eleves")
        eid = (el.get("eleves") or el.get("items"))[0]["id"]
        for _ in range(2):
            c, j = self.req("POST", "/api/paiements", {"eleve_id": eid, "montant": 1000, "libelle": "Tranche spéciale cantine scolaire"})
            self.assertEqual(c, 200, j)
        c, j = self.req("GET", "/api/libelles?categorie=versement&q=cantine")
        self.assertEqual(j["libelles"][0]["libelle"], "Tranche spéciale cantine scolaire")
        self.assertEqual(j["libelles"][0]["nb_utilisations"], 2)
        c, j = self.req("POST", "/api/libelles", {"categorie": "inconnue", "libelle": "x y"})
        self.assertEqual(c, 400)

    def test_02_fiche_eleve_origine_et_chronologie(self):
        c, el = self.req("GET", "/api/eleves")
        eid = (el.get("eleves") or el.get("items"))[0]["id"]
        c, j = self.req("POST", "/api/eleves_complements", {"eleve_id": eid, "etablissement_origine": "École primaire de Tibga"})
        self.assertEqual(c, 200, j)
        c, j = self.req("GET", f"/api/nebula/eleve_parcours?eleve_id={eid}")
        self.assertEqual(j["eleve"]["etablissement_origine"], "École primaire de Tibga")
        c, j = self.req("GET", f"/api/eleve_chronologie?eleve_id={eid}")
        self.assertEqual(c, 200)
        self.assertTrue(any(e["categorie"] == "Scolarité" for e in j["evenements"]))
        self.assertTrue(any(e["categorie"] == "Finances" for e in j["evenements"]))

    def test_03_verrous_coefficients_et_noms(self):
        c, st = self.req("GET", "/api/edition_securisee/structure")
        cm = st["classe_matieres"][0]
        cls0 = st["classes"][0]
        # Ouvert par défaut : le Directeur modifie puis valide
        c, j = self.req("POST", "/api/edition_securisee/structure",
                        {"classes": [{"id": cls0["id"], "nom": cls0["nom"] + " X"}], "coefficients": [{"cm_id": cm["cm_id"], "coefficient": 3}]})
        self.assertEqual(c, 200, j)
        self.assertEqual(j["nb_modifications"], 2)
        for dom in ("coefficients", "classes_noms"):
            c, j = self.req("POST", "/api/verrous/valider", {"domaine": dom})
            self.assertEqual(c, 200)
        # Écran courant : la modification d'un coefficient verrouillé est refusée (423)
        c, j = self.req("POST", f"/api/classes/{cm['classe_id']}/matieres", {"matiere_id": cm["matiere_id"], "coefficient": 5})
        self.assertEqual(c, 423, j)
        self.assertTrue(j.get("verrouille"))
        # … mais l'affectation d'un enseignant SANS changer le coefficient reste possible
        c, j = self.req("POST", f"/api/classes/{cm['classe_id']}/matieres", {"matiere_id": cm["matiere_id"], "coefficient": 3})
        self.assertEqual(c, 200, j)
        c, j = self.req("POST", "/api/edition_securisee/structure", {"classes": [{"id": cls0["id"], "nom": "6e"}]})
        self.assertEqual(c, 423)
        c, j = self.req("POST", "/api/classes", {"nom": "6e Z"})
        self.assertEqual(c, 423)
        # Réouverture : mauvais mot de passe refusé, bon mot de passe accepté
        c, j = self.req("POST", "/api/verrous/rouvrir", {"domaine": "classes_noms", "mot_de_passe": "faux-mot-de-passe"})
        self.assertEqual(c, 403)
        c, j = self.req("POST", "/api/verrous/rouvrir", {"domaine": "classes_noms", "mot_de_passe": self.PWD, "motif": "Fusion 6e A / 6e B"})
        self.assertEqual(c, 200, j)
        c, j = self.req("POST", "/api/edition_securisee/structure", {"classes": [{"id": cls0["id"], "nom": cls0["nom"]}]})
        self.assertEqual(c, 200, j)
        c, j = self.req("POST", "/api/verrous/valider", {"domaine": "classes_noms"})
        locks = {v["domaine"]: v for v in j["verrous"]}
        self.assertFalse(locks["classes_noms"]["modifiable"])
        self.assertFalse(locks["coefficients"]["modifiable"])
        # Paramètres critiques : formule annuelle verrouillée
        self.req("POST", "/api/verrous/valider", {"domaine": "formule_annuelle"})
        c, j = self.req("POST", "/api/parametres", {"formule_annuelle": "PONDEREE_1_2_2"})
        self.assertEqual(c, 423)
        c, boot = self.req("GET", "/api/bootstrap")
        cur_f = boot.get("parametres", {}).get("formule_annuelle", "SOMME_DIV_3")
        c, j = self.req("POST", "/api/parametres", {"formule_annuelle": cur_f, "ville": "Diabo"})
        self.assertEqual(c, 200, "Une valeur inchangée ne doit pas être bloquée")

    def test_04_affectation_des_la_creation_et_historique(self):
        c, st = self.req("GET", "/api/edition_securisee/structure")
        mat = st["matieres"][0]
        classes = st["classes"][:2]
        c, j = self.req("POST", "/api/enseignants", {
            "nom_complet": "M. TEST Affectation", "nom_utilisateur": "M. TEST", "matiere_id_1": mat["id"],
            "affectations": [{"classe_id": classes[0]["id"], "matiere_id": mat["id"], "volume_horaire": 4},
                             {"classe_id": classes[1]["id"], "matiere_id": mat["id"], "volume_horaire": 4}]})
        self.assertEqual(c, 200, j)
        self.assertEqual(j["nb_affectations"], 2)
        ens_id = j["enseignant_id"]
        type(self).ens_id = ens_id
        # Remaniement en cours d'année
        c, j = self.req("POST", f"/api/enseignants/{ens_id}/affectations",
                        {"affectations": [{"classe_id": classes[1]["id"], "matiere_id": mat["id"], "volume_horaire": 4}]})
        self.assertEqual(c, 200, j)
        self.assertEqual((j["ajouts"], j["retraits"]), (0, 1))
        c, j = self.req("GET", f"/api/historique_affectations?enseignant_id={ens_id}")
        actions = sorted(h["action"] for h in j["historique"])
        self.assertEqual(actions, ["AJOUT", "AJOUT", "RETRAIT"])

    def test_05_creneaux_et_conflits(self):
        c, j = self.req("GET", "/api/creneaux_horaires")
        self.assertEqual(c, 200)
        self.assertEqual(j["creneaux"][3]["periode"], "Récréation")
        c, st = self.req("GET", "/api/edition_securisee/structure")
        ens_id = self.ens_id
        c, ens = self.req("GET", "/api/enseignants")
        prof = next(p for p in ens["enseignants"] if p["id"] == ens_id)
        ct = prof["classes_tenues"][0]
        c, j = self.req("POST", "/api/emplois_du_temps", {"enseignant_id": ens_id, "classe_id": ct["classe_id"], "matiere_id": ct["matiere_id"],
                                                          "jour": "Samedi", "creneau": "07h00 - 08h55", "ordre_creneau": 1})
        self.assertEqual(c, 200, j)
        c, j = self.req("POST", "/api/emplois_du_temps", {"enseignant_id": ens_id, "classe_id": ct["classe_id"], "matiere_id": ct["matiere_id"],
                                                          "jour": "Samedi", "creneau": "07h55 - 08h55", "ordre_creneau": 2})
        self.assertEqual(c, 400, "Chevauchement d'un créneau double non détecté")
        c, j = self.req("POST", "/api/emplois_du_temps", {"enseignant_id": ens_id, "classe_id": ct["classe_id"], "matiere_id": ct["matiere_id"],
                                                          "jour": "Samedi", "creneau": "08h55 - 09h55", "ordre_creneau": 3})
        self.assertEqual(c, 200, j)

    def test_05b_conflit_salle(self):
        # v7.9 : une salle partagée (ex. salle informatique) occupée au même créneau par un AUTRE
        # professeur et une AUTRE classe doit être refusée, même sans conflit de professeur ni de classe.
        ens_id = self.ens_id
        c, ens = self.req("GET", "/api/enseignants")
        prof = next(p for p in ens["enseignants"] if p["id"] == ens_id)
        ct = prof["classes_tenues"][0]
        autre = next(p for p in ens["enseignants"] if p["id"] != ens_id and p["classes_tenues"])
        autre_ct = next(x for x in autre["classes_tenues"] if x["classe_id"] != ct["classe_id"])
        salle_partagee = "Salle Informatique Test"

        c, j = self.req("POST", "/api/emplois_du_temps", {
            "enseignant_id": ens_id, "classe_id": ct["classe_id"], "matiere_id": ct["matiere_id"],
            "jour": "Vendredi", "creneau": "07h00 - 07h55", "ordre_creneau": 1, "salle": salle_partagee})
        self.assertEqual(c, 200, j)

        # Autre professeur, autre classe, même créneau et MÊME salle : conflit de salle détecté
        c, j = self.req("POST", "/api/emplois_du_temps", {
            "enseignant_id": autre["id"], "classe_id": autre_ct["classe_id"], "matiere_id": autre_ct["matiere_id"],
            "jour": "Vendredi", "creneau": "07h00 - 07h55", "ordre_creneau": 1, "salle": salle_partagee})
        self.assertEqual(c, 400, j)
        self.assertIn("Salle", j.get("error", ""))

        # Même professeur, même classe, même créneau, mais dans SA PROPRE salle : aucun conflit
        c, j = self.req("POST", "/api/emplois_du_temps", {
            "enseignant_id": autre["id"], "classe_id": autre_ct["classe_id"], "matiere_id": autre_ct["matiere_id"],
            "jour": "Vendredi", "creneau": "07h00 - 07h55", "ordre_creneau": 1})
        self.assertEqual(c, 200, j)  # sans salle partagée, deux cours simultanés dans des classes différentes restent permis

    def test_06_suivi_et_fiche_b(self):
        ens_id = self.ens_id
        for ev in ({"type_evenement": "ABSENCE", "heures": 2, "motif": "Maladie (certificat médical)", "justifiee": True},
                   {"type_evenement": "RETARD", "minutes_retard": 15, "motif": "Retard (transport)"},
                   {"type_evenement": "CAHIER_TEXTES", "seances_prevues": 20, "seances_renseignees": 17}):
            c, j = self.req("POST", "/api/suivi_enseignants/evenement", {"enseignant_id": ens_id, "date_jour": "2026-11-20", **ev})
            self.assertEqual(c, 200, j)
        c, j = self.req("POST", "/api/suivi_enseignants/evenement", {"enseignant_id": ens_id, "type_evenement": "CAHIER_TEXTES",
                                                                     "seances_prevues": 5, "seances_renseignees": 9})
        self.assertEqual(c, 400)
        c, j = self.req("GET", "/api/suivi_enseignants")
        row = next(x for x in j["enseignants"] if x["enseignant_id"] == ens_id)
        self.assertEqual(row["taux_cahier_textes"], 85.0)
        self.assertEqual(row["suggestions_fiche_b"]["realisation_attentes"], 9)
        self.assertEqual(row["nb_retards"], 1)
        self.assertEqual(row["heures_absence"], 2)
        c, j = self.req("POST", "/api/enseignants_dossier", {"enseignant_id": ens_id, "matricule": "412871 Y",
                                                             "emploi": "Professeur certifié des Lycées et Collèges", "categorie": "A",
                                                             "echelle": "1", "classe_grade": "2e classe", "echelon": "3",
                                                             "option_discipline": "Sciences de la Vie et de la Terre",
                                                             "note_service_numero": "2025-013/MESFPT/RGLM/DRESFPT/DPESFPT-GRM",
                                                             "note_service_date": "2025-11-24", "date_prise_service": "2025-11-25"})
        self.assertEqual(c, 200, j)
        saisie = {"notes": {"realisation_attentes": 9, "sens_organisation": 1, "esprit_initiative": 1, "ponctualite": 1,
                            "assiduite": 1, "ethique": 2, "esprit_sacrifice": 1, "respect_bien_public": 2, "respect_hierarchie": 1}}
        c, j = self.req("POST", "/api/fiche_notation", {"enseignant_id": ens_id, "saisie": saisie, "enregistrer": True})
        self.assertEqual(c, 200, j)
        h = j["html"]
        self.assertIn("FICHE B", h)
        self.assertIn("412871 Y", h)
        self.assertIn("Agents non investis du pouvoir de notation", h)
        self.assertIn("9,5", h)  # (9+1+1 + 1+1+2 + 1+2+1) / 2 = 19 / 2 = 9,5
        c, j = self.req("POST", "/api/fiche_notation", {"enseignant_id": ens_id, "saisie": {"notes": {"ethique": 3}}})
        self.assertEqual(c, 400, "Note hors barème acceptée")

    def test_07_actes_administratifs(self):
        ens_id = self.ens_id
        c, j = self.req("POST", "/api/actes_administratifs", {"type_acte": "ADMINISTRATIF", "enseignant_id": ens_id,
                                                              "options": {"date_document": "2026-02-09"}})
        self.assertEqual(c, 200, j)
        self.assertIn("CERTIFICAT ADMINISTRATIF", j["html"])
        self.assertIn("Spécifique Harmonisée", j["html"])
        self.assertIn("25/11/2025", j["html"])
        self.assertEqual(j["numero"], "")
        nums = []
        for t in ("PRISE_SERVICE", "NON_LOGEMENT"):
            c, j = self.req("POST", "/api/actes_administratifs", {"type_acte": t, "enseignant_id": ens_id, "valider": True,
                                                                  "options": {"date_document": "2026-02-09"}})
            self.assertEqual(c, 200, j)
            nums.append(j["numero"])
            self.assertIn("archive", j)
        self.assertTrue(nums[0].startswith("N°2026-001/MESFPT/"))
        self.assertTrue(nums[1].startswith("N°2026-002/"))
        self.assertIn("a pris service le", self.req("POST", "/api/actes_administratifs",
                                                    {"type_acte": "PRISE_SERVICE", "enseignant_id": ens_id})[1]["html"])
        c, j = self.req("POST", "/api/actes_administratifs", {"type_acte": "CESSATION", "enseignant_id": ens_id})
        self.assertIn("a effectivement cessé service", j["html"])
        self.assertIn("Ampliations", j["html"])
        c, j = self.req("GET", "/api/actes_administratifs")
        self.assertGreaterEqual(len(j["actes"]), 2)

    def test_06b_fiche_b_conforme_et_editable(self):
        ens_id = self.ens_id
        c, j = self.req("POST", "/api/fiche_notation", {"enseignant_id": ens_id, "saisie": {"champs": {"fait_le": "12 juin 2026", "ag_echelon": "4"}}, "enregistrer": True})
        self.assertEqual(c, 200, j)
        h = j["html"]
        # Données officielles du modèle, sans ajout
        for txt in ("MINISTERE DE LA FONCTION PUBLIQUE", "DU TRAVAIL ET DE LA SECURITE SOCIALE", "La Patrie ou la Mort, Nous Vaincrons",
                    "Taux compris entre 21et 30,99%", "Procès-verbal de l’entretien d’évaluation", "Points de divergence (s’il y a lieu)",
                    "Tableau d’évaluation à renseigner par le supérieur hiérarchique immédiat", "deux (2) voies de recours",
                    "arrondi à deux (o2)", "en divisant par deux (02)"):
            self.assertIn(txt, h)
        for interdit in ("ANNEXE", "Unité - Progrès", "BIOLAB"):
            self.assertNotIn(interdit, h)
        self.assertIn('data-f="fait_le"', h)
        self.assertIn("12 juin 2026", h)
        self.assertIn('data-f="sup_matricule"', h)
        # Une saisie partielle ultérieure ne doit pas effacer les autres cases (fusion)
        c, j = self.req("POST", "/api/fiche_notation", {"enseignant_id": ens_id, "saisie": {"champs": {"a_lieu": "Diabo"}}, "enregistrer": True})
        self.assertIn("12 juin 2026", j["html"])
        self.assertIn("contenteditable", j["html"])

    def test_07b_actes_conformes_aux_modeles(self):
        ens_id = self.ens_id
        c, j = self.req("POST", "/api/actes_administratifs", {"type_acte": "NON_LOGEMENT", "enseignant_id": ens_id})
        h = j["html"]
        self.assertIn("La Patrie ou la Mort, Nous Vaincrons", h)
        self.assertIn("-Préfecture<", h)
        self.assertNotIn("Préfecture de", h)
        self.assertIn("En foi de quoi le présent certificat est établi pour servir et valoir de ce que de droit.", h)
        c, j = self.req("POST", "/api/actes_administratifs", {"type_acte": "CESSATION", "enseignant_id": ens_id})
        self.assertIn("- Archives/chrono", j["html"])
        self.assertIn("En foi de quoi le présent certificat est établi pour servir et valoir ce que de droit.", j["html"])
        c, j = self.req("POST", "/api/actes_administratifs", {"type_acte": "PRISE_SERVICE", "enseignant_id": ens_id,
                                                              "options": {"champs": {"ns_numero": "2026-00000101/MESFPT/REST/DRESFPT/DPESFPT-GRM"}}})
        h = j["html"]
        self.assertIn("Je soussigné Camarade", h)
        self.assertIn("2026-00000101/MESFPT/REST/DRESFPT/DPESFPT-GRM", h)
        self.assertIn("En foi de quoi, le présent certificat lui est établi pour servir et valoir ce que de droit.", h)

    def test_08_a_propos(self):
        c, j = self.req("GET", "/api/a_propos")
        self.assertEqual(c, 200)
        a = j["a_propos"]
        self.assertEqual(a["concepteur"], "KI DIE LAWALIA HUBERT")
        self.assertIn("PCLC-SVT", a["titre"])
        self.assertEqual(a["assistance"]["email"], "hubertlawaliaki@gmail.com")
        self.assertEqual(len(a["besoins"]), 4)

    def test_09_activation_locale_refusee_sur_poste_central(self):
        c, j = self.req("POST", "/api/auth/activer_compte_local", {"identifiant": "M. TEST", "password": "NouveauMdp-2026"},
                        jar=http.cookiejar.CookieJar())
        self.assertEqual(c, 403, "Le poste central ne doit jamais permettre de définir un mot de passe sans authentification")


if __name__ == "__main__":
    unittest.main()
