# -*- coding: utf-8 -*-
"""
BIOLAB_VISION v7.8 — Lot 1 « Pilotage » (ajouts additifs, aucune table v6.0 modifiée)

1. ALERTES PÉDAGOGIQUES   : élèves à convoquer (chute de moyenne, moyenne faible, absences non justifiées)
                            et professeurs en retard de saisie, calculés avec le moteur officiel des bulletins.
2. COURBE DE PROGRESSION  : moyennes T1 → T3 de l'élève (générale et par matière) avec la moyenne de la classe.
3. JOURNAL LISIBLE        : table structurée `historique_modifications` (qui, quoi, quand, avant → après),
                            filtrable par élève, utilisateur, domaine et période.

Les formules officielles ne sont jamais recalculées ici : tout passe par compute_class_bulletins (server.py).
"""

from datetime import datetime, date

from db_init import round_school

# =====================================================================================
# 0. MIGRATION ADDITIVE 7.8.0 + PARAMÈTRES PAR DÉFAUT
# =====================================================================================
MIGRATION_780 = {
    "version": "7.8.0",
    "description": "Pilotage v7.8 : historique structuré des modifications (notes, vie scolaire, fiche élève, caisse)",
    "up_sql": """
        CREATE TABLE IF NOT EXISTS historique_modifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            horodatage TEXT NOT NULL,
            utilisateur TEXT NOT NULL DEFAULT '',
            role TEXT DEFAULT '',
            ip_source TEXT DEFAULT '',
            domaine TEXT NOT NULL,
            eleve_id INTEGER DEFAULT NULL,
            eleve_libelle TEXT DEFAULT '',
            contexte TEXT DEFAULT '',
            champ TEXT DEFAULT '',
            ancienne_valeur TEXT DEFAULT '',
            nouvelle_valeur TEXT DEFAULT '',
            origine TEXT DEFAULT 'Saisie'
        );
        CREATE INDEX IF NOT EXISTS idx_histo_eleve ON historique_modifications(eleve_id);
        CREATE INDEX IF NOT EXISTS idx_histo_date ON historique_modifications(horodatage);
    """,
    "rollback_sql": "DROP TABLE IF EXISTS historique_modifications;",
}

# Seuils réglables par le Directeur (Paramètres › Alertes pédagogiques)
SEUILS_DEFAUT = {
    "alerte_chute_points": "3",        # 1, 2, 3 ou 4 points (choix de l'établissement)
    "alerte_moyenne_min": "8",         # moyenne trimestrielle en dessous de laquelle on convoque
    "alerte_absences_nj_h": "10",      # heures d'absence non justifiée sur le trimestre
    "alerte_completude_min": "80",     # % de notes saisies en dessous duquel un professeur est « en retard »
    "alerte_date_limite_notes": "",    # AAAA-MM-JJ : après cette date, toute note manquante = retard
}
CHUTE_CHOIX = (1, 2, 3, 4)


def ensure_v78_defaults(conn):
    for k, v in SEUILS_DEFAUT.items():
        conn.execute("INSERT OR IGNORE INTO parametres (cle, valeur) VALUES (?, ?)", (k, v))


def _params(conn):
    return {r[0]: r[1] for r in conn.execute("SELECT cle, valeur FROM parametres").fetchall()}


def _now_s():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _table_exists(conn, name):
    return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())


# =====================================================================================
# 1. JOURNAL LISIBLE — historique structuré
# =====================================================================================
DOMAINES = {
    "NOTES": "Notes",
    "VIE_SCOLAIRE": "Vie scolaire",
    "FICHE_ELEVE": "Fiche élève",
    "CAISSE": "Caisse",
}

CHAMPS_LIBELLES = {
    "devoir1": "Devoir 1", "devoir2": "Devoir 2", "devoir3": "Devoir 3", "composition": "Composition",
    "dispense": "Dispense", "appreciation_perso": "Appréciation",
    "absences_justifiees_h": "Absences justifiées (h)", "absences_non_justifiees_h": "Absences non justifiées (h)",
    "retards": "Retards", "conduite_statut": "Conduite", "sanctions": "Sanctions",
    "nom": "Nom", "prenom": "Prénom(s)", "sexe": "Sexe", "date_naissance": "Date de naissance",
    "lieu_naissance": "Lieu de naissance", "classe_id": "Classe", "statut_pedagogique": "Statut pédagogique",
    "regime_tarifaire": "Régime", "est_edi": "EDI", "parent_nom": "Parent / tuteur",
    "parent_telephone": "Téléphone du parent", "parent_localite": "Localité du parent",
    "etablissement_origine": "Établissement d'origine",
    "paiement": "Encaissement", "annulation": "Annulation de reçu",
}

