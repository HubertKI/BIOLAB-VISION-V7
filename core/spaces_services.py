"""
BIOLAB NEBULA 7.0 — Services Métiers des Espaces 02, 03, 04 & 05 (PDF pp. 7–10)
- Espace 02 · Scolarité : Historique longitudinal du parcours scolaire d'un élève
- Espace 03 · Pédagogie : Statistiques détaillées par matière et par classe (Filles / Garçons / Total)
- Espace 04 · Finances  : Clôtures financières périodiques & procès-verbaux d'arrêté de caisse
- Espace 05 · Documents : Registre chronologique & Archives documentaires réimprimables
"""

import os
from datetime import datetime

from core.database import BACKUP_DIR, open_readonly_db
from core.permissions import can_role_access_finance, get_professor_assigned_scope
from db_init import round_school  # v7.7 : arrondi décimal exact


# ==========================================================================
# ESPACE 02 · SCOLARITÉ : HISTORIQUE DU PARCOURS SCOLAIRE D'UN ÉLÈVE
# ==========================================================================
def build_student_school_history(conn, eleve_id, user, compute_bulletins_fn):
    cur = conn.cursor()
    el = cur.execute(
        """SELECT el.*, c.nom AS classe_nom, c.cycle AS classe_cycle, c.serie AS classe_serie
           FROM eleves el
           JOIN classes c ON c.id = el.classe_id
           WHERE el.id = ?""",
        (int(eleve_id),),
    ).fetchone()
    if not el:
        return {"ok": False, "error": "Élève introuvable."}

    el_dict = dict(el)
    # v7.5 : établissement d'origine (table additive eleves_complements)
    try:
        _rc = cur.execute("SELECT etablissement_origine FROM eleves_complements WHERE eleve_id = ?", (int(eleve_id),)).fetchone()
        el_dict["etablissement_origine"] = (_rc[0] if _rc else "") or ""
    except Exception:
        el_dict["etablissement_origine"] = ""
    cid = el_dict["classe_id"]
    matricule = el_dict["matricule"]
    annee_actuelle = (
        cur.execute("SELECT valeur FROM parametres WHERE cle='annee_scolaire'").fetchone() or ["2026-2027"]
    )[0]

    # Synthèse des 3 trimestres de l'année en cours via le moteur officiel inchangé
    trimestres_parcours = []
    synthese_annuelle = {
        "moyenne_annuelle": None,
        "rang_annuel": "—",
        "decision_conseil": "En cours d'année",
    }

    for t in (1, 2, 3):
        b_res = compute_bulletins_fn(conn, cid, t)
        match_b = next((b for b in b_res.get("bulletins", []) if b["eleve"]["id"] == int(eleve_id)), None)
        vs_row = cur.execute(
            "SELECT * FROM vie_scolaire WHERE eleve_id = ? AND trimestre = ?",
            (int(eleve_id), t),
        ).fetchone()
        vs_d = dict(vs_row) if vs_row else {}
        if match_b:
            moy_t = match_b.get("moyenne")
            nb_notes = sum(1 for lg in match_b.get("lignes", []) if lg.get("moyenne") is not None)
            trimestres_parcours.append({
                "trimestre": t,
                "moyenne": moy_t,
                "rang": match_b.get("rang_label") or "—",
                "mention": match_b.get("mention") or "—",
                "conduite": match_b.get("conduite") or vs_d.get("note_conduite") or "Bonne",
                "absences_justifiees": vs_d.get("absences_justifiees_h", vs_d.get("absences_justifiees", 0)) or 0,
                "absences_non_justifiees": vs_d.get("absences_non_justifiees_h", vs_d.get("absences_non_justifiees", 0)) or 0,
                "retards": vs_d.get("retards", 0),
                "nb_matieres_notees": nb_notes,
                "total_matieres": len(match_b.get("lignes", [])),
                "observation_conseil": vs_d.get("observation_conseil", ""),
            })
            if t == 3 or match_b.get("moyenne_annuelle") is not None:
                synthese_annuelle = {
                    "moyenne_annuelle": match_b.get("moyenne_annuelle"),
                    "rang_annuel": match_b.get("rang_annuel_label") or "—",
                    "decision_conseil": match_b.get("decision_conseil") or "En attente du 3e trimestre",
                }

    # Recherche non destructive de l'élève dans les archives SQLite antérieures (lecture seule stricte)
    annees_archivees = []
    if os.path.isdir(BACKUP_DIR):
        seen_years = {annee_actuelle}
        for fn in sorted(os.listdir(BACKUP_DIR), reverse=True):
            if not fn.endswith(".db"):
                continue
            fp = os.path.join(BACKUP_DIR, fn)
            try:
                ro = open_readonly_db(fp)
                yr_row = ro.execute("SELECT valeur FROM parametres WHERE cle='annee_scolaire'").fetchone()
                yr_val = yr_row[0] if yr_row else ""
                if yr_val and yr_val not in seen_years:
                    arch_el = ro.execute(
                        """SELECT el.statut_pedagogique, el.statut_actif, c.nom AS classe_nom
                           FROM eleves el JOIN classes c ON c.id = el.classe_id
                           WHERE el.matricule = ?""",
                        (matricule,),
                    ).fetchone()
                    if arch_el:
                        seen_years.add(yr_val)
                        nb_n_arch = ro.execute(
                            "SELECT COUNT(*) FROM notes n JOIN eleves e ON e.id = n.eleve_id WHERE e.matricule = ?",
                            (matricule,),
                        ).fetchone()[0]
                        annees_archivees.append({
                            "annee_scolaire": yr_val,
                            "classe_nom": arch_el["classe_nom"],
                            "statut_pedagogique": arch_el["statut_pedagogique"],
                            "statut_actif": arch_el["statut_actif"],
                            "nb_notes_archivees": nb_n_arch,
                            "archive_source": fn,
                        })
                ro.close()
            except Exception:
                pass

    # Vérification de complétude administrative du dossier (sans exposer les finances au Censeur)
    pieces_manquantes = []
    if not (el_dict.get("date_naissance") or "").strip():
        pieces_manquantes.append("Date de naissance")
    if not (el_dict.get("lieu_naissance") or "").strip():
        pieces_manquantes.append("Lieu de naissance")
    if not (el_dict.get("parent_nom") or "").strip():
        pieces_manquantes.append("Nom du parent/tuteur")
    if not (el_dict.get("parent_telephone") or "").strip():
        pieces_manquantes.append("Téléphone du parent/tuteur")

    # Cloisonnement RBAC strict : Finances visibles UNIQUEMENT si le profil y a droit (Directeur)
    finances_info = None
    if can_role_access_finance(user.get("role", "")):
        versements = [
            dict(r)
            for r in cur.execute(
                """SELECT numero_recu, date_paiement, montant, mode_paiement, libelle
                   FROM paiements WHERE eleve_id = ? AND annule = 0 ORDER BY id DESC""",
                (int(eleve_id),),
            ).fetchall()
        ]
        total_paye = sum(v["montant"] for v in versements)
        frais_du = int(el_dict.get("frais_scolarite_annuel") or 0)
        finances_info = {
            "frais_annuel": frais_du,
            "total_paye": total_paye,
            "reste_a_payer": max(0, frais_du - total_paye),
            "versements": versements,
        }

    # Masquer tout champ financier brut dans l'objet élève pour le Censeur
    safe_eleve = {
        "id": el_dict["id"],
        "matricule": el_dict["matricule"],
        "iue": el_dict.get("iue") or "",
        "etablissement_origine": el_dict.get("etablissement_origine", ""),
        "nom": el_dict["nom"],
        "prenom": el_dict["prenom"],
        "sexe": el_dict["sexe"],
        "date_naissance": el_dict.get("date_naissance") or "",
        "lieu_naissance": el_dict.get("lieu_naissance") or "",
        "classe_id": cid,
        "classe_nom": el_dict["classe_nom"],
        "classe_cycle": el_dict["classe_cycle"],
        "classe_serie": el_dict["classe_serie"],
        "regime_tarifaire": el_dict.get("regime_tarifaire") or "",
        "statut_pedagogique": el_dict.get("statut_pedagogique") or "Passant",
        "est_edi": bool(el_dict.get("est_edi")),
        "statut_actif": el_dict.get("statut_actif") or "Actif",
        "date_inscription": el_dict.get("date_inscription") or "",
        "parent_nom": el_dict.get("parent_nom") or "",
        "parent_telephone": el_dict.get("parent_telephone") or "",
        "parent_localite": el_dict.get("parent_localite") or "",
    }

    # Photo d'identité éventuelle (table additive photos_eleves)
    photo_uri = ""
    try:
        ph_row = cur.execute("SELECT photo_data_uri FROM photos_eleves WHERE eleve_id = ?", (int(eleve_id),)).fetchone()
        if ph_row:
            photo_uri = ph_row["photo_data_uri"]
    except Exception:
        pass

    return {
        "ok": True,
        "annee_actuelle": annee_actuelle,
        "eleve": safe_eleve,
        "photo_data_uri": photo_uri,
        "dossier_complet": len(pieces_manquantes) == 0,
        "pieces_manquantes": pieces_manquantes,
        "trimestres": trimestres_parcours,
        "synthese_annuelle": synthese_annuelle,
        "annees_archivees": annees_archivees,
        "finances": finances_info,
    }


