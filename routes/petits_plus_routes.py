# -*- coding: utf-8 -*-
"""
BIOLAB_VISION 7.0 NEBULA — v7.5 « Les Petits Plus » : routes HTTP dédiées.

Chaque fonction retourne True si la route a été traitée (réponse déjà envoyée), False sinon.
Les contrôles d'origine, CSRF, session et changement de mot de passe sont déjà appliqués en amont
par routes.registry.enforce_central_api_gate ; ici on applique le RBAC fin propre à chaque route.
"""

from datetime import datetime

from core import petits_plus as pp
from core.spaces_services import archive_official_document

DIR = ("DIRECTEUR",)
DIR_CENS = ("DIRECTEUR", "CENSEUR")
DIR_CENS_INT = ("DIRECTEUR", "CENSEUR", "INTENDANT")
ALL = ("DIRECTEUR", "CENSEUR", "INTENDANT", "PROFESSEUR")


def _int(qs, key, default=0):
    try:
        return int((qs.get(key, [default])[0]) or default)
    except Exception:
        return default


def _str(qs, key, default=""):
    return str((qs.get(key, [default])[0]) or default).strip()


def handle_get(h, conn, path, qs, user):
    if path == "/api/libelles":
        if not h._require_roles(user, ALL):
            return True
        h._send_json({"ok": True, "categories": pp.LABEL_CATEGORIES,
                      "libelles": pp.list_labels(conn, _str(qs, "categorie"), _str(qs, "q"), _int(qs, "limit", 30))})
        return True

    if path == "/api/verrous":
        h._send_json({"ok": True, "verrous": pp.list_locks(conn), "fenetre_edition_minutes": pp.EDITION_WINDOW_MINUTES})
        return True

    if path == "/api/edition_securisee/structure":
        if not h._require_roles(user, DIR_CENS):
            return True
        h._send_json({"ok": True, **pp.get_structure_snapshot(conn), "verrous": pp.list_locks(conn)})
        return True

    if path == "/api/creneaux_horaires":
        h._send_json({"ok": True, "creneaux": pp.get_creneaux(conn), "modifiable": pp.is_domain_editable(conn, "creneaux_horaires")})
        return True

    if path == "/api/eleve_chronologie":
        if not h._require_roles(user, DIR_CENS):
            return True
        res = pp.build_student_timeline(conn, _int(qs, "eleve_id"))
        if res.get("ok") and user["role"] != "DIRECTEUR":
            res["evenements"] = [e for e in res["evenements"] if e["categorie"] != "Finances"]
        h._send_json(res, status=200 if res.get("ok") else 404)
        return True

    if path == "/api/eleves_complements":
        if not h._require_roles(user, DIR_CENS_INT):
            return True
        h._send_json({"ok": True, "complements": pp.get_student_complements(conn, _int(qs, "eleve_id"))})
        return True

    if path == "/api/historique_affectations":
        if not h._require_roles(user, DIR_CENS):
            return True
        h._send_json({"ok": True, "historique": pp.list_assignment_history(conn, _int(qs, "enseignant_id"))})
        return True

    if path == "/api/suivi_enseignants":
        if not h._require_roles(user, DIR_CENS):
            return True
        h._send_json({"ok": True, **pp.compute_teacher_followup(conn, _str(qs, "annee") or None), "types": pp.SUIVI_TYPES})
        return True

    if path == "/api/suivi_enseignants/evenements":
        if not h._require_roles(user, DIR_CENS):
            return True
        h._send_json({"ok": True, "evenements": pp.list_followup_events(conn, _int(qs, "enseignant_id"), _str(qs, "annee") or None)})
        return True

    if path == "/api/enseignants_dossier":
        if not h._require_roles(user, DIR_CENS_INT):
            return True
        info = pp.get_teacher_dossier(conn, _int(qs, "enseignant_id"))
        if not info:
            h._send_json({"ok": False, "error": "Enseignant introuvable."}, status=404)
            return True
        annee = pp._annee(conn)
        h._send_json({"ok": True, **info, "fiche_b": pp.load_fiche_b(conn, _int(qs, "enseignant_id"), annee),
                      "actes_types": pp.ACTE_TYPES, "indemnites_defaut": pp.INDEMNITES_DEFAUT})
        return True

    if path == "/api/actes_administratifs":
        if not h._require_roles(user, DIR_CENS_INT):
            return True
        h._send_json({"ok": True, "actes": pp.list_issued_actes(conn), "types": pp.ACTE_TYPES})
        return True

    if path == "/api/a_propos":
        h._send_json({"ok": True, "a_propos": pp.A_PROPOS})
        return True

    return False


