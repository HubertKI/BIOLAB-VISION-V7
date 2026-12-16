"""
BIOLAB NEBULA 7.0 (v7.3) — MODULE EXAMENS NATIONAUX (BEPC/BAC), ORIENTATION,
SUIVI PARENTS / BILLETS VIE SCOLAIRE / SMS-WHATSAPP & MISE EN SERVICE RÉELLE
100 % hors-ligne · Zéro modification destructive des 17 tables canoniques v6.0.
"""
import io
import os
import sys
from datetime import datetime

VENDOR_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor")
if VENDOR_DIR not in sys.path:
    sys.path.insert(0, VENDOR_DIR)

import sqlite3
from .audit import record_audit_event as write_audit_entry
from .backup import list_readonly_archives as list_verified_backups, verify_sqlite_backup_integrity
from .database import BACKUP_DIR
from db_init import verify_password, round_school
from core.caisse import neutralize_workbook_formulas as _neutralize_formulas


def create_verified_backup(conn, label="Sauvegarde"):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"{label}_{stamp}.db"
    fpath = os.path.join(BACKUP_DIR, fname)
    dst = sqlite3.connect(fpath)
    try:
        conn.backup(dst)
        dst.commit()
    finally:
        dst.close()
    ver = verify_sqlite_backup_integrity(fpath)
    ver["filename"] = fname
    return ver


def _get_param(conn, key, default=""):
    r = conn.execute("SELECT valeur FROM parametres WHERE cle = ?", (key,)).fetchone()
    return str(r[0]) if r and r[0] is not None else default


def detect_exam_type_for_class(classe_nom, serie=""):
    nom_u = str(classe_nom or "").upper()
    if "3" in nom_u:
        return "BEPC"
    if "TLE" in nom_u or "TERM" in nom_u:
        return f"BAC ({serie})" if serie else "BAC"
    return f"EXAMEN BLANC ({classe_nom})"