# ==========================================================================
# ESPACE 03 · PÉDAGOGIE : STATISTIQUES PAR MATIÈRE ET PAR CLASSE
# ==========================================================================
def compute_pedagogical_statistics(conn, classe_id, trimestre, user, compute_bulletins_fn):
    role = user.get("role", "DIRECTEUR")
    cid = int(classe_id)
    trim = int(trimestre)

    allowed_matieres = None
    if role == "PROFESSEUR":
        scope = get_professor_assigned_scope(conn, user.get("enseignant_id"))
        if cid not in scope["classes"]:
            return {"ok": False, "error": "Accès réservé uniquement à vos classes attribuées."}
        allowed_matieres = {m for (c_i, m) in scope["pairs"] if c_i == cid}

    bul_res = compute_bulletins_fn(conn, cid, trim)
    cl_info = bul_res.get("classe") or {}
    bulletins = bul_res.get("bulletins") or []

    # Construction de la carte des matières de la classe
    mat_rows = conn.execute(
        """SELECT cm.matiere_id, cm.coefficient, m.code, m.nom AS matiere_nom,
                  COALESCE(e.nom_complet, 'Non attribué') AS enseignant_nom
           FROM classe_matieres cm
           JOIN matieres m ON m.id = cm.matiere_id
           LEFT JOIN enseignants e ON e.id = cm.enseignant_id
           WHERE cm.classe_id = ?
           ORDER BY m.nom""",
        (cid,),
    ).fetchall()

    stats_matieres = []
    for mr in mat_rows:
        mid = mr["matiere_id"]
        if allowed_matieres is not None and mid not in allowed_matieres:
            continue

        vals_all = []
        vals_f = []
        vals_m = []
        for b in bulletins:
            sexe = b.get("sexe") or b["eleve"].get("sexe")
            lg = next((x for x in b.get("lignes", []) if x.get("matiere_id") == mid), None)
            if lg and lg.get("moyenne_matiere") is not None and not lg.get("dispense"):
                v = float(lg["moyenne_matiere"])
                vals_all.append(v)
                if sexe == "F":
                    vals_f.append(v)
                else:
                    vals_m.append(v)

        n_eval = len(vals_all)
        n_ge10 = sum(1 for v in vals_all if v >= 10.0)
        nf_eval = len(vals_f)
        nf_ge10 = sum(1 for v in vals_f if v >= 10.0)
        nm_eval = len(vals_m)
        nm_ge10 = sum(1 for v in vals_m if v >= 10.0)

        stats_matieres.append({
            "matiere_id": mid,
            "code": mr["code"],
            "matiere_nom": mr["matiere_nom"],
            "coefficient": mr["coefficient"],
            "enseignant_nom": mr["enseignant_nom"],
            "evalues_total": n_eval,
            "evalues_filles": nf_eval,
            "evalues_garcons": nm_eval,
            "moyenne_matiere": round_school(sum(vals_all) / n_eval) if n_eval else None,
            "note_min": round_school(min(vals_all)) if n_eval else None,
            "note_max": round_school(max(vals_all)) if n_eval else None,
            "nb_moyenne_total": n_ge10,
            "taux_reussite_total": round_school((n_ge10 * 100.0) / n_eval, 1) if n_eval else 0.0,
            "nb_moyenne_filles": nf_ge10,
            "taux_reussite_filles": round_school((nf_ge10 * 100.0) / nf_eval, 1) if nf_eval else 0.0,
            "nb_moyenne_garcons": nm_ge10,
            "taux_reussite_garcons": round_school((nm_ge10 * 100.0) / nm_eval, 1) if nm_eval else 0.0,
        })

    # Synthèse globale de la classe (uniquement Directeur / Censeur, pas divulguée dans son intégralité si Professeur restreint)
    synthese_classe = None
    if role in ("DIRECTEUR", "CENSEUR"):
        moys_all = [float(b["moyenne"]) for b in bulletins if b.get("moyenne") is not None]
        moys_f = [float(b["moyenne"]) for b in bulletins if b.get("moyenne") is not None and b.get("sexe") == "F"]
        moys_m = [float(b["moyenne"]) for b in bulletins if b.get("moyenne") is not None and b.get("sexe") == "M"]
        mentions_dist = {}
        for b in bulletins:
            if b.get("moyenne") is not None:
                m_lbl = b.get("mention") or "Néant"
                mentions_dist[m_lbl] = mentions_dist.get(m_lbl, 0) + 1

        synthese_classe = {
            "effectif_inscrit": len(bulletins),
            "effectif_classe": len(moys_all),
            "moyenne_generale_classe": round_school(sum(moys_all) / len(moys_all)) if moys_all else None,
            "plus_forte_moyenne": round_school(max(moys_all)) if moys_all else None,
            "plus_faible_moyenne": round_school(min(moys_all)) if moys_all else None,
            "admis_total": sum(1 for v in moys_all if v >= 10.0),
            "taux_reussite_global": round((sum(1 for v in moys_all if v >= 10.0) * 100.0) / len(moys_all), 1) if moys_all else 0.0,
            "taux_reussite_filles": round((sum(1 for v in moys_f if v >= 10.0) * 100.0) / len(moys_f), 1) if moys_f else 0.0,
            "taux_reussite_garcons": round((sum(1 for v in moys_m if v >= 10.0) * 100.0) / len(moys_m), 1) if moys_m else 0.0,
            "mentions": mentions_dist,
        }

    return {
        "ok": True,
        "classe": cl_info,
        "trimestre": trim,
        "role_scope": role,
        "synthese_classe": synthese_classe,
        "statistiques_matieres": stats_matieres,
    }