NOTE_FIELDS = ("devoir1", "devoir2", "devoir3", "composition", "dispense")
VS_FIELDS = ("absences_justifiees_h", "absences_non_justifiees_h", "retards", "conduite_statut", "sanctions")
ELEVE_FIELDS = ("nom", "prenom", "sexe", "date_naissance", "lieu_naissance", "classe_id", "statut_pedagogique",
                "regime_tarifaire", "est_edi", "parent_nom", "parent_telephone", "parent_localite")


def _norm(v, field=""):
    if v is None:
        v = ""
    s = str(v).strip()
    if field in ("dispense", "est_edi"):
        return "Oui" if s in ("1", "True", "true", "Oui") else "Non"
    if field in ("absences_justifiees_h", "absences_non_justifiees_h", "retards"):
        try:
            return str(int(float(s or 0)))
        except ValueError:
            return s
    if field in NOTE_VALUE_FIELDS and s:
        # « 12 », « 12.0 » et « 12,00 » sont la même note : pas de fausse modification dans le journal
        try:
            x = float(s.replace(",", "."))
            return (f"{x:.2f}".rstrip("0").rstrip(".")) if x == x else s
        except ValueError:
            return s.upper()
    return s


NOTE_VALUE_FIELDS = ("devoir1", "devoir2", "devoir3", "composition")


def eleve_label(conn, eleve_id):
    r = conn.execute(
        "SELECT e.nom, e.prenom, e.matricule, c.nom AS classe FROM eleves e LEFT JOIN classes c ON c.id = e.classe_id WHERE e.id = ?",
        (int(eleve_id),),
    ).fetchone()
    if not r:
        return f"Élève #{eleve_id}"
    return f"{r[0]} {r[1]} ({r[2]})"


