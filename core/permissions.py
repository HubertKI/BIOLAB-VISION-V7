"""
BIOLAB NEBULA 7.0 (v7.4 Hardened) — Matrice RBAC Unique & Validation Stricte Réseau / Origin / CSRF
Source unique de vérité documentant les permissions par profil et bloquant tout contournement d'origine (ex: 10.evil.com).
"""

import ipaddress
from urllib.parse import urlparse

ALL_ROLES = ("DIRECTEUR", "CENSEUR", "INTENDANT", "PROFESSEUR")

# Mode aperçu Arena (*.e2b.app) : activé UNIQUEMENT par le drapeau explicite `--preview` au démarrage.
# Sur un PC Windows du collège, il reste désactivé : un en-tête Host/Origin falsifié n'ouvre aucun droit.
PREVIEW_MODE = {"enabled": False}

# Mode Formation : activé UNIQUEMENT par le drapeau explicite `--formation` au démarrage, avec une base
# de données distincte (BIOLAB_DATA_DIR pointant vers data_formation/). Sert uniquement à afficher un
# bandeau d'alerte permanent dans l'interface ; il ne modifie aucun droit ni aucune règle de calcul.
TRAINING_MODE = {"enabled": False}


def is_preview_host(host_value: str) -> bool:
    if not PREVIEW_MODE["enabled"]:
        return False
    h = str(host_value or "").lower().split(":")[0].strip("[]")
    return h.endswith(".e2b.app") and len(h) > len(".e2b.app")

ROLE_SPACES_MATRIX = {
    "DIRECTEUR": {
        "pages": ("dashboard", "eleves", "classes", "enseignants", "listes", "notes", "viescolaire", "caisse", "documents", "sync", "parametres"),
        "can_finance": True,
        "can_pedagogy": True,
        "can_admin": True,
    },
    "CENSEUR": {
        "pages": ("dashboard", "eleves", "classes", "enseignants", "listes", "notes", "viescolaire", "documents", "sync"),
        "can_finance": False,
        "can_pedagogy": True,
        "can_admin": False,
    },
    "INTENDANT": {
        "pages": ("dashboard", "eleves", "caisse", "sync"),
        "can_finance": True,
        "can_pedagogy": False,
        "can_admin": False,
    },
    "PROFESSEUR": {
        "pages": ("dashboard", "espace_prof", "sync"),
        "can_finance": False,
        "can_pedagogy": True,
        "can_admin": False,
    },
}

