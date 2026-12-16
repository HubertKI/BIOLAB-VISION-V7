# -*- coding: utf-8 -*-
"""
BIOLAB_VISION 7.0 (NEBULA) — Automatismes guidés, Contrôle pédagogique,
Recherche globale filtrée par droits, Prévisualisation de fusion .biolab en 3 étapes,
Gestion d'archives annuelles en lecture seule, Contrôle d'intégrité des sauvegardes & Sécurité.
"""
import os
from datetime import datetime

from db_init import DB_PATH, BACKUP_DIR, format_date_naissance_fr, parse_note_token, round_school
from core.authentication import list_active_sessions, revoke_sessions
from core.permissions import is_client_ip_allowed
from core.backup import (
    verify_sqlite_backup_integrity,
    restore_backup_into_live_db,
    list_readonly_archives,
    inspect_archive_readonly,
)


# ==========================================================================
# 2. CENTRE DE NOTIFICATIONS INTELLIGENT PAR PRIORITÉ (SECTION 5.1)
# ==========================================================================
def build_nebula_notifications(conn, user):
    cur = conn.cursor()
    role = user["role"]
    p_rows = cur.execute("SELECT cle, valeur FROM parametres").fetchall()
    params = {r["cle"]: r["valeur"] for r in p_rows}
    trim_act = int(params.get("trimestre_actif", "1") or 1)

    items = []

    # 0. Alertes critiques de sécurité & d'intégrité post-verrouillage (Priorité 2 — Directeur uniquement)
    if role == "DIRECTEUR":
        try:
            from core.audit import list_active_security_alerts
            for al in list_active_security_alerts(conn, limit=8):
                items.append({
                    "id": f"sec_alert_{al['id']}",
                    "priorite": "critique",
                    "categorie": f"Sécurité · {al['categorie']}",
                    "titre": al["message"][:90],
                    "message": f"{al['message']} (IP: {al['ip_source'] or 'locale'} · {al['horodatage']})",
                    "target_page": "parametres",
                    "target_subtab": "diagnostic",
                    "action_label": "Ouvrir le journal d'audit",
                })
        except Exception:
            pass

    # A. Contrôle des notes en attente (Directeur, Censeur, Professeur sur ses salles)
    if role in ("DIRECTEUR", "CENSEUR"):
        cur.execute(
            """SELECT c.id AS classe_id, c.nom AS classe_nom, m.nom AS matiere_nom,
                      COUNT(e.id) AS attendus,
                      SUM(CASE WHEN n.id IS NOT NULL AND (TRIM(n.devoir1)!='' OR TRIM(n.composition)!='' OR n.dispense=1) THEN 1 ELSE 0 END) AS saisis
               FROM classe_matieres cm
               JOIN classes c ON c.id = cm.classe_id
               JOIN matieres m ON m.id = cm.matiere_id
               JOIN eleves e ON e.classe_id = c.id AND e.statut_actif = 'Actif'
               LEFT JOIN notes n ON n.eleve_id = e.id AND n.matiere_id = m.id AND n.trimestre = ?
               GROUP BY c.id, m.id
               HAVING saisis < attendus
               ORDER BY (attendus - saisis) DESC""",
            (trim_act,),
        )
        missing_groups = cur.fetchall()
        if missing_groups:
            total_m = sum((r["attendus"] - r["saisis"]) for r in missing_groups)
            ex_cls = ", ".join(sorted({r["classe_nom"] for r in missing_groups[:4]}))
            items.append({
                "id": "notes_attente",
                "priorite": "attention",
                "categorie": "Pédagogie",
                "titre": f"{total_m} note(s) en attente au Trimestre {trim_act}",
                "message": f"{len(missing_groups)} grille(s) matière/classe incomplète(s) (ex. {ex_cls}). Utilisez l'Assistant de contrôle pédagogique.",
                "target_page": "notes",
                "target_subtab": "controle",
                "action_label": "Ouvrir le contrôle pédagogique",
            })

        # Dossiers élèves incomplets (date de naissance ou téléphone parent vide)
        incomplets = cur.execute(
            """SELECT COUNT(*) FROM eleves
               WHERE statut_actif = 'Actif' AND (TRIM(date_naissance) = '' OR TRIM(parent_telephone) = '')"""
        ).fetchone()[0]
        if incomplets > 0:
            items.append({
                "id": "dossiers_incomplets",
                "priorite": "info",
                "categorie": "Scolarité",
                "titre": f"{incomplets} dossier(s) d'élève(s) à compléter",
                "message": "Date de naissance ou contact du parent/tuteur non renseigné.",
                "target_page": "eleves",
                "action_label": "Vérifier les dossiers élèves",
            })

        # Trimestres complets prêts à clôturer
        cur.execute("SELECT id, nom FROM classes ORDER BY ordre, id")
        for cl in cur.fetchall():
            locked = cur.execute(
                "SELECT verrouille FROM trimestres_verrouilles WHERE classe_id=? AND trimestre=?",
                (cl["id"], trim_act),
            ).fetchone()
            if locked and int(locked["verrouille"]):
                continue
            att = cur.execute(
                "SELECT COUNT(*) FROM eleves e JOIN classe_matieres cm ON cm.classe_id=e.classe_id WHERE e.classe_id=? AND e.statut_actif='Actif'",
                (cl["id"],),
            ).fetchone()[0]
            sai = cur.execute(
                """SELECT COUNT(*) FROM notes n JOIN eleves e ON e.id=n.eleve_id
                   WHERE e.classe_id=? AND e.statut_actif='Actif' AND n.trimestre=?
                     AND (TRIM(n.devoir1)!='' OR TRIM(n.composition)!='' OR n.dispense=1)""",
                (cl["id"], trim_act),
            ).fetchone()[0]
            if att > 0 and sai >= att:
                items.append({
                    "id": f"cloture_prete_{cl['id']}",
                    "priorite": "info",
                    "categorie": "Bulletins",
                    "titre": f"{cl['nom']} prête à être clôturée (T{trim_act})",
                    "message": "100 % des notes sont saisies dans cette classe.",
                    "target_page": "notes",
                    "target_subtab": "bulletins",
                    "classe_id": cl["id"],
                    "action_label": "Voir les bulletins",
                })

    elif role == "PROFESSEUR" and user.get("enseignant_id"):
        eid = int(user["enseignant_id"])
        cur.execute(
            """SELECT c.id AS classe_id, c.nom AS classe_nom, m.id AS matiere_id, m.nom AS matiere_nom,
                      COUNT(e.id) AS attendus,
                      SUM(CASE WHEN n.id IS NOT NULL AND (TRIM(n.devoir1)!='' OR TRIM(n.composition)!='' OR n.dispense=1) THEN 1 ELSE 0 END) AS saisis
               FROM classe_matieres cm
               JOIN classes c ON c.id = cm.classe_id
               JOIN matieres m ON m.id = cm.matiere_id
               JOIN eleves e ON e.classe_id = c.id AND e.statut_actif = 'Actif'
               LEFT JOIN notes n ON n.eleve_id = e.id AND n.matiere_id = m.id AND n.trimestre = ?
               WHERE cm.enseignant_id = ?
               GROUP BY c.id, m.id
               HAVING saisis < attendus""",
            (trim_act, eid),
        )
        for r in cur.fetchall():
            rest = r["attendus"] - r["saisis"]
            items.append({
                "id": f"prof_notes_{r['classe_id']}_{r['matiere_id']}",
                "priorite": "attention",
                "categorie": "Mes Salles",
                "titre": f"{r['classe_nom']} ({r['matiere_nom']}) : {rest} élève(s) sans note",
                "message": f"Trimestre {trim_act} : {r['saisis']}/{r['attendus']} évalué(s).",
                "target_page": "espace_prof",
                "target_subtab": "saisie",
                "classe_id": r["classe_id"],
                "matiere_id": r["matiere_id"],
                "action_label": "Saisir maintenant",
            })

    # B. Alertes Financières (STRICTEMENT Directeur & Intendant)
    if role in ("DIRECTEUR", "INTENDANT"):
        cur.execute(
            """SELECT COUNT(*) AS nb,
                      COALESCE(SUM(e.total_frais_du - COALESCE((SELECT SUM(p.montant) FROM paiements p WHERE p.eleve_id=e.id AND p.annule=0), 0)), 0) AS reste
               FROM eleves e
               WHERE e.statut_actif='Actif' AND e.total_frais_du > COALESCE((SELECT SUM(p.montant) FROM paiements p WHERE p.eleve_id=e.id AND p.annule=0), 0)"""
        )
        imp = cur.fetchone()
        if imp and imp["nb"] > 0:
            items.append({
                "id": "impayes_caisse",
                "priorite": "attention",
                "categorie": "Finances",
                "titre": f"{imp['nb']} élève(s) avec reste à payer",
                "message": f"Reste global à recouvrer : {int(imp['reste']):,} FCFA.".replace(",", " "),
                "target_page": "caisse",
                "target_subtab": "impayes",
                "action_label": "Suivre les relances",
            })

    # C. Fraîcheur des sauvegardes locales (Directeur uniquement)
    if role == "DIRECTEUR":
        os.makedirs(BACKUP_DIR, exist_ok=True)
        bfiles = [os.path.join(BACKUP_DIR, fn) for fn in os.listdir(BACKUP_DIR) if fn.endswith(".db")]
        if not bfiles:
            items.append({
                "id": "backup_aucune",
                "priorite": "critique",
                "categorie": "Système",
                "titre": "Aucune sauvegarde locale récente détectée",
                "message": "Créez une sauvegarde vérifiée pour sécuriser la base SQLite de l'établissement.",
                "target_page": "parametres",
                "target_subtab": "sauvegarde",
                "action_label": "Créer une sauvegarde",
            })
        else:
            newest_mtime = max(os.path.getmtime(p) for p in bfiles)
            age_days = (datetime.now().timestamp() - newest_mtime) / 86400.0
            if age_days > 7:
                items.append({
                    "id": "backup_ancienne",
                    "priorite": "critique",
                    "categorie": "Système",
                    "titre": f"Sauvegarde ancienne ({int(age_days)} jours)",
                    "message": "Il est recommandé d'effectuer une sauvegarde hebdomadaire sur Clé USB.",
                    "target_page": "parametres",
                    "target_subtab": "sauvegarde",
                    "action_label": "Sauvegarder maintenant",
                })

    # D. Activité de synchronisation récente
    try:
        nb_sync = cur.execute("SELECT COUNT(*) FROM journal_synchronisations").fetchone()[0]
        if nb_sync > 0 and role in ("DIRECTEUR", "CENSEUR", "INTENDANT"):
            last_s = cur.execute("SELECT auteur_nom, horodatage FROM journal_synchronisations ORDER BY id DESC LIMIT 1").fetchone()
            items.append({
                "id": "sync_recente",
                "priorite": "info",
                "categorie": "Synchronisation",
                "titre": f"{nb_sync} synchronisation(s) enregistrée(s)",
                "message": f"Dernier envoi reçu : {last_s['auteur_nom']} ({last_s['horodatage']}).",
                "target_page": "sync",
                "action_label": "Consulter le journal",
            })
    except Exception:
        pass

    prio_rank = {"critique": 0, "attention": 1, "info": 2}
    items.sort(key=lambda x: prio_rank.get(x["priorite"], 3))
    return items