# ==========================================================================
# VOLET 1 — EXAMENS NATIONAUX (BEPC / BAC), 1er & 2nd TOUR & ORIENTATION
# ==========================================================================
def build_examens_et_orientation(conn, classe_id, trimestre, compute_bulletins_fn):
    cid = int(classe_id)
    trim = int(trimestre)
    annee = _get_param(conn, "annee_scolaire", "2026-2027")

    cl_row = conn.execute("SELECT * FROM classes WHERE id = ?", (cid,)).fetchone()
    if not cl_row:
        return {"ok": False, "error": "Classe introuvable."}
    cl = dict(cl_row)
    type_ex = detect_exam_type_for_class(cl["nom"], cl.get("serie", ""))
    is_bepc = "BEPC" in type_ex
    seuil_admissible_2nd_tour = 7.0 if is_bepc else 7.5

    bul_res = compute_bulletins_fn(conn, cid, trim)
    bulletins = bul_res.get("bulletins") or []

    # Repérer les 2 épreuves écrites majeures du 2nd tour (ex: FR + MATH en 3e/D, FR + PHILO/HG en A)
    mat_rows = [
        dict(r) for r in conn.execute(
            """SELECT cm.matiere_id, cm.coefficient, m.code, m.nom
               FROM classe_matieres cm JOIN matieres m ON m.id = cm.matiere_id
               WHERE cm.classe_id = ?
               ORDER BY cm.coefficient DESC, m.code ASC""",
            (cid,),
        ).fetchall()
    ]
    non_eps_mats = [m for m in mat_rows if m["code"].upper() != "EPS"]
    epreuve_2nd_1 = non_eps_mats[0] if len(non_eps_mats) >= 1 else {"matiere_id": 0, "code": "EPR1", "nom": "Épreuve 1", "coefficient": 3}
    epreuve_2nd_2 = non_eps_mats[1] if len(non_eps_mats) >= 2 else {"matiere_id": 0, "code": "EPR2", "nom": "Épreuve 2", "coefficient": 3}

    cand_map = {}
    for r in conn.execute(
        "SELECT * FROM examens_candidats WHERE annee_scolaire = ? AND type_examen = ?",
        (annee, type_ex),
    ).fetchall():
        cand_map[r["eleve_id"]] = dict(r)

    candidats = []
    stats = {
        "total": 0, "filles": 0, "garcons": 0,
        "admis_1er_tour": 0, "admissibles_2nd_tour": 0, "ajournes_1er_tour": 0,
        "admis_apres_2nd_tour": 0, "admis_filles": 0, "admis_garcons": 0,
    }

    SCI_CODES = {"MATH", "PC", "SVT"}
    LIT_CODES = {"FR", "ANG", "HG", "PHILO"}

    for idx, b in enumerate(bulletins, start=1):
        el = b["eleve"]
        eid = el["id"]
        sexe = el.get("sexe", "M")
        saved = cand_map.get(eid, {})
        aptitude_eps = saved.get("aptitude_eps") or "Apte"

        # Recalcul respectant l'inaptitude EPS éventuelle (retrait coef EPS si Inapte)
        tot_pts = 0.0
        tot_coefs = 0.0
        sci_pts, sci_cf = 0.0, 0.0
        lit_pts, lit_cf = 0.0, 0.0
        old_e1_pond, old_e2_pond = 0.0, 0.0

        for lg in b.get("lignes", []):
            code_u = str(lg.get("matiere_code", lg.get("code", ""))).upper()
            if lg.get("status") == "DISP" or lg.get("dispense") or (code_u == "EPS" and aptitude_eps == "Inapte"):
                continue
            mm = lg.get("moyenne")
            cf = float(lg.get("coefficient") or 0)
            if mm is not None and cf > 0:
                pond = float(mm) * cf
                tot_pts += pond
                tot_coefs += cf
                if code_u in SCI_CODES:
                    sci_pts += pond
                    sci_cf += cf
                if code_u in LIT_CODES:
                    lit_pts += pond
                    lit_cf += cf
                if lg.get("matiere_id") == epreuve_2nd_1["matiere_id"]:
                    old_e1_pond = pond
                elif lg.get("matiere_id") == epreuve_2nd_2["matiere_id"]:
                    old_e2_pond = pond

        moy_1er = round_school(tot_pts / tot_coefs) if tot_coefs > 0 else b.get("moyenne")
        pts_requis_10 = round_school(10.0 * tot_coefs) if tot_coefs > 0 else 0.0
        pts_a_rattraper = round_school(max(0.0, pts_requis_10 - tot_pts)) if (moy_1er is not None and tot_coefs > 0) else 0.0

        verdict_1er = "NON ÉVALUÉ"
        if moy_1er is not None:
            if moy_1er >= 10.0:
                verdict_1er = "ADMIS(E) 1er TOUR"
            elif moy_1er >= seuil_admissible_2nd_tour:
                verdict_1er = "ADMISSIBLE 2nd TOUR"
            else:
                verdict_1er = "AJOURNÉ(E)"

        n2_1 = saved.get("note_2nd_tour_ecrit1")
        n2_2 = saved.get("note_2nd_tour_ecrit2")
        moy_apres_2nd = None
        verdict_final = verdict_1er

        if verdict_1er == "ADMISSIBLE 2nd TOUR" and (n2_1 is not None or n2_2 is not None) and tot_coefs > 0:
            new_pts = tot_pts
            if n2_1 is not None:
                new_pts = new_pts - old_e1_pond + (float(n2_1) * float(epreuve_2nd_1["coefficient"]))
            if n2_2 is not None:
                new_pts = new_pts - old_e2_pond + (float(n2_2) * float(epreuve_2nd_2["coefficient"]))
            moy_apres_2nd = round_school(new_pts / tot_coefs)
            verdict_final = "ADMIS(E) 2nd TOUR" if moy_apres_2nd >= 10.0 else "AJOURNÉ(E) 2nd TOUR"

        moy_sci = round_school(sci_pts / sci_cf) if sci_cf > 0 else None
        moy_lit = round_school(lit_pts / lit_cf) if lit_cf > 0 else None

        # Proposition automatique d'orientation post-3e si non encore renseignée
        prop_auto = ""
        if moy_sci is not None and moy_lit is not None:
            if moy_1er is not None and moy_1er < 9.0:
                prop_auto = "Redoublement 3e ou Formation Professionnelle (FPT)"
            elif moy_sci >= 11.5 and moy_sci >= (moy_lit - 0.5):
                prop_auto = "Seconde C (Série Scientifique)"
            elif moy_lit >= 10.0:
                prop_auto = "Seconde A (Série Littéraire)"
            else:
                prop_auto = "Enseignement Technique / FPT ou Seconde A"

        voeu1 = saved.get("voeu_orientation_1") or ("2nde C" if (moy_sci or 0) >= 11.5 else "2nde A")
        voeu2 = saved.get("voeu_orientation_2") or "Enseignement Technique / FPT"
        avis_ori = saved.get("avis_conseil_orientation") or prop_auto

        stats["total"] += 1
        if sexe == "F":
            stats["filles"] += 1
        else:
            stats["garcons"] += 1

        if verdict_1er == "ADMIS(E) 1er TOUR":
            stats["admis_1er_tour"] += 1
        elif verdict_1er == "ADMISSIBLE 2nd TOUR":
            stats["admissibles_2nd_tour"] += 1
        elif verdict_1er == "AJOURNÉ(E)":
            stats["ajournes_1er_tour"] += 1

        if verdict_final in ("ADMIS(E) 1er TOUR", "ADMIS(E) 2nd TOUR"):
            stats["admis_apres_2nd_tour"] += 1
            if sexe == "F":
                stats["admis_filles"] += 1
            else:
                stats["admis_garcons"] += 1

        candidats.append({
            "ordre": idx,
            "eleve_id": eid,
            "matricule": el["matricule"],
            "nom": el["nom"],
            "prenom": el["prenom"],
            "sexe": sexe,
            "date_naissance": el.get("date_naissance", ""),
            "lieu_naissance": el.get("lieu_naissance", ""),
            "statut_affectation": el.get("regime_tarifaire", el.get("statut_affectation", "")),
            "numero_pv": saved.get("numero_pv") or f"PV-DIABO-{cid:02d}{idx:03d}",
            "centre_examen": saved.get("centre_examen") or "Centre Secondaire de Diabo",
            "aptitude_eps": aptitude_eps,
            "total_points": round_school(tot_pts),
            "total_coefs": round_school(tot_coefs, 1),
            "moyenne_1er_tour": moy_1er,
            "points_a_rattraper": pts_a_rattraper,
            "verdict_1er_tour": verdict_1er,
            "note_2nd_tour_ecrit1": n2_1,
            "note_2nd_tour_ecrit2": n2_2,
            "moyenne_apres_2nd_tour": moy_apres_2nd,
            "verdict_final": verdict_final,
            "moyenne_scientifique": moy_sci,
            "moyenne_litteraire": moy_lit,
            "voeu_orientation_1": voeu1,
            "voeu_orientation_2": voeu2,
            "avis_conseil_orientation": avis_ori,
        })

    n_tot = stats["total"]
    stats["taux_1er_tour_pct"] = round_school((stats["admis_1er_tour"] / n_tot) * 100.0, 1) if n_tot else 0.0
    stats["taux_global_pct"] = round_school((stats["admis_apres_2nd_tour"] / n_tot) * 100.0, 1) if n_tot else 0.0
    stats["taux_filles_pct"] = round_school((stats["admis_filles"] / stats["filles"]) * 100.0, 1) if stats["filles"] else 0.0
    stats["taux_garcons_pct"] = round_school((stats["admis_garcons"] / stats["garcons"]) * 100.0, 1) if stats["garcons"] else 0.0

    return {
        "ok": True,
        "annee_scolaire": annee,
        "trimestre": trim,
        "classe": cl,
        "type_examen": type_ex,
        "seuil_admissible_2nd_tour": seuil_admissible_2nd_tour,
        "epreuves_2nd_tour": [epreuve_2nd_1, epreuve_2nd_2],
        "statistiques": stats,
        "candidats": candidats,
    }


