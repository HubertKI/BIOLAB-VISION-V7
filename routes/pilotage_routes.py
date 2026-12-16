# -*- coding: utf-8 -*-
"""
BIOLAB_VISION v7.8 — Lot 1 « Pilotage » : routes HTTP.

Les contrôles d'origine, de session et la politique d'accès unique (core/route_policy.py) sont appliqués
en amont ; ici on applique le contrôle fin propre à chaque route.
"""

from core import pilotage as pl

DIR = ("DIRECTEUR",)
DIR_CENS = ("DIRECTEUR", "CENSEUR")


def _int(qs, key, default=0):
    try:
        return int((qs.get(key, [default])[0]) or default)
    except Exception:
        return default


def _str(qs, key, default=""):
    return str((qs.get(key, [default])[0]) or default).strip()


def handle_get(h, conn, path, qs, user, compute_bulletins_fn):
    if path == "/api/pilotage/alertes":
        if not h._require_roles(user, DIR_CENS):
            return True
        trim = _int(qs, "trimestre", 0) or None
        if trim is not None and trim not in (1, 2, 3):
            h._send_json({"ok": False, "error": "Trimestre invalide (1, 2 ou 3)."}, status=400)
            return True
        h._send_json(pl.compute_alertes(conn, compute_bulletins_fn, trim))
        return True

    if path == "/api/pilotage/progression":
        if not h._require_roles(user, DIR_CENS):
            return True
        res = pl.compute_progression(conn, _int(qs, "eleve_id"), compute_bulletins_fn)
        h._send_json(res, status=200 if res.get("ok") else 404)
        return True

    if path == "/api/pilotage/historique":
        if not h._require_roles(user, DIR):
            return True
        h._send_json(pl.query_historique(
            conn,
            eleve_id=_int(qs, "eleve_id", 0) or None,
            q=_str(qs, "q"),
            domaine=_str(qs, "domaine"),
            utilisateur=_str(qs, "utilisateur"),
            date_debut=_str(qs, "date_debut"),
            date_fin=_str(qs, "date_fin"),
            limit=_int(qs, "limit", 400),
        ))
        return True
    return False


def handle_post(h, conn, path, body, user, log_audit):
    if path == "/api/pilotage/alertes/seuils":
        if not h._require_roles(user, DIR):
            return True
        avant = pl.get_seuils(conn)
        seuils = pl.save_seuils(conn, body or {})
        log_audit(conn, user["nom_complet"], "SEUILS_ALERTES",
                  f"Seuils d'alerte : chute {avant['alerte_chute_points']} → {seuils['alerte_chute_points']} pts, "
                  f"moyenne < {seuils['alerte_moyenne_min']}, absences NJ ≥ {seuils['alerte_absences_nj_h']} h, "
                  f"saisie < {seuils['alerte_completude_min']} %, date limite « {seuils['alerte_date_limite_notes'] or 'aucune'} »")
        conn.commit()
        h._send_json({"ok": True, "seuils": seuils})
        return True
    return False