# ==========================================================================
# 3. RECHERCHE GLOBALE MULTI-ENTITÉS FILTRÉE PAR PERMISSIONS (SECTION 5.2)
# ==========================================================================
def run_global_omnibox_search(conn, user, query_str: str):
    q = str(query_str or "").strip()
    if len(q) < 1:
        return []
    ql = f"%{q.lower()}%"
    role = user["role"]
    cur = conn.cursor()
    results = []

    # Permissions strictes du professeur : uniquement ses classes et matières !
    prof_cls_ids = None
    prof_mat_ids = None
    if role == "PROFESSEUR":
        eid = int(user.get("enseignant_id") or 0)
        rows_aff = cur.execute("SELECT DISTINCT classe_id, matiere_id FROM classe_matieres WHERE enseignant_id = ?", (eid,)).fetchall()
        prof_cls_ids = {r["classe_id"] for r in rows_aff}
        prof_mat_ids = {r["matiere_id"] for r in rows_aff}

    # 1. Élèves & Matricules
    cur.execute(
        """SELECT e.id, e.matricule, e.nom, e.prenom, e.date_naissance, e.classe_id, c.nom AS classe_nom,
                  e.total_frais_du,
                  COALESCE((SELECT SUM(p.montant) FROM paiements p WHERE p.eleve_id=e.id AND p.annule=0), 0) AS paye
           FROM eleves e
           JOIN classes c ON c.id = e.classe_id
           WHERE e.statut_actif='Actif'
             AND (LOWER(e.nom) LIKE ? OR LOWER(e.prenom) LIKE ? OR LOWER(e.matricule) LIKE ? OR LOWER(c.nom) LIKE ?)
           ORDER BY e.nom, e.prenom
           LIMIT 8""",
        (ql, ql, ql, ql),
    )
    for e in cur.fetchall():
        if prof_cls_ids is not None and e["classe_id"] not in prof_cls_ids:
            continue
        reste = max(0, int(e["total_frais_du"] or 0) - int(e["paye"] or 0))
        if role in ("DIRECTEUR", "INTENDANT"):
            meta = "Soldé" if reste <= 0 else f"Reste {reste:,} FCFA".replace(",", " ")
        else:
            meta = f"Né(e) le {format_date_naissance_fr(e['date_naissance'])}"
        results.append({
            "type": "Élève",
            "icon": "🎓",
            "title": f"{e['nom']} {e['prenom']}",
            "subtitle": f"{e['matricule']} · {e['classe_nom']}",
            "badge": meta,
            "action": "eleve",
            "eleve_id": e["id"],
            "classe_id": e["classe_id"],
        })

    # 2. Enseignants (Directeur & Censeur uniquement)
    if role in ("DIRECTEUR", "CENSEUR"):
        cur.execute(
            """SELECT id, matricule, nom_complet, specialite
               FROM enseignants
               WHERE actif=1 AND (LOWER(nom_complet) LIKE ? OR LOWER(matricule) LIKE ? OR LOWER(specialite) LIKE ?)
               LIMIT 5""",
            (ql, ql, ql),
        )
        for ens in cur.fetchall():
            results.append({
                "type": "Enseignant",
                "icon": "👨‍🏫",
                "title": ens["nom_complet"],
                "subtitle": f"{ens['matricule']} · {ens['specialite'] or 'Enseignant'}",
                "badge": "Corps prof.",
                "action": "page",
                "page": "enseignants",
            })

    # 3. Classes (filtrées pour le Professeur, masquées pour l'Intendant hors suivi élèves)
    if role in ("DIRECTEUR", "CENSEUR", "PROFESSEUR"):
        cur.execute("SELECT id, nom, cycle, serie FROM classes WHERE LOWER(nom) LIKE ? OR LOWER(serie) LIKE ? ORDER BY ordre LIMIT 5", (ql, ql))
        for cl in cur.fetchall():
            if prof_cls_ids is not None and cl["id"] not in prof_cls_ids:
                continue
            results.append({
                "type": "Classe",
                "icon": "🏫",
                "title": cl["nom"],
                "subtitle": f"{cl['cycle']} · Série {cl['serie']}",
                "badge": "Salle",
                "action": "classe",
                "classe_id": cl["id"],
            })

    # 4. Matières
    if role in ("DIRECTEUR", "CENSEUR", "PROFESSEUR"):
        cur.execute("SELECT id, code, nom FROM matieres WHERE LOWER(code) LIKE ? OR LOWER(nom) LIKE ? LIMIT 4", (ql, ql))
        for m in cur.fetchall():
            if prof_mat_ids is not None and m["id"] not in prof_mat_ids:
                continue
            results.append({
                "type": "Matière",
                "icon": "📘",
                "title": m["nom"],
                "subtitle": f"Code discipline : {m['code']}",
                "badge": m["code"],
                "action": "matiere",
                "matiere_id": m["id"],
            })

    # 5. Reçus financiers (STRICTEMENT Directeur & Intendant — invisible pour Professeur & Censeur !)
    if role in ("DIRECTEUR", "INTENDANT"):
        cur.execute(
            """SELECT p.id, p.numero_recu, p.montant, p.date_paiement, e.nom, e.prenom, c.nom AS classe_nom
               FROM paiements p
               JOIN eleves e ON e.id = p.eleve_id
               JOIN classes c ON c.id = e.classe_id
               WHERE p.annule = 0 AND (LOWER(p.numero_recu) LIKE ? OR LOWER(e.nom) LIKE ?)
               ORDER BY p.id DESC LIMIT 5""",
            (ql, ql),
        )
        for p in cur.fetchall():
            results.append({
                "type": "Reçu",
                "icon": "🧾",
                "title": f"Reçu {p['numero_recu']} — {p['nom']} {p['prenom']}",
                "subtitle": f"{p['classe_nom']} · Payé le {p['date_paiement']}",
                "badge": f"{int(p['montant']):,} FCFA".replace(",", " "),
                "action": "recu",
                "recu_id": p["id"],
            })

    # 6. Documents administratifs & États officiels
    if role in ("DIRECTEUR", "CENSEUR"):
        docs_catalog = [
            ("Fiche alphabétique de classe (Dates de naissance)", "listes", "Scolarité"),
            ("Bulletins de notes officiels CEG de Diabo", "notes", "Pédagogie"),
            ("État statistique officiel DPEPS du Gourma", "documents", "DPEPS"),
            ("Certificats de scolarité & Cartes scolaires", "documents", "Documents"),
        ]
        for label_doc, pg, bdg in docs_catalog:
            if q.lower() in label_doc.lower():
                results.append({
                    "type": "Document",
                    "icon": "🖨️",
                    "title": label_doc,
                    "subtitle": "Production et impression officielle A4",
                    "badge": bdg,
                    "action": "page",
                    "page": pg,
                })
        try:
            arch_docs = cur.execute(
                """SELECT id, reference_doc, type_document, titre, cree_le
                   FROM archives_documentaires
                   WHERE LOWER(reference_doc) LIKE ? OR LOWER(titre) LIKE ? OR LOWER(concerne_label) LIKE ?
                   ORDER BY id DESC LIMIT 4""",
                (ql, ql, ql),
            ).fetchall()
            for ad in arch_docs:
                results.append({
                    "type": "Document archivé",
                    "icon": "🗄️",
                    "title": f"{ad['reference_doc']} — {ad['titre']}",
                    "subtitle": f"{ad['type_document']} · {ad['cree_le']}",
                    "badge": "Archive A4",
                    "action": "archive_doc",
                    "doc_id": ad["id"],
                })
        except Exception:
            pass

    return results[:18]