def save_examens_et_orientation(conn, payload, user):
    annee = _get_param(conn, "annee_scolaire", "2026-2027")
    cid = int(payload.get("classe_id") or 0)
    cl_row = conn.execute("SELECT nom, serie FROM classes WHERE id = ?", (cid,)).fetchone()
    if not cl_row:
        raise ValueError("Classe introuvable.")
    type_ex = detect_exam_type_for_class(cl_row["nom"], cl_row["serie"])
    lignes = payload.get("lignes") or []
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    actor = user.get("nom_complet", user.get("identifiant", "Censorat"))

    def _opt_float(v):
        if v is None or str(v).strip() == "":
            return None
        f = float(str(v).replace(",", "."))
        return max(0.0, min(20.0, f))

    for lg in lignes:
        eid = int(lg["eleve_id"])
        conn.execute(
            """
            INSERT INTO examens_candidats (
                eleve_id, annee_scolaire, type_examen, numero_pv, centre_examen,
                aptitude_eps, voeu_orientation_1, voeu_orientation_2, avis_conseil_orientation,
                note_2nd_tour_ecrit1, note_2nd_tour_ecrit2, mis_a_jour_par, mis_a_jour_le
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(eleve_id, annee_scolaire, type_examen) DO UPDATE SET
                numero_pv = excluded.numero_pv,
                centre_examen = excluded.centre_examen,
                aptitude_eps = excluded.aptitude_eps,
                voeu_orientation_1 = excluded.voeu_orientation_1,
                voeu_orientation_2 = excluded.voeu_orientation_2,
                avis_conseil_orientation = excluded.avis_conseil_orientation,
                note_2nd_tour_ecrit1 = excluded.note_2nd_tour_ecrit1,
                note_2nd_tour_ecrit2 = excluded.note_2nd_tour_ecrit2,
                mis_a_jour_par = excluded.mis_a_jour_par,
                mis_a_jour_le = excluded.mis_a_jour_le
            """,
            (
                eid,
                annee,
                type_ex,
                str(lg.get("numero_pv", "")).strip(),
                str(lg.get("centre_examen", "Centre Secondaire de Diabo")).strip(),
                str(lg.get("aptitude_eps", "Apte")).strip(),
                str(lg.get("voeu_orientation_1", "")).strip(),
                str(lg.get("voeu_orientation_2", "")).strip(),
                str(lg.get("avis_conseil_orientation", "")).strip(),
                _opt_float(lg.get("note_2nd_tour_ecrit1")),
                _opt_float(lg.get("note_2nd_tour_ecrit2")),
                actor,
                now_s,
            ),
        )
    write_audit_entry(conn, actor, "EXAMENS_ORIENTATION", f"Enregistrement candidats/orientation {type_ex} ({len(lignes)} élèves)")
    conn.commit()
    return {"saved_count": len(lignes), "type_examen": type_ex}