# Matrice déclarative centralisée des routes API -> Rôles autorisés
API_RBAC_MATRIX = {
    # v7.5 « Les Petits Plus » (contrôle fin par verbe dans routes/petits_plus_routes.py)
    "/api/libelles": ALL_ROLES,
    "/api/libelles/supprimer": ("DIRECTEUR", "CENSEUR", "INTENDANT"),
    "/api/verrous": ALL_ROLES,
    "/api/verrous/valider": ("DIRECTEUR",),
    "/api/verrous/rouvrir": ("DIRECTEUR",),
    "/api/edition_securisee/structure": ("DIRECTEUR", "CENSEUR"),
    "/api/creneaux_horaires": ALL_ROLES,
    "/api/eleve_chronologie": ("DIRECTEUR", "CENSEUR"),
    "/api/eleves_complements": ("DIRECTEUR", "CENSEUR", "INTENDANT"),
    "/api/historique_affectations": ("DIRECTEUR", "CENSEUR"),
    "/api/suivi_enseignants": ("DIRECTEUR", "CENSEUR"),
    "/api/suivi_enseignants/evenements": ("DIRECTEUR", "CENSEUR"),
    "/api/suivi_enseignants/evenement": ("DIRECTEUR", "CENSEUR"),
    "/api/suivi_enseignants/evenement/supprimer": ("DIRECTEUR", "CENSEUR"),
    "/api/enseignants_dossier": ("DIRECTEUR", "CENSEUR", "INTENDANT"),
    "/api/fiche_notation": ("DIRECTEUR", "CENSEUR"),
    "/api/actes_administratifs": ("DIRECTEUR", "CENSEUR", "INTENDANT"),
    "/api/a_propos": ALL_ROLES,
    "/api/bootstrap": ALL_ROLES,
    "/api/dashboard": ALL_ROLES,
    "/api/nebula/badges": ALL_ROLES,
    "/api/nebula/notifications": ALL_ROLES,
    "/api/nebula/search": ALL_ROLES,
    "/api/imprimantes/detecter": ALL_ROLES,
    "/api/auth/change_password": ALL_ROLES,
    "/api/auth/logout": ALL_ROLES,
    "/api/auth/logout_all": ALL_ROLES,
    # Scolarité & Pédagogie
    "/api/eleves": ("DIRECTEUR", "CENSEUR", "INTENDANT"),
    "/api/nebula/eleve_parcours": ("DIRECTEUR", "CENSEUR"),
    "/api/nebula/photos_eleves": ("DIRECTEUR", "CENSEUR"),
    "/api/classes": ("DIRECTEUR", "CENSEUR"),
    "/api/enseignants": ("DIRECTEUR", "CENSEUR", "INTENDANT"),
    "/api/emplois_du_temps": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/prof/mon_espace": ("PROFESSEUR", "DIRECTEUR", "CENSEUR"),
    "/api/notes_grille": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/notes/saisie": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/fiche_classe": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/bulletins": ("DIRECTEUR", "CENSEUR"),
    "/api/bulletins_etablissement": ("DIRECTEUR", "CENSEUR"),
    "/api/trimestre_verrou": ("DIRECTEUR", "CENSEUR"),
    "/api/nebula/controle_pedagogique": ("DIRECTEUR", "CENSEUR"),
    "/api/nebula/statistiques_pedagogiques": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/nebula/conseil_palmares": ("DIRECTEUR", "CENSEUR"),
    "/api/nebula/examens": ("DIRECTEUR", "CENSEUR"),
    "/api/vie_scolaire": ("DIRECTEUR", "CENSEUR"),
    "/api/nebula/vie_scolaire_parents": ("DIRECTEUR", "CENSEUR", "INTENDANT"),
    "/api/vie_scolaire/sanctions": ("DIRECTEUR", "CENSEUR"),
    "/api/vie_scolaire/sanctions/annuler": ("DIRECTEUR", "CENSEUR"),
    "/api/vie_scolaire/alertes_abandon": ("DIRECTEUR", "CENSEUR"),
    "/api/vie_scolaire/signaler": ("DIRECTEUR", "CENSEUR"),
    "/api/vie_scolaire/confirmer_abandon": ("DIRECTEUR",),
    "/api/vie_scolaire/besoins_particuliers": ("DIRECTEUR", "CENSEUR"),
    "/api/cahier_textes": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/cahier_textes/chapitre": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/cahier_textes/chapitre/supprimer": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/cahier_textes/seance": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/cahier_textes/seance/supprimer": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/rattrapage": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/rattrapage/resultat": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/rattrapage/supprimer": ("DIRECTEUR", "CENSEUR", "PROFESSEUR"),
    "/api/qr_pairing/generer": ALL_ROLES,
    "/api/qr_pairing/etat": ALL_ROLES,
    # Finances
    "/api/caisse": ("DIRECTEUR", "INTENDANT"),
    "/api/paiements": ("DIRECTEUR", "INTENDANT"),
    "/api/depenses": ("DIRECTEUR", "INTENDANT"),
    "/api/nebula/clotures_financieres": ("DIRECTEUR", "INTENDANT"),
    # Documents & Exports
    "/api/rapports/dpeps": ("DIRECTEUR", "CENSEUR"),
    "/api/nebula/documents_archives": ("DIRECTEUR", "CENSEUR"),
    "/api/export/eleves.xlsx": ("DIRECTEUR", "CENSEUR", "INTENDANT"),
    "/api/export/modele_import_eleves.xlsx": ("DIRECTEUR", "CENSEUR"),
    "/api/export/modele_rentree_complet.xlsx": ("DIRECTEUR", "CENSEUR"),
    "/api/import/eleves_xlsx": ("DIRECTEUR", "CENSEUR"),
    "/api/import/eleves_xlsx_apercu": ("DIRECTEUR", "CENSEUR"),
    # Synchronisation
    "/api/sync/infos": ALL_ROLES,
    "/api/sync/export_travail": ALL_ROLES,
    "/api/sync/export_pack_ecole": ("DIRECTEUR", "CENSEUR"),
    "/api/sync/previsualiser_fichiers": ALL_ROLES,
    "/api/sync/fusionner_fichiers": ALL_ROLES,
    "/api/sync/pousser_reseau": ALL_ROLES,
    # Système & Administration Directeur
    "/api/utilisateurs": ("DIRECTEUR",),
    "/api/parametres": ("DIRECTEUR", "CENSEUR"),
    "/api/nebula/backups/telecharger_chiffree": ("DIRECTEUR",),
    "/api/nebula/alertes_securite": ("DIRECTEUR",),
    "/api/nebula/alertes_securite/acquitter": ("DIRECTEUR",),
    "/api/backups": ("DIRECTEUR",),
    "/api/backups/creer": ("DIRECTEUR",),
    "/api/backup/ceg_diabo.db": ("DIRECTEUR",),
    "/api/nebula/backups/chiffrer_usb": ("DIRECTEUR",),
    "/api/nebula/backups/verifier": ("DIRECTEUR",),
    "/api/nebula/backups/restaurer": ("DIRECTEUR",),
    "/api/nebula/backups/importer_fichier": ("DIRECTEUR",),
    "/api/nebula/backups/phrase_auto": ("DIRECTEUR",),
    "/api/nebula/archives": ("DIRECTEUR",),
    "/api/nebula/archives/consulter": ("DIRECTEUR",),
    "/api/nebula/sessions": ("DIRECTEUR",),
    "/api/nebula/sessions/revoquer": ("DIRECTEUR",),
    "/api/nebula/audit_et_etat": ("DIRECTEUR",),
    "/api/nebula/diagnostic_mise_en_service": ("DIRECTEUR",),
    "/api/nebula/basculer_base_vierge_production": ("DIRECTEUR",),
    "/api/cloture_annee/simulation": ("DIRECTEUR",),
    "/api/cloture_annee/executer": ("DIRECTEUR",),
    "/api/reset_vierge": ("DIRECTEUR",),
}