# ==========================================================================
# 4. ASSISTANT DE CONTRÔLE PÉDAGOGIQUE DES RÉSULTATS (SECTION 5.3 — PAGE 14)
# ==========================================================================
def compute_pedagogical_control_report(conn, classe_id: int, trimestre: int, compute_bulletins_fn):
    """
    Analyse complète d'une classe sans jamais modifier les notes d'elle-même :
    - % Saisie complète vs % À compléter
    - Notes manquantes par matière & enseignant
    - Coefficients / affectations non renseignés
    - État de clôture du trimestre
    - Élèves sans moyenne calculable
    - Écarts atypiques (> 8 pts) entre devoirs et composition à titre de relecture
    """
    cur = conn.cursor()
    cl = cur.execute("SELECT * FROM classes WHERE id = ?", (int(classe_id),)).fetchone()
    if not cl:
        raise ValueError("Classe introuvable.")

    eleves = cur.execute(
        "SELECT id, matricule, nom, prenom, date_naissance FROM eleves WHERE classe_id = ? AND statut_actif = 'Actif' ORDER BY nom, prenom",
        (int(classe_id),),
    ).fetchall()
    nb_eleves = len(eleves)

    cur.execute(
        """SELECT cm.matiere_id, cm.coefficient, cm.enseignant_id,
                  m.code AS matiere_code, m.nom AS matiere_nom,
                  e.nom_complet AS enseignant_nom,
                  COALESCE(cfg.nb_devoirs, 2) AS nb_devoirs,
                  COALESCE(cfg.has_compo, 1) AS has_compo
           FROM classe_matieres cm
           JOIN matieres m ON m.id = cm.matiere_id
           LEFT JOIN enseignants e ON e.id = cm.enseignant_id
           LEFT JOIN config_eval_trimestre cfg ON cfg.classe_id = cm.classe_id AND cfg.matiere_id = cm.matiere_id AND cfg.trimestre = ?
           WHERE cm.classe_id = ?
           ORDER BY m.ordre, m.nom""",
        (int(trimestre), int(classe_id)),
    )
    matieres_cls = [dict(r) for r in cur.fetchall()]

    cur.execute(
        "SELECT * FROM notes WHERE classe_id = ? AND trimestre = ?",
        (int(classe_id), int(trimestre)),
    )
    notes_map = {(r["eleve_id"], r["matiere_id"]): dict(r) for r in cur.fetchall()}

    total_expected_cells = nb_eleves * len(matieres_cls)
    total_filled_cells = 0

    notes_manquantes = []
    coefficients_anomalies = []
    ecarts_atypiques = []
    matieres_completes = 0

    for mc in matieres_cls:
        mid = mc["matiere_id"]
        if int(mc["coefficient"] or 0) <= 0:
            coefficients_anomalies.append(f"{mc['matiere_nom']} : coefficient nul ou invalide ({mc['coefficient']}).")
        if not mc["enseignant_id"]:
            coefficients_anomalies.append(f"{mc['matiere_nom']} : aucun professeur titulaire attribué dans cette salle.")

        missing_students = []
        filled_here = 0
        has_compo = bool(int(mc["has_compo"]))

        for el in eleves:
            nrow = notes_map.get((el["id"], mid))
            if not nrow:
                missing_students.append(f"{el['nom']} {el['prenom']}")
                continue

            if int(nrow.get("dispense") or 0) == 1:
                filled_here += 1
                continue

            d1_k, d1_v = parse_note_token(nrow.get("devoir1"))
            cp_k, cp_v = parse_note_token(nrow.get("composition"))
            has_dev = d1_k != "EMPTY" or parse_note_token(nrow.get("devoir2"))[0] != "EMPTY"
            has_cp = (not has_compo) or (cp_k != "EMPTY")

            if has_dev and has_cp:
                filled_here += 1
            else:
                missing_students.append(f"{el['nom']} {el['prenom']}")

            # Signalement indicatif d'écart fort entre devoir 1 et composition (>= 8.5 points)
            if d1_k == "NUM" and cp_k == "NUM" and abs(d1_v - cp_v) >= 8.5:
                ecarts_atypiques.append({
                    "eleve": f"{el['nom']} {el['prenom']}",
                    "matiere": mc["matiere_code"],
                    "detail": f"Devoir 1 = {d1_v:g}/20 vs Compo = {cp_v:g}/20 (écart de {abs(d1_v - cp_v):.1f} pts)",
                })

        total_filled_cells += filled_here
        if filled_here >= nb_eleves and nb_eleves > 0:
            matieres_completes += 1
        elif nb_eleves > 0:
            notes_manquantes.append({
                "matiere_id": mid,
                "matiere_code": mc["matiere_code"],
                "matiere_nom": mc["matiere_nom"],
                "enseignant_nom": mc["enseignant_nom"] or "Non attribué",
                "saisis": filled_here,
                "attendus": nb_eleves,
                "manquants": nb_eleves - filled_here,
                "exemples_eleves": missing_students[:5],
            })

    pct_complet = round_school((total_filled_cells * 100.0) / total_expected_cells, 1) if total_expected_cells > 0 else 0.0
    pct_a_completer = round_school(max(0.0, 100.0 - pct_complet), 1) if total_expected_cells > 0 else 0.0

    # Vérifier les élèves sans moyenne calculable via le moteur officiel inchangé
    bul_data = compute_bulletins_fn(conn, int(classe_id), int(trimestre))
    eleves_sans_moyenne = []
    for b in bul_data.get("bulletins", []):
        moy = b.get("moyenne_trim") if "moyenne_trim" in b else b.get("moyenne")
        if moy is None:
            eleves_sans_moyenne.append(f"{b['eleve']['nom']} {b['eleve']['prenom']} ({b['eleve']['matricule']})")

    lock_row = cur.execute(
        "SELECT verrouille, verrouille_par, verrouille_le FROM trimestres_verrouilles WHERE classe_id=? AND trimestre=?",
        (int(classe_id), int(trimestre)),
    ).fetchone()
    est_cloture = bool(lock_row and int(lock_row["verrouille"]))

    pret_conseil = (len(notes_manquantes) == 0 and len(eleves_sans_moyenne) == 0 and nb_eleves > 0)

    # Tableau de bord global de complétude des notes par professeur sur l'établissement (Priorité 3)
    prof_rows = cur.execute(
        """SELECT e.id AS enseignant_id, e.matricule, e.nom_complet, e.specialite,
                  COUNT(DISTINCT cm.classe_id || '-' || cm.matiere_id) AS nb_attributions,
                  COUNT(el.id) AS notes_attendues,
                  SUM(CASE WHEN n.id IS NOT NULL
                            AND (TRIM(COALESCE(n.devoir1,''))!='' OR TRIM(COALESCE(n.devoir2,''))!='' OR TRIM(COALESCE(n.devoir3,''))!='' OR n.dispense=1)
                            AND (COALESCE(cfg.has_compo, 1)=0 OR TRIM(COALESCE(n.composition,''))!='' OR n.dispense=1)
                       THEN 1 ELSE 0 END) AS notes_completes
           FROM enseignants e
           JOIN classe_matieres cm ON cm.enseignant_id = e.id
           LEFT JOIN eleves el ON el.classe_id = cm.classe_id AND el.statut_actif = 'Actif'
           LEFT JOIN config_eval_trimestre cfg ON cfg.classe_id = cm.classe_id AND cfg.matiere_id = cm.matiere_id AND cfg.trimestre = ?
           LEFT JOIN notes n ON n.eleve_id = el.id AND n.matiere_id = cm.matiere_id AND n.trimestre = ?
           WHERE e.actif = 1
           GROUP BY e.id
           ORDER BY e.nom_complet ASC""",
        (int(trimestre), int(trimestre)),
    ).fetchall()
    completude_professeurs = []
    for pr in prof_rows:
        att = int(pr["notes_attendues"] or 0)
        comp = int(pr["notes_completes"] or 0)
        pct_p = round_school((comp / att) * 100.0, 1) if att > 0 else 100.0
        completude_professeurs.append({
            "enseignant_id": pr["enseignant_id"],
            "matricule": pr["matricule"],
            "nom_complet": pr["nom_complet"],
            "specialite": pr["specialite"],
            "nb_attributions": pr["nb_attributions"],
            "notes_attendues": att,
            "notes_completes": comp,
            "pct_complet": pct_p,
        })

    return {
        "ok": True,
        "classe": {"id": cl["id"], "nom": cl["nom"], "cycle": cl["cycle"], "serie": cl["serie"]},
        "trimestre": int(trimestre),
        "nb_eleves": nb_eleves,
        "nb_matieres": len(matieres_cls),
        "matieres_completes": matieres_completes,
        "matieres_non_cloturees": 0 if est_cloture else len(matieres_cls),
        "trimestre_cloture": est_cloture,
        "cloture_info": dict(lock_row) if lock_row else None,
        "pct_complet": pct_complet,
        "pct_a_completer": pct_a_completer,
        "statut_global": "Prêt pour conseil" if pret_conseil else "À vérifier",
        "notes_manquantes": notes_manquantes,
        "coefficients_anomalies": coefficients_anomalies,
        "eleves_sans_moyenne": eleves_sans_moyenne,
        "ecarts_atypiques": ecarts_atypiques[:10],
        "completude_professeurs": completude_professeurs,
    }