# ==========================================================================
# VOLET 2 — BILLETS D'ENTRÉE / SORTIE, CONVOCATIONS PARENTS & SMS / WHATSAPP
# ==========================================================================
def list_vie_scolaire_et_campagnes(conn, classe_id, trimestre, user, compute_bulletins_fn):
    cid = int(classe_id)
    trim = int(trimestre)
    role = user.get("role", "DIRECTEUR")
    annee = _get_param(conn, "annee_scolaire", "2026-2027")
    nom_ecole = _get_param(conn, "nom_etablissement", "CEG de Diabo")

    billets = []
    if role in ("DIRECTEUR", "CENSEUR"):
        billets = [
            dict(r) for r in conn.execute(
                """SELECT b.*, e.matricule, e.nom, e.prenom, e.parent_nom, e.parent_telephone, c.nom AS classe_nom
                   FROM billets_vie_scolaire b
                   JOIN eleves e ON e.id = b.eleve_id
                   JOIN classes c ON c.id = e.classe_id
                   WHERE (? = 0 OR e.classe_id = ?)
                   ORDER BY b.id DESC LIMIT 100""",
                (cid, cid),
            ).fetchall()
        ]

    # Construction des campagnes SMS / WhatsApp hors-ligne selon les habilitations RBAC
    campagnes = {"resultats_trimestre": [], "assiduite_alertes": [], "relances_scolarite": [], "convocation_ag_ape": []}

    eleves_rows = [
        dict(r) for r in conn.execute(
            """SELECT e.*, c.nom AS classe_nom,
                      COALESCE((SELECT SUM(p.montant) FROM paiements p WHERE p.eleve_id = e.id AND p.annule = 0), 0) AS total_paye
               FROM eleves e
               JOIN classes c ON c.id = e.classe_id
               WHERE e.statut_actif = 'Actif' AND (? = 0 OR e.classe_id = ?)
               ORDER BY c.ordre, e.nom, e.prenom""",
            (cid, cid),
        ).fetchall()
    ]

    for e in eleves_rows:
        tel = str(e.get("parent_telephone") or "").strip()
        parent = str(e.get("parent_nom") or "Parent d'élève").strip()
        du = int(e.get("total_frais_du") or 0)
        reste = max(0, du - int(e["total_paye"] or 0))

        if role in ("DIRECTEUR", "INTENDANT") and reste > 0:
            campagnes["relances_scolarite"].append({
                "eleve_id": e["id"],
                "eleve": f"{e['nom']} {e['prenom']}",
                "classe_nom": e["classe_nom"],
                "parent_nom": parent,
                "telephone": tel,
                "message": (
                    f"[{nom_ecole}] Bonjour {parent}, sauf erreur de notre part, le solde de scolarité/APE "
                    f"de {e['nom']} {e['prenom']} ({e['classe_nom']}) s'élève à {reste:,} FCFA ({annee}). "
                    f"Merci de régulariser auprès de l'Intendance."
                ).replace(",", " "),
            })

        campagnes["convocation_ag_ape"].append({
            "eleve_id": e["id"],
            "eleve": f"{e['nom']} {e['prenom']}",
            "classe_nom": e["classe_nom"],
            "parent_nom": parent,
            "telephone": tel,
            "message": (
                f"[{nom_ecole}] Bonjour {parent}, vous êtes cordialement invité(e) à la rencontre "
                f"APE / AME & remise des bulletins au {nom_ecole}. Présence vivement souhaitée pour le suivi de {e['nom']} {e['prenom']} ({e['classe_nom']})."
            ),
        })

    releves_demi_page = []
    if role in ("DIRECTEUR", "CENSEUR") and cid > 0:
        bul_res = compute_bulletins_fn(conn, cid, trim)
        vs_map = {
            r["eleve_id"]: dict(r)
            for r in conn.execute(
                "SELECT * FROM vie_scolaire WHERE trimestre = ?", (trim,)
            ).fetchall()
        }
        for b in bul_res.get("bulletins") or []:
            el = b["eleve"]
            eid = el["id"]
            tel = str(el.get("parent_telephone") or "").strip()
            parent = str(el.get("parent_nom") or "Parent d'élève").strip()
            moy_str = f"{b['moyenne']:.2f}/20" if b.get("moyenne") is not None else "En cours"
            vs = vs_map.get(eid, {})
            anj = int(vs.get("absences_non_justifiees_h") or 0)
            ret = int(vs.get("retards") or 0)

            campagnes["resultats_trimestre"].append({
                "eleve_id": eid,
                "eleve": f"{el['nom']} {el['prenom']}",
                "classe_nom": bul_res["classe"]["nom"],
                "parent_nom": parent,
                "telephone": tel,
                "message": (
                    f"[{nom_ecole}] Bonjour {parent}, résultats T{trim} ({annee}) de {el['nom']} {el['prenom']} "
                    f"({bul_res['classe']['nom']}) : Moyenne {moy_str}, Rang {b.get('rang_label', '—')}, "
                    f"Conduite : {b.get('conduite', 'Bonne')}, Mention : {b.get('mention', '—')}."
                ),
            })
            if anj > 0 or ret > 0 or b.get("conduite", "Bonne") != "Bonne":
                campagnes["assiduite_alertes"].append({
                    "eleve_id": eid,
                    "eleve": f"{el['nom']} {el['prenom']}",
                    "classe_nom": bul_res["classe"]["nom"],
                    "parent_nom": parent,
                    "telephone": tel,
                    "message": (
                        f"[{nom_ecole} — Vie Scolaire] Bonjour {parent}, signalement T{trim} concernant "
                        f"{el['nom']} {el['prenom']} ({bul_res['classe']['nom']}) : {anj}h d'absence non justifiée, "
                        f"{ret} retard(s), conduite : {b.get('conduite', 'Bonne')}. Merci de prendre attache avec le Censorat."
                    ),
                })

            releves_demi_page.append({
                "eleve_id": eid,
                "matricule": el["matricule"],
                "nom": el["nom"],
                "prenom": el["prenom"],
                "classe_nom": bul_res["classe"]["nom"],
                "parent_nom": parent,
                "parent_telephone": tel,
                "moyenne": b.get("moyenne"),
                "rang_label": b.get("rang_label", "—"),
                "conduite": b.get("conduite", "Bonne"),
                "mention": b.get("mention", "—"),
                "anj_h": anj,
                "retards": ret,
                "lignes": [
                    {
                        "code": lg.get("matiere_code", ""),
                        "matiere_nom": lg.get("matiere_nom", ""),
                        "coef": lg.get("coefficient", 1),
                        "moyenne_matiere": lg.get("moyenne"),
                        "appreciation": lg.get("appreciation", "—"),
                    }
                    for lg in b.get("lignes", [])
                ],
            })

    return {
        "ok": True,
        "annee_scolaire": annee,
        "trimestre": trim,
        "billets": billets,
        "campagnes": campagnes,
        "releves_demi_page": releves_demi_page,
    }