def record_change(conn, *, user=None, domaine, eleve_id=None, eleve_libelle="", contexte="", champ="",
                  avant="", apres="", origine="Saisie", ip=""):
    """Insère une ligne d'historique (ne commit pas). Silencieux si la table n'existe pas encore."""
    if not _table_exists(conn, "historique_modifications"):
        return
    uname = ""
    role = ""
    if isinstance(user, dict):
        uname = user.get("nom_complet") or user.get("identifiant") or ""
        role = user.get("role") or ""
    elif user:
        uname = str(user)
    if eleve_id and not eleve_libelle:
        eleve_libelle = eleve_label(conn, eleve_id)
    conn.execute(
        """INSERT INTO historique_modifications
           (horodatage, utilisateur, role, ip_source, domaine, eleve_id, eleve_libelle, contexte, champ,
            ancienne_valeur, nouvelle_valeur, origine)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (_now_s(), uname or "Système", role, str(ip or ""), domaine, int(eleve_id) if eleve_id else None,
         eleve_libelle, contexte, champ, str(avant if avant is not None else ""), str(apres if apres is not None else ""),
         origine),
    )


def record_row_diff(conn, before, after, fields, *, user, domaine, eleve_id, contexte="", origine="Saisie",
                    ip="", eleve_libelle="", value_mapper=None):
    """Compare deux dictionnaires champ par champ et consigne chaque différence. Retourne le nombre de changements."""
    before = before or {}
    after = after or {}
    n = 0
    for f in fields:
        if f not in after:
            continue
        a = _norm(before.get(f), f)
        b = _norm(after.get(f), f)
        if f in ("dispense",) and not before:
            a = "Non"
        if a == b:
            continue
        if value_mapper:
            a, b = value_mapper(f, a), value_mapper(f, b)
        record_change(conn, user=user, domaine=domaine, eleve_id=eleve_id, eleve_libelle=eleve_libelle,
                      contexte=contexte, champ=f, avant=a, apres=b, origine=origine, ip=ip)
        n += 1
    return n


def snapshot_notes(conn, classe_id, matiere_id, trimestre):
    rows = conn.execute(
        "SELECT eleve_id, devoir1, devoir2, devoir3, composition, dispense FROM notes WHERE classe_id = ? AND matiere_id = ? AND trimestre = ?",
        (int(classe_id), int(matiere_id), int(trimestre)),
    ).fetchall()
    return {r["eleve_id"]: dict(r) for r in rows}


def snapshot_note(conn, eleve_id, matiere_id, trimestre):
    r = conn.execute(
        "SELECT devoir1, devoir2, devoir3, composition, dispense FROM notes WHERE eleve_id = ? AND matiere_id = ? AND trimestre = ?",
        (int(eleve_id), int(matiere_id), int(trimestre)),
    ).fetchone()
    return dict(r) if r else {}


def snapshot_vie_scolaire(conn, eleve_ids, trimestre):
    ids = [int(x) for x in eleve_ids]
    if not ids:
        return {}
    q = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT eleve_id, absences_justifiees_h, absences_non_justifiees_h, retards, conduite_statut, sanctions "
        f"FROM vie_scolaire WHERE trimestre = ? AND eleve_id IN ({q})",
        (int(trimestre), *ids),
    ).fetchall()
    return {r["eleve_id"]: dict(r) for r in rows}


def snapshot_eleve(conn, eleve_id):
    r = conn.execute("SELECT * FROM eleves WHERE id = ?", (int(eleve_id),)).fetchone()
    return dict(r) if r else {}


def class_name_mapper(conn):
    names = {str(r[0]): r[1] for r in conn.execute("SELECT id, nom FROM classes").fetchall()}

    def _m(field, val):
        if field == "classe_id":
            return names.get(str(val), val)
        return val
    return _m


def query_historique(conn, *, eleve_id=None, q="", domaine="", utilisateur="", date_debut="", date_fin="", limit=400):
    if not _table_exists(conn, "historique_modifications"):
        return {"ok": True, "lignes": [], "utilisateurs": [], "domaines": DOMAINES, "ancien_journal": []}
    sql = "SELECT * FROM historique_modifications WHERE 1=1"
    args = []
    if eleve_id:
        sql += " AND eleve_id = ?"
        args.append(int(eleve_id))
    if domaine and domaine in DOMAINES:
        sql += " AND domaine = ?"
        args.append(domaine)
    if utilisateur:
        sql += " AND utilisateur = ?"
        args.append(utilisateur)
    if date_debut:
        sql += " AND horodatage >= ?"
        args.append(f"{date_debut} 00:00:00")
    if date_fin:
        sql += " AND horodatage <= ?"
        args.append(f"{date_fin} 23:59:59")
    if q:
        like = f"%{q.strip()}%"
        sql += " AND (eleve_libelle LIKE ? OR contexte LIKE ? OR utilisateur LIKE ? OR ancienne_valeur LIKE ? OR nouvelle_valeur LIKE ?)"
        args.extend([like] * 5)
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(max(1, min(int(limit or 400), 2000)))
    lignes = []
    for r in conn.execute(sql, tuple(args)).fetchall():
        d = dict(r)
        d["champ_libelle"] = CHAMPS_LIBELLES.get(d["champ"], d["champ"])
        d["domaine_libelle"] = DOMAINES.get(d["domaine"], d["domaine"])
        lignes.append(d)
    users = [r[0] for r in conn.execute(
        "SELECT DISTINCT utilisateur FROM historique_modifications WHERE utilisateur != '' ORDER BY utilisateur").fetchall()]

    # Ancien journal (avant v7.8, texte libre) : lignes qui citent l'élève par son matricule
    ancien = []
    if eleve_id:
        r = conn.execute("SELECT matricule FROM eleves WHERE id = ?", (int(eleve_id),)).fetchone()
        if r and r[0]:
            for a in conn.execute(
                "SELECT horodatage, utilisateur, action, details FROM journal_audit WHERE details LIKE ? ORDER BY id DESC LIMIT 60",
                (f"%{r[0]}%",),
            ).fetchall():
                ancien.append(dict(a))
    return {"ok": True, "lignes": lignes, "utilisateurs": users, "domaines": DOMAINES, "ancien_journal": ancien}


# =====================================================================================
# 2. ALERTES PÉDAGOGIQUES
# =====================================================================================
def get_seuils(conn):
    p = _params(conn)

    def _num(key, cast=float):
        try:
            return cast(str(p.get(key, SEUILS_DEFAUT[key])).replace(",", ".") or SEUILS_DEFAUT[key])
        except ValueError:
            return cast(SEUILS_DEFAUT[key])
    chute = _num("alerte_chute_points", float)
    if int(chute) not in CHUTE_CHOIX:
        chute = 3.0
    return {
        "alerte_chute_points": int(chute),
        "alerte_moyenne_min": _num("alerte_moyenne_min", float),
        "alerte_absences_nj_h": int(_num("alerte_absences_nj_h", float)),
        "alerte_completude_min": int(_num("alerte_completude_min", float)),
        "alerte_date_limite_notes": str(p.get("alerte_date_limite_notes", "") or ""),
    }


def save_seuils(conn, body):
    """Valide et enregistre les seuils (Directeur). Ne commit pas. Retourne les seuils enregistrés.
    Les seuils absents de `body` conservent leur valeur actuelle."""
    body = {**get_seuils(conn), **{k: v for k, v in (body or {}).items() if v is not None}}
    out = {}
    try:
        chute = int(str(body.get("alerte_chute_points", "3")).strip())
    except ValueError:
        raise ValueError("La chute de moyenne doit être 1, 2, 3 ou 4 points.")
    if chute not in CHUTE_CHOIX:
        raise ValueError("La chute de moyenne doit être 1, 2, 3 ou 4 points.")
    out["alerte_chute_points"] = str(chute)
    try:
        mmin = float(str(body.get("alerte_moyenne_min", "8")).replace(",", "."))
    except ValueError:
        raise ValueError("La moyenne minimale doit être un nombre entre 0 et 20.")
    if not 0 <= mmin <= 20:
        raise ValueError("La moyenne minimale doit être comprise entre 0 et 20.")
    out["alerte_moyenne_min"] = str(round_school(mmin, 2))
    try:
        abs_h = int(float(str(body.get("alerte_absences_nj_h", "10")).replace(",", ".")))
    except ValueError:
        raise ValueError("Le seuil d'absences doit être un nombre d'heures.")
    if not 1 <= abs_h <= 500:
        raise ValueError("Le seuil d'absences doit être compris entre 1 et 500 heures.")
    out["alerte_absences_nj_h"] = str(abs_h)
    try:
        comp = int(float(str(body.get("alerte_completude_min", "80")).replace(",", ".")))
    except ValueError:
        raise ValueError("Le seuil de saisie doit être un pourcentage.")
    if not 1 <= comp <= 100:
        raise ValueError("Le seuil de saisie doit être compris entre 1 et 100 %.")
    out["alerte_completude_min"] = str(comp)
    dl = str(body.get("alerte_date_limite_notes", "") or "").strip()
    if dl:
        try:
            datetime.strptime(dl, "%Y-%m-%d")
        except ValueError:
            raise ValueError("La date limite de saisie doit être une date valide (AAAA-MM-JJ).")
    out["alerte_date_limite_notes"] = dl
    for k, v in out.items():
        conn.execute("INSERT INTO parametres (cle, valeur) VALUES (?, ?) ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur", (k, v))
    return get_seuils(conn)


def _fmt(v):
    return "—" if v is None else f"{v:.2f}".replace(".", ",")


def compute_alertes(conn, compute_bulletins_fn, trimestre=None, classes_ids=None):
    """
    Élèves à convoquer et professeurs en retard pour le trimestre (par défaut : trimestre actif).
    Une ligne par élève, avec la liste de ses motifs.
    """
    p = _params(conn)
    trim = int(trimestre or p.get("trimestre_actif", "1") or 1)
    s = get_seuils(conn)
    eleves = []
    classes = conn.execute("SELECT id, nom FROM classes ORDER BY ordre, nom").fetchall()
    for cl in classes:
        if classes_ids is not None and cl["id"] not in classes_ids:
            continue
        data = compute_bulletins_fn(conn, cl["id"], trim)
        if not data:
            continue
        for b in data.get("bulletins", []):
            el = b["eleve"]
            motifs = []
            score = 0
            moy = b.get("moyenne")
            prev = b.get(f"moy_t{trim - 1}") if trim > 1 else None
            chute = None
            if moy is not None and prev is not None:
                chute = round_school(prev - moy)
                if chute >= s["alerte_chute_points"]:
                    motifs.append({"code": "CHUTE", "texte": f"Chute de {_fmt(chute)} pts (T{trim - 1} : {_fmt(prev)} → T{trim} : {_fmt(moy)})"})
                    score += 2 + chute
            if moy is not None and moy < s["alerte_moyenne_min"]:
                motifs.append({"code": "MOYENNE", "texte": f"Moyenne T{trim} de {_fmt(moy)} (< {_fmt(s['alerte_moyenne_min'])})"})
                score += 2 + (s["alerte_moyenne_min"] - moy)
            vs = b.get("vie_scolaire") or {}
            abs_nj = int(vs.get("absences_non_justifiees_h") or 0)
            if abs_nj >= s["alerte_absences_nj_h"]:
                motifs.append({"code": "ABSENCES", "texte": f"{abs_nj} h d'absence non justifiée (≥ {s['alerte_absences_nj_h']} h)"})
                score += 2 + abs_nj / 10.0
            if motifs:
                eleves.append({
                    "eleve_id": el["id"], "matricule": el.get("matricule", ""), "nom": el.get("nom", ""),
                    "prenom": el.get("prenom", ""), "sexe": el.get("sexe", ""), "classe_id": cl["id"], "classe": cl["nom"],
                    "parent_nom": el.get("parent_nom", ""), "parent_telephone": el.get("parent_telephone", ""),
                    "moyenne": moy, "moyenne_precedente": prev, "chute": chute, "absences_nj_h": abs_nj,
                    "motifs": motifs, "score": round(score, 2),
                })
    eleves.sort(key=lambda x: (-len(x["motifs"]), -x["score"], x["classe"], x["nom"]))

    profs = compute_profs_en_retard(conn, trim, s)
    return {
        "ok": True, "trimestre": trim, "seuils": s, "chute_choix": list(CHUTE_CHOIX),
        "eleves": eleves, "professeurs": profs,
        "resume": {"nb_eleves": len(eleves), "nb_professeurs": len(profs),
                   "nb_chute": sum(1 for e in eleves if any(m["code"] == "CHUTE" for m in e["motifs"])),
                   "nb_moyenne": sum(1 for e in eleves if any(m["code"] == "MOYENNE" for m in e["motifs"])),
                   "nb_absences": sum(1 for e in eleves if any(m["code"] == "ABSENCES" for m in e["motifs"]))},
        "calcule_le": _now_s(),
    }


def compute_profs_en_retard(conn, trim, seuils):
    rows = conn.execute(
        """SELECT e.id AS enseignant_id, e.nom_complet, e.telephone,
                  cm.classe_id, c.nom AS classe_nom, m.nom AS matiere_nom,
                  COUNT(el.id) AS attendues,
                  SUM(CASE WHEN n.id IS NOT NULL
                            AND (TRIM(COALESCE(n.devoir1,''))!='' OR TRIM(COALESCE(n.devoir2,''))!='' OR TRIM(COALESCE(n.devoir3,''))!='' OR n.dispense=1)
                            AND (COALESCE(cfg.has_compo, 1)=0 OR TRIM(COALESCE(n.composition,''))!='' OR n.dispense=1)
                       THEN 1 ELSE 0 END) AS completes
           FROM classe_matieres cm
           JOIN enseignants e ON e.id = cm.enseignant_id AND e.actif = 1
           JOIN classes c ON c.id = cm.classe_id
           JOIN matieres m ON m.id = cm.matiere_id
           LEFT JOIN eleves el ON el.classe_id = cm.classe_id AND el.statut_actif = 'Actif'
           LEFT JOIN config_eval_trimestre cfg ON cfg.classe_id = cm.classe_id AND cfg.matiere_id = cm.matiere_id AND cfg.trimestre = ?
           LEFT JOIN notes n ON n.eleve_id = el.id AND n.matiere_id = cm.matiere_id AND n.trimestre = ?
           GROUP BY e.id, cm.classe_id, cm.matiere_id
           ORDER BY e.nom_complet, c.ordre, m.ordre""",
        (int(trim), int(trim)),
    ).fetchall()
    dl = seuils.get("alerte_date_limite_notes") or ""
    date_depassee = bool(dl) and date.today().strftime("%Y-%m-%d") > dl
    seuil = 100 if date_depassee else seuils["alerte_completude_min"]
    by_prof = {}
    for r in rows:
        att = int(r["attendues"] or 0)
        if att == 0:
            continue
        comp = int(r["completes"] or 0)
        d = by_prof.setdefault(r["enseignant_id"], {"enseignant_id": r["enseignant_id"], "nom_complet": r["nom_complet"],
                                                   "telephone": r["telephone"] or "", "attendues": 0, "completes": 0, "salles": []})
        d["attendues"] += att
        d["completes"] += comp
        if comp < att:
            d["salles"].append({"classe": r["classe_nom"], "matiere": r["matiere_nom"], "manquantes": att - comp, "attendues": att})
    out = []
    for d in by_prof.values():
        pct = round_school(100.0 * d["completes"] / d["attendues"], 1) if d["attendues"] else 100.0
        d["pct_complet"] = pct
        d["manquantes"] = d["attendues"] - d["completes"]
        if pct < seuil:
            d["motif"] = (f"Date limite du {dl} dépassée : {d['manquantes']} note(s) manquante(s)" if date_depassee
                          else f"{_fmt(pct).replace(',00', '')} % de notes saisies (< {seuil} %)")
            out.append(d)
    out.sort(key=lambda x: (x["pct_complet"], x["nom_complet"]))
    return out


# =====================================================================================
# 3. COURBE DE PROGRESSION D'UN ÉLÈVE
# =====================================================================================
def compute_progression(conn, eleve_id, compute_bulletins_fn):
    el = conn.execute(
        "SELECT e.id, e.nom, e.prenom, e.matricule, e.sexe, e.classe_id, c.nom AS classe_nom "
        "FROM eleves e LEFT JOIN classes c ON c.id = e.classe_id WHERE e.id = ?",
        (int(eleve_id),),
    ).fetchone()
    if not el:
        return {"ok": False, "error": "Élève introuvable."}
    el = dict(el)
    trimestres = []
    matieres = {}
    for t in (1, 2, 3):
        data = compute_bulletins_fn(conn, el["classe_id"], t)
        if not data:
            continue
        bulls = data.get("bulletins", [])
        mine = next((b for b in bulls if b["eleve_id"] == el["id"]), None)
        st = data.get("stats_classe") or {}
        trimestres.append({
            "trimestre": t,
            "moyenne": mine.get("moyenne") if mine else None,
            "rang": mine.get("rang_label") if mine else None,
            "moyenne_classe": st.get("moyenne_classe"),
            "moyenne_max": st.get("moyenne_max"),
            "moyenne_min": st.get("moyenne_min"),
            "effectif": st.get("evalues"),
        })
        # moyenne de classe par matière
        per_subject = {}
        for b in bulls:
            for ln in b.get("lignes", []):
                if ln.get("moyenne") is not None and ln.get("status") in ("OK", "PROVISOIRE"):
                    per_subject.setdefault(ln["matiere_id"], []).append(ln["moyenne"])
        for ln in (mine or {}).get("lignes", []):
            mid = ln["matiere_id"]
            m = matieres.setdefault(mid, {"matiere_id": mid, "matiere_nom": ln["matiere_nom"], "matiere_code": ln["matiere_code"],
                                         "coefficient": ln["coefficient"], "eleve": {}, "classe": {}})
            m["eleve"][t] = ln["moyenne"] if ln.get("status") in ("OK", "PROVISOIRE") else None
            vals = per_subject.get(mid, [])
            m["classe"][t] = round_school(sum(vals) / len(vals)) if vals else None
    mats = list(matieres.values())
    for m in mats:
        e = [m["eleve"].get(t) for t in (1, 2, 3)]
        known = [(i + 1, v) for i, v in enumerate(e) if v is not None]
        m["evolution"] = round_school(known[-1][1] - known[-2][1]) if len(known) >= 2 else None
        m["eleve"] = {str(k): v for k, v in m["eleve"].items()}
        m["classe"] = {str(k): v for k, v in m["classe"].items()}
    known_t = [x for x in trimestres if x["moyenne"] is not None]
    evolution = round_school(known_t[-1]["moyenne"] - known_t[-2]["moyenne"]) if len(known_t) >= 2 else None
    return {"ok": True, "eleve": el, "trimestres": trimestres, "matieres": mats, "evolution_generale": evolution}