def can_role_access_finance(role):
    return bool(ROLE_SPACES_MATRIX.get(role, {}).get("can_finance", False))


def can_role_access_pedagogy(role):
    return bool(ROLE_SPACES_MATRIX.get(role, {}).get("can_pedagogy", False))


def is_loopback_ip(client_ip):
    if not client_ip:
        return False
    raw = str(client_ip).strip()
    if raw.startswith("::ffff:"):
        raw = raw[7:]
    if raw == "localhost":
        return True
    try:
        ip_obj = ipaddress.ip_address(raw)
        # 169.254.x (proxy interne de l'aperçu Arena) n'est considéré local QU'en mode aperçu explicite
        return bool(ip_obj.is_loopback or (PREVIEW_MODE["enabled"] and raw.startswith("169.254.")))
    except ValueError:
        return False


def is_client_ip_allowed(client_ip, lan_mode_enabled=False):
    """
    Contrôle strict d'adresse IP cliente :
    - lan_mode_enabled=False (défaut sécurisé) : uniquement loopback local (127.0.0.1 / ::1).
    - lan_mode_enabled=True : loopback + sous-réseaux privés RFC1918 / Link-local du collège.
    """
    if not client_ip:
        return True
    raw = str(client_ip).strip()
    if raw.startswith("::ffff:"):
        raw = raw[7:]
    if raw == "localhost":
        return True
    try:
        ip_obj = ipaddress.ip_address(raw)
    except ValueError:
        return False

    if ip_obj.is_loopback or (PREVIEW_MODE["enabled"] and raw.startswith("169.254.")):
        return True
    if not lan_mode_enabled:
        return False
    return bool(ip_obj.is_private or ip_obj.is_link_local)