def create_billet_vie_scolaire(conn, payload, user):
    eid = int(payload.get("eleve_id") or 0)
    if eid <= 0:
        raise ValueError("Veuillez sélectionner un élève.")
    type_b = str(payload.get("type_billet") or "BILLET_ENTREE").strip()
    motif = str(payload.get("motif") or "").strip()
    if not motif:
        raise ValueError("Veuillez préciser le motif du billet ou de la convocation.")
    decision = str(payload.get("decision_censorat") or "Autorisé(e) à regagner la salle de cours").strip()
    date_ev = str(payload.get("date_evenement") or datetime.now().strftime("%Y-%m-%d")).strip()
    date_rdv = str(payload.get("date_rdv_parent") or "").strip()
    trim = int(payload.get("trimestre") or 1)
    annee = _get_param(conn, "annee_scolaire", "2026-2027")
    actor = user.get("nom_complet", user.get("identifiant", "Censorat"))
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    nxt = (conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM billets_vie_scolaire").fetchone()[0]) or 1
    yr = datetime.now().strftime("%Y")
    ref = f"BIL-CEGD-{yr}-{nxt:04d}"

    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO billets_vie_scolaire (
            reference_billet, eleve_id, annee_scolaire, trimestre, type_billet,
            date_evenement, motif, decision_censorat, date_rdv_parent, cree_par, cree_le
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (ref, eid, annee, trim, type_b, date_ev, motif, decision, date_rdv, actor, now_s),
    )
    bid = cur.lastrowid
    write_audit_entry(conn, actor, "BILLET_VIE_SCOLAIRE", f"Émission {type_b} ({ref}) pour élève #{eid}")
    conn.commit()

    row = conn.execute(
        """SELECT b.*, e.matricule, e.nom, e.prenom, e.parent_nom, e.parent_telephone, c.nom AS classe_nom
           FROM billets_vie_scolaire b
           JOIN eleves e ON e.id = b.eleve_id
           JOIN classes c ON c.id = e.classe_id
           WHERE b.id = ?""",
        (bid,),
    ).fetchone()
    return dict(row)


# ==========================================================================
# VOLET 3 — MODE « MISE EN SERVICE RÉELLE » (PRÉ-RENTRÉE & EXCEL MULTI-ONGLETS)
# ==========================================================================
def build_diagnostic_mise_en_service(conn):
    nom_etab = _get_param(conn, "nom_etablissement", "")
    annee = _get_param(conn, "annee_scolaire", "2026-2027")
    logo_uri = _get_param(conn, "logo_etablissement_data_uri", "")
    aide_login = _get_param(conn, "afficher_aide_connexion", "1")

    nb_classes = conn.execute("SELECT COUNT(*) FROM classes").fetchone()[0]
    nb_cm = conn.execute("SELECT COUNT(*) FROM classe_matieres").fetchone()[0]
    nb_ens = conn.execute("SELECT COUNT(*) FROM enseignants").fetchone()[0]
    nb_eleves = conn.execute("SELECT COUNT(*) FROM eleves WHERE statut_actif = 'Actif'").fetchone()[0]
    nb_notes = conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]

    # Vérifier si les mots de passe par défaut sont toujours actifs
    # v7.4 : détection réelle (PBKDF2 salé) des anciens codes d'essai et des mots de passe trop courts / provisoires
    weak_by_ident = {
        "Directeur": "1234", "Censeur": "2026", "Intendant": "3030", "M. KI": "KI2026", "M. OUÉDRAOGO": "MATH2026",
        "Mme LOMPO": "FR2026", "M. THIOMBIANO": "HG2026", "M. YONLI": "SVT2026", "M. TINDANO": "PC2026",
        "Mme KABORÉ": "ANG2026", "M. COMBARY": "EPS2026", "M. SAWADOGO": "PHILO2026",
    }
    still_default = []
    for u in conn.execute("SELECT identifiant, password_hash FROM utilisateurs WHERE actif = 1").fetchall():
        code = weak_by_ident.get(u[0])
        if code and u[1] and verify_password(code, u[1]):
            still_default.append(u[0])

    backups = list_verified_backups()
    has_backup = len(backups) > 0

    checks = [
        {
            "code": "TIMBRE_ETAB",
            "titre": "Timbre officiel & dénomination de l'établissement",
            "ok": bool(nom_etab.strip()),
            "detail": f"{nom_etab} — Année {annee}" if nom_etab else "À renseigner dans l'onglet 1",
        },
        {
            "code": "LOGO_A4",
            "titre": "Logo / Armoiries officielles sur les imprimés A4",
            "ok": bool(logo_uri.strip()),
            "detail": "Emblème officiel actif sur tous les documents A4" if logo_uri else "Optionnel : générez le blason officiel CEG de Diabo en 1 clic dans l'onglet 1",
        },
        {
            "code": "CLASSES_COEFS",
            "titre": "Structure des classes & coefficients officiels",
            "ok": nb_classes > 0 and nb_cm > 0,
            "detail": f"{nb_classes} classes configurées · {nb_cm} associations matières/coefficients",
        },
        {
            "code": "CORPS_ENSEIGNANT",
            "titre": "Corps enseignant & codes d'accès professeurs",
            "ok": nb_ens > 0,
            "detail": f"{nb_ens} enseignants enregistrés",
        },
        {
            "code": "SAUVEGARDE_INITIALE",
            "titre": "Point de sauvegarde local vérifié (SHA-256)",
            "ok": has_backup,
            "detail": f"{len(backups)} archive(s) vérifiée(s) dans data/backups/" if has_backup else "Créez une sauvegarde initiale avant la rentrée",
        },
        {
            "code": "MOTS_DE_PASSE",
            "titre": "Personnalisation des mots de passe d'administration",
            "ok": len(still_default) == 0,
            "detail": "Tous les codes par défaut ont été personnalisés" if not still_default else f"Codes d'essai encore actifs sur : {', '.join(still_default)}",
        },
        {
            "code": "AIDE_CONNEXION",
            "titre": "Masquage de l'aide essais sur l'écran de connexion",
            "ok": aide_login == "0",
            "detail": "Aide essais désactivée (mode exploitation réelle)" if aide_login == "0" else "Aide essais visible (décochez dans l'onglet 1 pour la mise en service)",
        },
        {
            "code": "ETAT_DONNEES",
            "titre": "Effectif élèves actuellement chargé dans la base",
            "ok": True,
            "detail": f"{nb_eleves} élève(s) actif(s) · {nb_notes} note(s) enregistrée(s)",
        },
    ]

    score_ok = sum(1 for c in checks if c["ok"])
    return {
        "ok": True,
        "annee_scolaire": annee,
        "score_pret": score_ok,
        "total_controles": len(checks),
        "controles": checks,
        "backups_disponibles": backups[:10],
    }