def handle_post(h, conn, path, body, user, log_audit):
    actor = user["nom_complet"]

    if path == "/api/libelles":
        if not h._require_roles(user, ALL):
            return True
        ok = pp.remember_label(conn, body.get("categorie"), body.get("libelle"),
                               epingle=(bool(body["epingle"]) if "epingle" in body else None))
        conn.commit()
        h._send_json({"ok": ok} if ok else {"ok": False, "error": "Libellé ou catégorie invalide."}, status=200 if ok else 400)
        return True

    if path == "/api/libelles/supprimer":
        if not h._require_roles(user, DIR_CENS_INT):
            return True
        conn.execute("DELETE FROM libelles_memorises WHERE id = ?", (int(body.get("id") or 0),))
        conn.commit()
        h._send_json({"ok": True})
        return True

    if path == "/api/verrous/valider":
        if not h._require_roles(user, DIR):
            return True
        doms = pp.validate_and_lock(conn, str(body.get("domaine") or ""), actor)
        log_audit(conn, actor, "VALIDATION_VERROU", "Validation & verrouillage : " + ", ".join(doms))
        conn.commit()
        h._send_json({"ok": True, "verrous": pp.list_locks(conn)})
        return True

    if path == "/api/verrous/rouvrir":
        if not h._require_roles(user, DIR):
            return True
        from db_init import verify_password  # import local : évite toute dépendance circulaire
        row = conn.execute("SELECT password_hash FROM utilisateurs WHERE id = ?", (int(user["id"]),)).fetchone()
        if not row or not verify_password(str(body.get("mot_de_passe") or ""), row["password_hash"] or ""):
            log_audit(conn, actor, "VERROU_REOUVERTURE_REFUSEE", f"Mot de passe incorrect pour rouvrir « {body.get('domaine')} »")
            conn.commit()
            h._send_json({"ok": False, "error": "Mot de passe du Directeur incorrect : réouverture refusée."}, status=403)
            return True
        until = pp.reopen_for_edition(conn, str(body.get("domaine") or ""), actor, body.get("motif", ""))
        log_audit(conn, actor, "VERROU_REOUVERTURE", f"Édition rouverte pour « {body.get('domaine')} » jusqu'à {until} — Motif : {body.get('motif', '')}")
        conn.commit()
        h._send_json({"ok": True, "edition_jusqu_a": until, "verrous": pp.list_locks(conn)})
        return True

    if path == "/api/edition_securisee/structure":
        if not h._require_roles(user, DIR):
            return True
        try:
            nb = pp.apply_structure_edits(conn, body, actor, log_audit)
            conn.commit()
        except pp.LockedError as e:
            conn.rollback()
            h._send_json({"ok": False, "verrouille": True, "error": str(e)}, status=423)
            return True
        except ValueError as e:
            conn.rollback()
            h._send_json({"ok": False, "error": str(e)}, status=400)
            return True
        h._send_json({"ok": True, "nb_modifications": nb})
        return True

    if path == "/api/creneaux_horaires":
        if not h._require_roles(user, DIR):
            return True
        try:
            pp.require_editable(conn, "creneaux_horaires")
            lst = pp.validate_creneaux(body.get("creneaux"))
        except pp.LockedError as e:
            h._send_json({"ok": False, "verrouille": True, "error": str(e)}, status=423)
            return True
        import json as _json
        conn.execute("INSERT INTO parametres (cle, valeur) VALUES ('creneaux_horaires', ?) ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
                     (_json.dumps(lst, ensure_ascii=False),))
        log_audit(conn, actor, "EDITION_SECURISEE", f"Créneaux horaires mis à jour ({sum(1 for s in lst if s.get('type') != 'pause')} créneaux de cours)")
        conn.commit()
        h._send_json({"ok": True, "creneaux": lst})
        return True

    if path == "/api/eleves_complements":
        if not h._require_roles(user, DIR_CENS):
            return True
        eid = int(body.get("eleve_id") or 0)
        if not conn.execute("SELECT id FROM eleves WHERE id = ?", (eid,)).fetchone():
            h._send_json({"ok": False, "error": "Élève introuvable."}, status=404)
            return True
        comp = pp.save_student_complements(conn, eid, body)
        log_audit(conn, actor, "FICHE_ELEVE", f"Élève #{eid} : établissement d'origine « {comp.get('etablissement_origine', '')} »")
        conn.commit()
        h._send_json({"ok": True, "complements": comp})
        return True

    if path == "/api/suivi_enseignants/evenement":
        if not h._require_roles(user, DIR_CENS):
            return True
        new_id = pp.add_followup_event(conn, body, actor)
        log_audit(conn, actor, "SUIVI_ENSEIGNANT", f"Prof #{body.get('enseignant_id')} : {body.get('type_evenement')} du {body.get('date_jour')} {body.get('motif') or ''}".strip())
        conn.commit()
        h._send_json({"ok": True, "id": new_id})
        return True

    if path == "/api/suivi_enseignants/evenement/supprimer":
        if not h._require_roles(user, DIR_CENS):
            return True
        row = conn.execute("SELECT * FROM suivi_enseignants WHERE id = ?", (int(body.get("id") or 0),)).fetchone()
        if row:
            conn.execute("DELETE FROM suivi_enseignants WHERE id = ?", (row["id"],))
            log_audit(conn, actor, "SUIVI_ENSEIGNANT_SUPPR", f"Suppression {row['type_evenement']} du {row['date_jour']} (prof #{row['enseignant_id']})")
            conn.commit()
        h._send_json({"ok": True})
        return True

    if path == "/api/enseignants_dossier":
        if not h._require_roles(user, DIR_CENS_INT):
            return True
        info = pp.save_teacher_dossier(conn, body)
        log_audit(conn, actor, "DOSSIER_AGENT", f"Mise à jour du dossier administratif de {info['agent']['nom_complet']}")
        conn.commit()
        h._send_json({"ok": True, **info})
        return True

    if path == "/api/fiche_notation":
        if not h._require_roles(user, DIR_CENS):
            return True
        ens_id = int(body.get("enseignant_id") or 0)
        annee = str(body.get("annee") or pp._annee(conn))
        saisie = body.get("saisie")
        if saisie is not None and body.get("enregistrer"):
            pp.save_fiche_b(conn, ens_id, annee, saisie, actor)
            log_audit(conn, actor, "FICHE_NOTATION", f"Saisie Fiche B {annee} du prof #{ens_id}")
        saved = bool(saisie is not None and body.get("enregistrer"))
        html_doc = pp.build_fiche_b_html(conn, ens_id, annee, None if saved else saisie)
        archived = None
        if body.get("archiver"):
            ag = conn.execute("SELECT nom_complet, matricule FROM enseignants WHERE id = ?", (ens_id,)).fetchone()
            archived = archive_official_document(conn, {
                "titre": f"Fiche B de notation {annee} — {ag['nom_complet']}",
                "contenu_html": html_doc.replace(' contenteditable="true"', ""), "type_document": "Fiche B de notation",
                "concerne_label": f"{ag['nom_complet']} ({ag['matricule']})",
            }, user)
        conn.commit()
        h._send_json({"ok": True, "html": html_doc, "archive": archived})
        return True

    if path == "/api/actes_administratifs":
        if not h._require_roles(user, DIR_CENS_INT):
            return True
        try:
            doc = pp.generate_acte(conn, body, user, archive_official_document)
        except PermissionError as e:
            h._send_json({"ok": False, "error": str(e)}, status=403)
            return True
        if body.get("valider"):
            log_audit(conn, actor, "ACTE_ADMINISTRATIF", f"{doc['titre']} — {doc['numero']}")
        conn.commit()
        h._send_json({"ok": True, **doc})
        return True

    return False