# ==========================================================================
# 5. PRÉVISUALISATION DE FUSION .BIOLAB EN 3 ÉTAPES (SECTION 5.5)
#    Étape 1 : Réception · Étape 2 : Vérification & Conflits · Étape 3 : Validation
# ==========================================================================
def preview_biolab_packages(conn, packages, importer_user, verify_pack_fn, get_prof_pairs_fn, is_locked_fn, norm_key_fn):
    """
    Analyse sans aucune écriture en base (dry-run complet) un ou plusieurs fichiers .biolab
    afin d'afficher l'étape 1 (Réception) et l'étape 2 (Comparaison & Détection des conflits).
    """
    cur = conn.cursor()
    cur.execute("SELECT id, nom FROM classes")
    cls_id_by_nom = {r["nom"]: r["id"] for r in cur.fetchall()}
    cur.execute("SELECT id, code, nom FROM matieres")
    mat_by_code = {r["code"]: dict(r) for r in cur.fetchall()}
    cur.execute("SELECT id, matricule, nom, prenom, classe_id FROM eleves")
    el_by_mat = {}
    el_by_name_cls = {}
    for r in cur.fetchall():
        d = dict(r)
        el_by_mat[r["matricule"]] = d
        el_by_name_cls[(r["classe_id"], norm_key_fn(f"{r['nom']} {r['prenom']}"))] = d

    previews = []
    for idx, pkg in enumerate(packages):
        item = {
            "index": idx,
            "signature_valide": False,
            "autorise": False,
            "pack_type": pkg.get("pack_type", "INCONNU"),
            "author_nom": pkg.get("author_nom", "Inconnu"),
            "author_role": pkg.get("author_role", "—"),
            "exported_at": pkg.get("exported_at", "—"),
            "annee_scolaire": pkg.get("annee_scolaire", "—"),
            "erreur": "",
            "nb_ajouts": 0,
            "nb_identiques": 0,
            "nb_conflits": 0,
            "nb_ignores": 0,
            "conflits_details": [],
            "salles_concernees": [],
            "resume_contenu": "",
        }

        if not verify_pack_fn(pkg):
            item["erreur"] = "Signature cryptographique HMAC invalide (fichier altéré ou corrompu)."
            previews.append(item)
            continue

        item["signature_valide"] = True
        ptype = pkg.get("pack_type")

        if ptype == "PACK_ECOLE_REFERENCE":
            item["autorise"] = True
            nb_el = len(pkg.get("eleves", []))
            nb_cl = len(pkg.get("classes", []))
            nb_edt = len(pkg.get("emplois_du_temps", []))
            item["nb_ajouts"] = nb_el
            item["resume_contenu"] = f"Pack École de Référence : {nb_cl} classes, {nb_el} élèves, {nb_edt} créneaux EDT."
            previews.append(item)
            continue

        if ptype != "PACK_TRAVAIL_DOMICILE":
            item["erreur"] = "Type de fichier .biolab non reconnu."
            previews.append(item)
            continue

        arole = pkg.get("author_role", "PROFESSEUR")
        imp_role = importer_user["role"]
        if arole == "INTENDANT" and imp_role != "DIRECTEUR":
            item["erreur"] = "Seul Le Directeur est habilité à fusionner les opérations financières de l'Intendant."
            previews.append(item)
            continue
        if imp_role not in ("DIRECTEUR", "CENSEUR"):
            item["erreur"] = "Droits insuffisants sur ce poste."
            previews.append(item)
            continue

        prof_allowed_pairs = None
        if arole == "PROFESSEUR":
            pmat = pkg.get("prof_matricule")
            pident = norm_key_fn(pkg.get("author_identifiant"))
            pnom = norm_key_fn(item["author_nom"])
            cur.execute("SELECT id, matricule, nom_utilisateur, nom_complet FROM enseignants WHERE actif = 1")
            ens_central_id = None
            for er in cur.fetchall():
                if (pmat and er["matricule"] == pmat) or norm_key_fn(er["nom_utilisateur"]) == pident or norm_key_fn(er["nom_complet"]) == pnom:
                    ens_central_id = er["id"]
                    break
            if not ens_central_id:
                item["erreur"] = f"Professeur « {item['author_nom']} » introuvable sur la base centrale."
                previews.append(item)
                continue
            prof_allowed_pairs = get_prof_pairs_fn(conn, ens_central_id)

        item["autorise"] = True
        rooms_set = set()

        for n in pkg.get("notes", []):
            cid = cls_id_by_nom.get(n.get("classe_nom"))
            m_info = mat_by_code.get(n.get("matiere_code"))
            mid = m_info["id"] if m_info else None
            trim = int(n.get("trimestre") or 1)
            if not cid or not mid:
                item["nb_ignores"] += 1
                continue
            if prof_allowed_pairs is not None and (cid, mid) not in prof_allowed_pairs:
                item["nb_ignores"] += 1
                continue
            if is_locked_fn(conn, cid, trim)[0]:
                item["nb_ignores"] += 1
                continue

            el_d = el_by_mat.get(n.get("eleve_matricule")) or el_by_name_cls.get(
                (cid, norm_key_fn(f"{n.get('eleve_nom', '')} {n.get('eleve_prenom', '')}"))
            )
            if not el_d:
                item["nb_ignores"] += 1
                continue

            rooms_set.add(f"{n['classe_nom']} · {n['matiere_code']} (T{trim})")
            ex = cur.execute(
                "SELECT devoir1, devoir2, devoir3, composition, dispense FROM notes WHERE eleve_id=? AND matiere_id=? AND trimestre=?",
                (el_d["id"], mid, trim),
            ).fetchone()

            inc_tuple = (
                str(n.get("devoir1", "")).strip().upper(),
                str(n.get("devoir2", "")).strip().upper(),
                str(n.get("devoir3", "")).strip().upper(),
                str(n.get("composition", "")).strip().upper(),
                1 if n.get("dispense") else 0,
            )

            if not ex or not any([str(ex["devoir1"]).strip(), str(ex["devoir2"]).strip(), str(ex["devoir3"]).strip(), str(ex["composition"]).strip(), ex["dispense"]]):
                item["nb_ajouts"] += 1
            else:
                ex_tuple = (
                    str(ex["devoir1"] or "").strip().upper(),
                    str(ex["devoir2"] or "").strip().upper(),
                    str(ex["devoir3"] or "").strip().upper(),
                    str(ex["composition"] or "").strip().upper(),
                    int(ex["dispense"] or 0),
                )
                if ex_tuple == inc_tuple:
                    item["nb_identiques"] += 1
                else:
                    item["nb_conflits"] += 1
                    item["conflits_details"].append({
                        "eleve": f"{el_d['nom']} {el_d['prenom']}",
                        "classe": n["classe_nom"],
                        "matiere": n["matiere_code"],
                        "trimestre": trim,
                        "avant": f"D1:{ex_tuple[0] or '—'} D2:{ex_tuple[1] or '—'} D3:{ex_tuple[2] or '—'} Comp:{ex_tuple[3] or '—'}",
                        "apres": f"D1:{inc_tuple[0] or '—'} D2:{inc_tuple[1] or '—'} D3:{inc_tuple[2] or '—'} Comp:{inc_tuple[3] or '—'}",
                    })

        nb_p = len(pkg.get("paiements", []))
        nb_d = len(pkg.get("depenses", []))
        item["salles_concernees"] = sorted(rooms_set)
        parts_r = []
        if len(pkg.get("notes", [])):
            parts_r.append(f"{len(pkg['notes'])} ligne(s) de notes")
        if nb_p or nb_d:
            parts_r.append(f"{nb_p} reçu(s) & {nb_d} dépense(s)")
        item["resume_contenu"] = " · ".join(parts_r) if parts_r else "Aucune écriture en attente"
        previews.append(item)

    return previews