def build_modele_rentree_xlsx(conn):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = openpyxl.Workbook()
    hdr_fill = PatternFill(start_color="080F20", end_color="080F20", fill_type="solid")
    hdr_font = Font(color="EAF2FF", bold=True, size=10)
    sub_fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")

    # Onglet 1 : Guide de démarrage
    ws1 = wb.active
    ws1.title = "1_GUIDE_DEMARRAGE"
    ws1.column_dimensions["A"].width = 28
    ws1.column_dimensions["B"].width = 78
    ws1.append(["ÉTAPE DE PRÉ-RENTRÉE", "INSTRUCTIONS PRATIQUES — CEG DE DIABO (BIOLAB NEBULA 7.0)"])
    for cell in ws1[1]:
        cell.fill = hdr_fill
        cell.font = hdr_font
    guide_rows = [
        ("Étape 1 — Sauvegarde & Base Vierge", "Dans Administration Directeur -> 7. Mise en Service Réelle, cliquez sur « Basculer en Base Vierge » (une copie restaurable est créée automatiquement)."),
        ("Étape 2 — Liste des Élèves", "Remplissez l'onglet 2_ELEVES_A_IMPORTER en respectant les noms exacts des classes de l'onglet 4_CLASSES_COEFFICIENTS."),
        ("Étape 3 — Import en 1 clic", "Dans Élèves & Scolarité -> Importer Excel (.xlsx), sélectionnez ce fichier (ou un classeur élèves) : les matricules manquants sont générés automatiquement !"),
        ("Étape 4 — Codes Professeurs", "Consultez l'onglet 3_ENSEIGNANTS_CODES pour distribuer à chaque professeur son code personnel et le Pack École de Référence (.biolab)."),
    ]
    for r in guide_rows:
        ws1.append(list(r))

    # Onglet 2 : Élèves à importer (colonnes 100 % compatibles avec l'importateur Excel de BIOLAB_VISION)
    ws2 = wb.create_sheet("2_ELEVES_A_IMPORTER")
    cols_el = [
        "Nom", "Prénom(s)", "Sexe", "Date Naissance", "Lieu Naissance",
        "Classe", "IUE", "Régime", "Redoublant", "EDI",
        "Nom Parent", "Téléphone Parent", "Localité",
    ]
    ws2.append(cols_el)
    for cell in ws2[1]:
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center")
    ws2.append([
        "ZIDA", "Aminata", "F", "2014-05-12", "Diabo", "6ème A",
        "BF-IUE-95001", "Affecté État", "Non", "Non", "ZIDA Issaka", "+226 70 12 34 56", "Diabo Secteur 1",
    ])
    for idx in range(1, len(cols_el) + 1):
        col_letter = openpyxl.utils.get_column_letter(idx)
        ws2.column_dimensions[col_letter].width = 22

    # Onglet 3 : Référentiel Enseignants
    ws3 = wb.create_sheet("3_ENSEIGNANTS_CODES")
    ws3.append(["Matricule", "Nom Complet", "Spécialité", "Statut", "Téléphone", "Indicatif Code Professeur"])
    for cell in ws3[1]:
        cell.fill = hdr_fill
        cell.font = hdr_font
    for r in conn.execute("SELECT matricule, nom_complet, specialite, statut, telephone FROM enseignants ORDER BY nom_complet").fetchall():
        ws3.append([r[0], r[1], r[2], r[3], r[4], "À personnaliser dans Enseignants & Attributions"])
    for col_letter in ("A", "B", "C", "D", "E", "F"):
        ws3.column_dimensions[col_letter].width = 25

    # Onglet 4 : Classes & Coefficients officiels configurés
    ws4 = wb.create_sheet("4_CLASSES_COEFFICIENTS")
    ws4.append(["Classe", "Cycle", "Série", "Frais Scolarité (FCFA)", "Cotisation APE (FCFA)", "Matière", "Code", "Coefficient"])
    for cell in ws4[1]:
        cell.fill = hdr_fill
        cell.font = hdr_font
    for r in conn.execute(
        """SELECT c.nom, c.cycle, c.serie, c.frais_scolarite, c.frais_ape, m.nom, m.code, cm.coefficient
           FROM classes c
           LEFT JOIN classe_matieres cm ON cm.classe_id = c.id
           LEFT JOIN matieres m ON m.id = cm.matiere_id
           ORDER BY c.ordre, m.nom"""
    ).fetchall():
        ws4.append(list(r))
    for col_letter in ("A", "B", "C", "D", "E", "F", "G", "H"):
        ws4.column_dimensions[col_letter].width = 20
        ws4[f"{col_letter}2"].fill = sub_fill

    buf = io.BytesIO()
    _neutralize_formulas(wb)  # v7.7 : aucune formule exécutable (nom commençant par « = »)
    wb.save(buf)
    return buf.getvalue()