# ==========================================================================
# ESPACE 04 · FINANCES : CLÔTURES FINANCIÈRES & ARRÊTÉS DE CAISSE
# ==========================================================================
def compute_financial_period_summary(conn, date_debut, date_fin):
    cur = conn.cursor()
    d_start = (date_debut or "2000-01-01").strip()
    d_end = (date_fin or "2099-12-31").strip()

    rec_rows = cur.execute(
        """SELECT mode_paiement, COUNT(*) AS nb_recus, COALESCE(SUM(montant), 0) AS total
           FROM paiements
           WHERE annule = 0 AND date_paiement >= ? AND date_paiement <= ?
           GROUP BY mode_paiement ORDER BY total DESC""",
        (d_start, d_end),
    ).fetchall()
    dep_rows = cur.execute(
        """SELECT categorie, COUNT(*) AS nb_pieces, COALESCE(SUM(montant), 0) AS total
           FROM depenses
           WHERE annule = 0 AND date_depense >= ? AND date_depense <= ?
           GROUP BY categorie ORDER BY total DESC""",
        (d_start, d_end),
    ).fetchall()

    tot_rec = sum(r["total"] for r in rec_rows)
    tot_dep = sum(r["total"] for r in dep_rows)
    return {
        "periode_debut": d_start,
        "periode_fin": d_end,
        "total_recettes": tot_rec,
        "total_depenses": tot_dep,
        "solde_theorique": tot_rec - tot_dep,
        "repartition_recettes": [dict(r) for r in rec_rows],
        "repartition_depenses": [dict(r) for r in dep_rows],
    }


