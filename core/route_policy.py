# -*- coding: utf-8 -*-
"""
BIOLAB_VISION v7.7 — Politique d'accès UNIQUE des routes API (« table unique, appliquée avant chaque action »).

Principe : REFUS PAR DÉFAUT. Une route API qui n'est pas déclarée ici est refusée (403) à tout profil
connecté, même si un bloc de code oublie son propre contrôle. Les routes publiques (avant connexion)
sont listées dans routes/registry.py (PUBLIC_API_PATHS) et restent soumises aux gardes réseau / origine.

Sources :
- core/permissions.py : API_RBAC_MATRIX (routes exactes historiques, v7.4 → v7.5) ;
- ce fichier : compléments v7.7 et règles par préfixe pour les routes à identifiant (/api/eleves/12/statut…).

Les contrôles fins restent en place dans le code (périmètre classes/matières d'un professeur, verrous,
périodes de caisse clôturées) : cette table est la PREMIÈRE barrière, pas la seule.
"""

from core.permissions import ALL_ROLES, API_RBAC_MATRIX

DIRECTION = ("DIRECTEUR", "CENSEUR")
GESTION = ("DIRECTEUR", "CENSEUR", "INTENDANT")

# Compléments v7.7 (routes qui n'étaient pas déclarées : elles étaient ouvertes à tout compte connecté)
EXTRA_EXACT = {
    "/api/auth/me": ALL_ROLES,
    "/api/imprimantes/rechercher": ALL_ROLES,     # sondage limité au réseau local privé (server.py)
    "/api/imprimantes/ouvrir_os": ALL_ROLES,      # n'agit que depuis le poste local (server.py)
    # v7.8 « Pilotage »
    "/api/pilotage/alertes": DIRECTION,
    "/api/pilotage/alertes/seuils": ("DIRECTEUR",),
    "/api/pilotage/progression": DIRECTION,
    "/api/pilotage/historique": ("DIRECTEUR",),
}

# Règles par préfixe (routes contenant un identifiant), de la plus spécifique à la plus générale
PREFIX_RULES = (
    ("/api/classes/", ("DIRECTEUR", "CENSEUR", "PROFESSEUR")),   # lecture des matières d'une classe
    ("/api/rattrapage/", ("DIRECTEUR", "CENSEUR", "PROFESSEUR")),  # détail d'un rattrapage par identifiant
    ("/api/eleves/", DIRECTION),
    ("/api/enseignants/", GESTION),
    ("/api/emplois_du_temps/", DIRECTION),
    ("/api/utilisateurs/", ("DIRECTEUR",)),
    ("/api/paiements/", ("DIRECTEUR", "INTENDANT")),
    ("/api/classe_matieres/", DIRECTION),
)

ROUTE_POLICY = dict(API_RBAC_MATRIX)
ROUTE_POLICY.update(EXTRA_EXACT)


def required_roles(path):
    """
    Rôles autorisés pour une route API, ou None si la route n'est PAS déclarée (=> refus).
    """
    p = str(path or "")
    if p in ROUTE_POLICY:
        return tuple(ROUTE_POLICY[p])
    for prefix, roles in PREFIX_RULES:
        if p.startswith(prefix) and len(p) > len(prefix):
            return tuple(roles)
    return None


def is_allowed(path, role):
    roles = required_roles(path)
    return bool(roles) and role in roles


def policy_table():
    """Vue d'ensemble lisible (documentation / tests) : [(route, rôles)] triée."""
    rows = [(k, tuple(v)) for k, v in ROUTE_POLICY.items()]
    rows += [(prefix + "<id>…", tuple(roles)) for prefix, roles in PREFIX_RULES]
    return sorted(rows)