def execute_bascule_base_vierge(conn, payload, user):
    actor = user.get("nom_complet", "Directeur")
    nouvelle_annee = str(payload.get("annee_scolaire") or _get_param(conn, "annee_scolaire", "2026-2027")).strip()
    masquer_aide = bool(payload.get("masquer_aide_connexion", True))

    from core.caisse import require_effacer_confirmation, existing_tables, purge_tables_atomic
    require_effacer_confirmation(payload)  # v7.7 : mot EFFACER exigé par le serveur

    bk = create_verified_backup(conn, label="Avant_Mise_En_Service_Reelle")
    if not bk.get("ok"):
        raise RuntimeError("La sauvegarde de sécurité préalable a échoué ; opération annulée.")

    cur = conn.cursor()
    tables_bv = existing_tables(conn, (
        "notes",
        "vie_scolaire",
        "trimestres_verrouilles",
        "paiements",
        "depenses",
        "clotures_financieres",
        "archives_documentaires",
        "photos_eleves",
        "examens_candidats",
        "billets_vie_scolaire",
        "historique_modifications",
        "eleves",
    ))
    # Tout ou rien : une erreur en cours de route annule l'ensemble (aucune base à moitié vidée)
    purge_tables_atomic(conn, tables_bv)
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO parametres (cle, valeur) VALUES ('annee_scolaire', ?) ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
            (nouvelle_annee,),
        )
        cur.execute(
            "INSERT INTO parametres (cle, valeur) VALUES ('trimestre_actif', '1') ON CONFLICT(cle) DO UPDATE SET valeur = '1'"
        )
        if masquer_aide:
            cur.execute(
                "INSERT INTO parametres (cle, valeur) VALUES ('afficher_aide_connexion', '0') ON CONFLICT(cle) DO UPDATE SET valeur = '0'"
            )
        write_audit_entry(
            conn,
            actor,
            "MISE_EN_SERVICE_REELLE",
            f"Base initialisée à vierge pour la rentrée {nouvelle_annee} (classes/matières/enseignants conservés ; archive restaurable : {bk['filename']})",
        )
        conn.commit()
    except Exception as exc:
        try:
            conn.rollback()
        except Exception:
            pass
        raise RuntimeError(f"Mise en service interrompue et ANNULÉE (aucune donnée supprimée) : {exc}")
    return {
        "ok": True,
        "annee_scolaire": nouvelle_annee,
        "backup_filename": bk["filename"],
        "backup_sha256": bk["sha256"],
    }