def list_financial_closures(conn):
    rows = conn.execute(
        "SELECT * FROM clotures_financieres ORDER BY id DESC LIMIT 100"
    ).fetchall()
    return [dict(r) for r in rows]


def create_financial_closure(conn, body, actor_name):
    from core.caisse import parse_date_iso, _next_unique, NUMEROTATION_LOCK
    d_start = parse_date_iso(body.get("periode_debut") or datetime.now().strftime("%Y-01-01"), "Le début de période")
    d_end = parse_date_iso(body.get("periode_fin") or datetime.now().strftime("%Y-%m-%d"), "La fin de période")
    if d_end < d_start:
        raise ValueError("La fin de période précède son début.")
    summary = compute_financial_period_summary(conn, d_start, d_end)

    solde_theo = int(summary["solde_theorique"])
    solde_phys = int(body.get("solde_physique") if body.get("solde_physique") not in (None, "") else solde_theo)
    ecart = solde_phys - solde_theo
    obs = str(body.get("observations") or "").strip()

    now_dt = datetime.now()
    # v7.7 : référence = dernière + 1 (plus de comptage), sous le verrou de numérotation
    NUMEROTATION_LOCK.acquire()
    try:
        ref = _next_unique(conn, "clotures_financieres", "reference", f"PV-CAISSE-{now_dt.strftime('%Y')}-", 4)
    finally:
        NUMEROTATION_LOCK.release()

    cur = conn.cursor()
    cur.execute(
        """INSERT INTO clotures_financieres
           (reference, periode_debut, periode_fin, total_recettes, total_depenses, solde_theorique,
            solde_physique, ecart, observations, cree_par, statut, cree_le)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Validée', ?)""",
        (
            ref,
            d_start,
            d_end,
            summary["total_recettes"],
            summary["total_depenses"],
            solde_theo,
            solde_phys,
            ecart,
            obs,
            actor_name,
            now_dt.strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    row_id = cur.lastrowid
    created = dict(conn.execute("SELECT * FROM clotures_financieres WHERE id = ?", (row_id,)).fetchone())
    return {"closure": created, "summary": summary}


# ==========================================================================
# ESPACE 05 · DOCUMENTS : ARCHIVES DOCUMENTAIRES & REGISTRE OFFICIEL
# ==========================================================================
def list_archived_documents(conn, search_q="", type_filter=""):
    sql = """SELECT id, reference_doc, type_document, titre, concerne_label, classe_nom,
                    annee_scolaire, cree_par, cree_par_role, cree_le
             FROM archives_documentaires WHERE 1=1"""
    args = []
    if type_filter:
        sql += " AND type_document = ?"
        args.append(type_filter)
    if search_q:
        lk = f"%{search_q.strip()}%"
        sql += " AND (reference_doc LIKE ? OR titre LIKE ? OR concerne_label LIKE ? OR classe_nom LIKE ?)"
        args.extend([lk, lk, lk, lk])
    sql += " ORDER BY id DESC LIMIT 150"
    rows = [dict(r) for r in conn.execute(sql, tuple(args)).fetchall()]
    types_distincts = [
        r[0] for r in conn.execute("SELECT DISTINCT type_document FROM archives_documentaires ORDER BY type_document").fetchall()
    ]
    return {"documents": rows, "types": types_distincts}


def get_archived_document_detail(conn, doc_id):
    row = conn.execute("SELECT * FROM archives_documentaires WHERE id = ?", (int(doc_id),)).fetchone()
    if not row:
        return None
    return dict(row)


def archive_official_document(conn, body, user):
    titre = str(body.get("titre") or "Document officiel").strip()
    contenu_html = str(body.get("contenu_html") or "").strip()
    if not contenu_html:
        raise ValueError("Contenu du document vide.")

    # Détection intelligente du type si non précisé
    type_doc = str(body.get("type_document") or "").strip()
    if not type_doc:
        low = titre.lower()
        if "certificat" in low:
            type_doc = "Certificat de scolarité"
        elif "bulletin" in low:
            type_doc = "Bulletin de notes"
        elif "dpeps" in low or "statistique" in low:
            type_doc = "État statistique DPEPS"
        elif "carte" in low:
            type_doc = "Carte scolaire"
        elif "caisse" in low or "reçu" in low or "pv" in low:
            type_doc = "Pièce de trésorerie"
        else:
            type_doc = "Fiche / Liste officielle"

    annee = (
        conn.execute("SELECT valeur FROM parametres WHERE cle='annee_scolaire'").fetchone() or ["2026-2027"]
    )[0]
    now_dt = datetime.now()
    cnt = conn.execute("SELECT COUNT(*) FROM archives_documentaires").fetchone()[0] + 1
    ref_doc = f"DOC-CEGD-{now_dt.strftime('%Y')}-{cnt:04d}"

    cur = conn.cursor()
    cur.execute(
        """INSERT INTO archives_documentaires
           (reference_doc, type_document, titre, concerne_label, classe_nom, annee_scolaire,
            contenu_html, cree_par, cree_par_role, cree_le)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            ref_doc,
            type_doc,
            titre,
            str(body.get("concerne_label") or "").strip(),
            str(body.get("classe_nom") or "").strip(),
            annee,
            contenu_html,
            user.get("nom_complet", "Direction"),
            user.get("role", "DIRECTEUR"),
            now_dt.strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    return {
        "id": cur.lastrowid,
        "reference_doc": ref_doc,
        "type_document": type_doc,
        "titre": titre,
        "cree_le": now_dt.strftime("%Y-%m-%d %H:%M:%S"),
    }


# ==========================================================================
# VOLET 4A · PHOTOS D'IDENTITÉ ÉLÈVES HORS-LIGNE (CARTES SCOLAIRES & DOSSIERS)
# ==========================================================================
def get_student_photos_map(conn, classe_id=0, eleve_id=0):
    if eleve_id:
        row = conn.execute("SELECT eleve_id, photo_data_uri, updated_at FROM photos_eleves WHERE eleve_id = ?", (int(eleve_id),)).fetchone()
        return {str(row["eleve_id"]): row["photo_data_uri"]} if row else {}
    if classe_id:
        rows = conn.execute(
            """SELECT p.eleve_id, p.photo_data_uri
               FROM photos_eleves p
               JOIN eleves e ON e.id = p.eleve_id
               WHERE e.classe_id = ?""",
            (int(classe_id),),
        ).fetchall()
        return {str(r["eleve_id"]): r["photo_data_uri"] for r in rows}
    rows = conn.execute("SELECT eleve_id FROM photos_eleves").fetchall()
    return {str(r["eleve_id"]): True for r in rows}


def save_or_delete_student_photo(conn, body, actor_name):
    eid = int(body.get("eleve_id") or 0)
    if not eid:
        raise ValueError("Identifiant élève manquant.")
    if body.get("delete"):
        conn.execute("DELETE FROM photos_eleves WHERE eleve_id = ?", (eid,))
        return {"deleted": True, "eleve_id": eid}

    uri = str(body.get("photo_data_uri") or "").strip()
    if not any(uri.startswith(pfx) for pfx in ("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")):
        raise ValueError("Format photo invalide (attendu : JPEG, PNG ou WebP redimensionné côté client).")
    if len(uri) > 95_000:
        raise ValueError("Photo trop volumineuse (> 70 Ko). Utilisez le redimensionnement automatique côté client (~220-300 px).")

    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """INSERT INTO photos_eleves (eleve_id, photo_data_uri, updated_by, updated_at)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(eleve_id) DO UPDATE SET
             photo_data_uri = excluded.photo_data_uri,
             updated_by = excluded.updated_by,
             updated_at = excluded.updated_at""",
        (eid, uri, actor_name, now_s),
    )
    return {"saved": True, "eleve_id": eid, "updated_at": now_s}


# ==========================================================================
# VOLET 4B · CONSEIL DE CLASSE, TABLEAU D'HONNEUR & PALMARÈS ANNUEL (T1-T2-T3)
# ==========================================================================
def build_conseil_et_palmares_classe(conn, classe_id, trimestre, compute_bulletins_fn):
    cid = int(classe_id)
    trim = int(trimestre)
    bul_res = compute_bulletins_fn(conn, cid, trim)
    cl_info = dict(bul_res.get("classe") or {})

    # Professeur principal éventuel
    pp_row = conn.execute(
        """SELECT e.nom_complet FROM classes c
           LEFT JOIN enseignants e ON e.id = c.prof_principal_id
           WHERE c.id = ?""",
        (cid,),
    ).fetchone()
    cl_info["prof_principal_nom"] = (pp_row["nom_complet"] if pp_row and pp_row["nom_complet"] else "Non désigné")

    annee = (conn.execute("SELECT valeur FROM parametres WHERE cle='annee_scolaire'").fetchone() or ["2026-2027"])[0]

    # Pour obtenir également le récapitulatif annuel T1 / T2 / T3 complet, on interroge T3 (qui contient moy_t1, moy_t2, moy_t3, moyenne_annuelle, decision_conseil)
    bul_ann_res = compute_bulletins_fn(conn, cid, 3) if trim != 3 else bul_res
    ann_by_id = {b["eleve"]["id"]: b for b in (bul_ann_res.get("bulletins") or [])}

    bulletins = bul_res.get("bulletins") or []
    moys_all = [float(b["moyenne"]) for b in bulletins if b.get("moyenne") is not None]
    moys_f = [float(b["moyenne"]) for b in bulletins if b.get("moyenne") is not None and b.get("sexe") == "F"]
    moys_m = [float(b["moyenne"]) for b in bulletins if b.get("moyenne") is not None and b.get("sexe") == "M"]

    mentions_count = {}
    lignes_conseil = []
    laureats_honneur = []

    for b in bulletins:
        el = b["eleve"]
        eid = el["id"]
        b_ann = ann_by_id.get(eid, b)
        moy = b.get("moyenne")
        mention = b.get("mention") or "Néant"
        conduite = b.get("conduite") or "Bonne"
        if moy is not None:
            mentions_count[mention] = mentions_count.get(mention, 0) + 1

        vs = b.get("vie_scolaire") or {}
        item = {
            "eleve_id": eid,
            "matricule": el["matricule"],
            "nom": el["nom"],
            "prenom": el["prenom"],
            "sexe": el["sexe"],
            "date_naissance": el.get("date_naissance") or "",
            "lieu_naissance": el.get("lieu_naissance") or "",
            "statut_pedagogique": el.get("statut_pedagogique") or "Passant",
            "moyenne_trim": moy,
            "rang_trim": b.get("rang_label") or "—",
            "rang_num": b.get("rang_num") or 9999,
            "mention": mention,
            "conduite": conduite,
            "absences_nj": vs.get("absences_non_justifiees", 0),
            "appreciation_generale": b.get("appreciation_generale") or "",
            "moy_t1": b_ann.get("moy_t1"),
            "moy_t2": b_ann.get("moy_t2"),
            "moy_t3": b_ann.get("moy_t3"),
            "moyenne_annuelle": b_ann.get("moyenne_annuelle"),
            "rang_annuel": b_ann.get("rang_annuel_label") or "—",
            "decision_annuelle": b_ann.get("decision_conseil") or "En cours",
        }
        lignes_conseil.append(item)

        if moy is not None and float(moy) >= 12.0 and "blâme" not in conduite.lower():
            distinction = "Tableau d'Honneur + Félicitations" if float(moy) >= 16.0 else (
                "Tableau d'Honneur + Encouragements" if float(moy) >= 14.0 else "Tableau d'Honneur"
            )
            laureats_honneur.append({**item, "distinction": distinction})

    # Tri par rang du trimestre pour le PV de conseil
    lignes_conseil.sort(key=lambda x: (x["rang_num"], x["nom"], x["prenom"]))
    laureats_honneur.sort(key=lambda x: (x["rang_num"], x["nom"], x["prenom"]))

    bilan = {
        "effectif_inscrit": len(bulletins),
        "effectif_classe": len(moys_all),
        "nb_filles": sum(1 for b in bulletins if b.get("sexe") == "F"),
        "nb_garcons": sum(1 for b in bulletins if b.get("sexe") == "M"),
        "moyenne_generale_classe": round_school(sum(moys_all) / len(moys_all)) if moys_all else None,
        "moyenne_max": round_school(max(moys_all)) if moys_all else None,
        "moyenne_min": round_school(min(moys_all)) if moys_all else None,
        "nb_admis_trim": sum(1 for v in moys_all if v >= 10.0),
        "taux_reussite_global": round((sum(1 for v in moys_all if v >= 10.0) * 100.0) / len(moys_all), 1) if moys_all else 0.0,
        "taux_reussite_filles": round((sum(1 for v in moys_f if v >= 10.0) * 100.0) / len(moys_f), 1) if moys_f else 0.0,
        "taux_reussite_garcons": round((sum(1 for v in moys_m if v >= 10.0) * 100.0) / len(moys_m), 1) if moys_m else 0.0,
        "mentions": mentions_count,
        "nb_laureats_honneur": len(laureats_honneur),
    }

    return {
        "ok": True,
        "annee_scolaire": annee,
        "trimestre": trim,
        "classe": cl_info,
        "bilan": bilan,
        "eleves": lignes_conseil,
        "laureats_honneur": laureats_honneur,
    }
