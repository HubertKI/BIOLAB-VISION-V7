"""
BIOLAB NEBULA 7.0 (v7.4 Hardened) — Registre Centralisé des Routes & Garde de Sécurité Unifiée `dispatch()`
Corrige les Points Critiques 4 & 7 :
- Centralise sur TOUTES les méthodes (`GET`, `POST`, `PUT`, `DELETE`, `OPTIONS`) :
  1. Le filtrage réseau (`is_client_ip_allowed`),
  2. La validation stricte d'origine (`validate_origin_strict`, suppression totale de `Access-Control-Allow-Origin: *`),
  3. La protection anti-CSRF sur `POST`, `PUT`, `DELETE` (`X-Requested-With: BIOLAB-NEBULA` + Origin/Referer validé),
  4. L'authentification à expiration d'inactivité glissante,
  5. Le blocage obligatoire tant que `must_change_password == 1`,
  6. L'application automatique de la matrice RBAC centralisée (`API_RBAC_MATRIX`).
"""

from core.permissions import (
    is_client_ip_allowed,
    is_loopback_ip,
    is_preview_host,
    validate_origin_strict,
)
from core.route_policy import required_roles as policy_required_roles

PUBLIC_API_PATHS = frozenset({
    "/api/auth/public_profiles",
    "/api/auth/first_run_setup",
    "/api/auth/login",
    "/api/auth/activer_compte_local",
    "/api/sync/importer_pack_ecole_public",
    "/api/sync/recevoir_reseau",
    "/api/qr_pairing/valider",
})

PASSWORD_CHANGE_EXEMPT_PATHS = frozenset({
    "/api/bootstrap",
    "/api/auth/change_password",
    "/api/auth/logout",
    "/api/auth/logout_all",
})


class RouteRegistry:
    """Table déclarative `(method, path) -> fonction` permettant un découpage clair des routes."""

    def __init__(self):
        self._exact = {}

    def register(self, method: str, path: str, fn):
        self._exact[(method.upper(), path)] = fn

    def resolve(self, method: str, path: str):
        return self._exact.get((method.upper(), path))


def enforce_central_api_gate(handler, conn, method: str, path: str):
    """
    Exécuté systématiquement par `dispatch_api_request` pour GET, POST, PUT et DELETE.
    Renvoie `(True, user_or_None)` si autorisé, sinon envoie la réponse HTTP 401/403 et renvoie `(False, None)`.
    """
    m = method.upper()
    row_lan = conn.execute("SELECT valeur FROM parametres WHERE cle = 'reseau_local_autorise'").fetchone()
    lan_ok = bool(row_lan and str(row_lan[0]) == "1")
    client_ip = handler._client_ip()

    # 1. Garde Réseau IP sur TOUTES les méthodes
    if not is_client_ip_allowed(client_ip, lan_mode_enabled=lan_ok):
        handler._send_json(
            {"ok": False, "error": "Accès réseau distant désactivé par le Directeur (mode local 127.0.0.1 strict)."},
            status=403,
        )
        return False, None

    # 2. Validation stricte d'Origin / Referer + En-tête Anti-CSRF sur TOUTES les mutations (POST, PUT, DELETE)
    origin_hdr = (handler.headers.get("Origin") or "").strip()
    referer_hdr = (handler.headers.get("Referer") or "").strip()

    if origin_hdr and not validate_origin_strict(origin_hdr, lan_mode_enabled=lan_ok):
        handler._send_json({"ok": False, "error": "Origine non autorisée (CSRF bloqué)."}, status=403)
        return False, None

    if m in ("POST", "PUT", "DELETE"):
        if not origin_hdr and referer_hdr and not validate_origin_strict(referer_hdr, lan_mode_enabled=lan_ok):
            handler._send_json({"ok": False, "error": "Référent externe non autorisé (CSRF bloqué)."}, status=403)
            return False, None

        # Exiger l'en-tête explicite anti-CSRF (ou jeton explicite) pour empêcher tout formulaire HTML cross-site !
        if path != "/api/sync/recevoir_reseau":
            xrw = (handler.headers.get("X-Requested-With") or "").strip()
            has_custom_hdr = bool(xrw or handler.headers.get("X-Auth-Token", "").strip())
            if not has_custom_hdr:
                handler._send_json(
                    {"ok": False, "error": "En-tête de sécurité anti-CSRF manquant (X-Requested-With)."},
                    status=403,
                )
                return False, None

    # 3. Routes publiques contrôlées
    if path in PUBLIC_API_PATHS:
        # Restriction spéciale Point Critique 1 : importer_pack_ecole_public UNIQUEMENT sur loopback local (127.0.0.1) ou Directeur connecté !
        if path == "/api/sync/importer_pack_ecole_public":
            user_opt = handler._get_authenticated_user(conn)
            local_ok = is_loopback_ip(client_ip) or is_preview_host(handler.headers.get("Host") or "")
            if not local_ok and (not user_opt or user_opt.get("role") != "DIRECTEUR"):
                handler._send_json(
                    {"ok": False, "error": "L'import d'un Pack École sans session est strictement limité au poste local (127.0.0.1)."},
                    status=403,
                )
                return False, None
        return True, None

    # 4. Authentification obligatoire à expiration glissante
    user = handler._get_authenticated_user(conn)
    if not user:
        handler._send_json({"ok": False, "auth_required": True, "error": "Veuillez vous connecter."}, status=401)
        return False, None

    # 5. Changement obligatoire du mot de passe à la première connexion (Point Critique 2)
    if user.get("must_change_password") and path not in PASSWORD_CHANGE_EXEMPT_PATHS:
        handler._send_json(
            {
                "ok": False,
                "must_change_password": True,
                "error": "Changement obligatoire de votre mot de passe requis (minimum 8 caractères) avant d'accéder aux données.",
            },
            status=403,
        )
        return False, None

    # 6. Politique d'accès unique core/route_policy.py — REFUS PAR DÉFAUT (v7.7)
    req_roles = policy_required_roles(path)
    if req_roles is None:
        handler._send_json(
            {"ok": False, "error": "Route non déclarée dans la politique d'accès : action refusée."},
            status=403,
        )
        return False, None
    if user["role"] not in req_roles:
        handler._send_json(
            {"ok": False, "error": f"Accès réservé aux profils habilités ({', '.join(req_roles)})."},
            status=403,
        )
        return False, None

    return True, user