def validate_origin_strict(origin_or_referer: str, lan_mode_enabled=False) -> str:
    """
    Analyse rigoureusement l'URL Origin/Referer via urlparse + ipaddress.
    Bloque catégoriquement les domaines piégés tels que `http://10.evil.com` ou `http://192.168.attacker.net` !
    Renvoie l'origine normalisée `scheme://netloc` si et seulement si elle est légitime, sinon `""`.
    """
    raw = str(origin_or_referer or "").strip()
    if not raw or raw == "null":
        return ""
    try:
        parsed = urlparse(raw)
    except Exception:
        return ""
    if parsed.scheme not in ("http", "https") or not parsed.hostname or not parsed.netloc:
        return ""
    # Rejet des formes ambiguës : identifiants intégrés (user@host), port non numérique
    # (ex. http://127.0.0.1:8088.evil.com), chemin/requête dans une en-tête Origin.
    if "@" in parsed.netloc or "\\" in raw:
        return ""
    try:
        _port = parsed.port
    except ValueError:
        return ""
    if _port is not None and not (0 < _port < 65536):
        return ""

    host = parsed.hostname.lower().strip("[]")
    base_origin = f"{parsed.scheme}://{parsed.netloc}"

    if host == "localhost":
        return base_origin

    # Environnement d'aperçu Arena sécurisé (.e2b.app strictement en suffixe de domaine)
    if is_preview_host(host):
        return base_origin

    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        # Nom de domaine externe (ex: 10.evil.com) -> REJET IMMÉDIAT !
        return ""

    if ip_obj.is_loopback:
        return base_origin
    if lan_mode_enabled and (ip_obj.is_private or ip_obj.is_link_local):
        return base_origin
    return ""


def lookup_required_roles_for_path(path: str):
    """v7.7 : délègue à la politique unique core/route_policy.py (refus par défaut : None = non déclarée)."""
    from core.route_policy import required_roles as _rr
    return _rr(path)


def _legacy_lookup_required_roles_for_path(path: str):
    """Ancienne recherche (conservée pour mémoire, plus utilisée)."""
    if path in API_RBAC_MATRIX:
        return API_RBAC_MATRIX[path]
    if path.startswith("/api/classes/"):
        return ("DIRECTEUR", "CENSEUR", "PROFESSEUR")
    if path.startswith("/api/eleves/"):
        return ("DIRECTEUR", "CENSEUR")
    if path.startswith("/api/enseignants/"):
        return ("DIRECTEUR", "CENSEUR", "INTENDANT")
    if path.startswith("/api/emplois_du_temps/"):
        return ("DIRECTEUR", "CENSEUR")
    if path.startswith("/api/utilisateurs/"):
        return ("DIRECTEUR",)
    if path.startswith("/api/paiements/"):
        return ("DIRECTEUR", "INTENDANT")
    return None


def get_professor_assigned_scope(conn, enseignant_id):
    rows = conn.execute(
        "SELECT classe_id, matiere_id FROM classe_matieres WHERE enseignant_id = ?",
        (int(enseignant_id or 0),),
    ).fetchall()
    classes = {r["classe_id"] for r in rows}
    matieres = {r["matiere_id"] for r in rows}
    pairs = {(r["classe_id"], r["matiere_id"]) for r in rows}
    return {"classes": classes, "matieres": matieres, "pairs": pairs}
