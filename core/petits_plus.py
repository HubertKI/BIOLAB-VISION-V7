# -*- coding: utf-8 -*-
"""
BIOLAB_VISION 7.0 NEBULA — v7.5 « Les Petits Plus »
====================================================
Services métier (100 % hors-ligne, SQLite) pour les spécifications complémentaires :

  1. Libellés mémorisés (autocomplétion des saisies répétitives : versements, dépenses, motifs…)
  2. Fiche élève enrichie (Établissement d'origine + chronologie complète du dossier)
  3. Mode d'édition verrouillable des paramètres critiques (noms de classes, coefficients, frais…)
  4. Affectation des classes dès l'identification d'un professeur + historique des réaffectations
  5. Créneaux horaires officiels de l'emploi du temps (avec récréation et pause méridienne)
  6. Suivi des enseignants (ponctualité, assiduité, cahier de textes) & Fiche B de notation
  7. Actes administratifs (certificats administratif, non-logement, prise et cessation de service)
  8. Rubrique « À propos / Concepteur »

Toutes les nouvelles données vivent dans des tables ADDITIVES (migration 7.5.0) :
les 17 tables historiques v6.0 ne sont jamais modifiées dans leur structure.
"""

import html
import json
import math
import re
from datetime import datetime, date, timedelta
from db_init import round_school  # v7.7 : arrondi scolaire unique (demi-supérieur exact)

# =====================================================================================
# 0. MIGRATION ADDITIVE 7.5.0
# =====================================================================================
MIGRATION_750 = {
    "version": "7.5.0",
    "description": "Petits Plus v7.5 : libellés mémorisés, compléments élève, verrous d'édition, dossier administratif "
                   "et suivi des enseignants, historique des affectations, numérotation des actes, notation annuelle",
    "up_sql": """
        CREATE TABLE IF NOT EXISTS libelles_memorises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            categorie TEXT NOT NULL,
            libelle TEXT NOT NULL,
            nb_utilisations INTEGER NOT NULL DEFAULT 0,
            epingle INTEGER NOT NULL DEFAULT 0,
            dernier_usage TEXT DEFAULT '',
            UNIQUE(categorie, libelle)
        );
        CREATE TABLE IF NOT EXISTS eleves_complements (
            eleve_id INTEGER PRIMARY KEY,
            etablissement_origine TEXT DEFAULT '',
            observations TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS verrous_parametres (
            domaine TEXT PRIMARY KEY,
            etat TEXT NOT NULL DEFAULT 'OUVERT',
            valide_par TEXT DEFAULT '',
            valide_le TEXT DEFAULT '',
            edition_jusqu_a TEXT DEFAULT '',
            motif TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS enseignants_dossier_admin (
            enseignant_id INTEGER PRIMARY KEY,
            emploi TEXT DEFAULT '',
            option_discipline TEXT DEFAULT '',
            categorie TEXT DEFAULT '',
            echelle TEXT DEFAULT '',
            classe_grade TEXT DEFAULT '',
            echelon TEXT DEFAULT '',
            note_service_numero TEXT DEFAULT '',
            note_service_date TEXT DEFAULT '',
            date_prise_service TEXT DEFAULT '',
            loge INTEGER NOT NULL DEFAULT 0,
            date_cessation TEXT DEFAULT '',
            note_cessation_numero TEXT DEFAULT '',
            note_cessation_date TEXT DEFAULT '',
            nouvelle_affectation TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS suivi_enseignants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            enseignant_id INTEGER NOT NULL,
            annee_scolaire TEXT NOT NULL,
            date_jour TEXT NOT NULL,
            type_evenement TEXT NOT NULL,
            heures REAL NOT NULL DEFAULT 0,
            minutes_retard INTEGER NOT NULL DEFAULT 0,
            seances_prevues INTEGER NOT NULL DEFAULT 0,
            seances_renseignees INTEGER NOT NULL DEFAULT 0,
            justifiee INTEGER NOT NULL DEFAULT 0,
            motif TEXT DEFAULT '',
            observation TEXT DEFAULT '',
            saisi_par TEXT NOT NULL,
            cree_le TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_suivi_ens ON suivi_enseignants(enseignant_id, annee_scolaire);
        CREATE TABLE IF NOT EXISTS historique_affectations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            enseignant_id INTEGER NOT NULL,
            classe_id INTEGER NOT NULL,
            matiere_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            horodatage TEXT NOT NULL,
            auteur TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS compteur_actes (
            annee TEXT PRIMARY KEY,
            dernier_numero INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS evaluations_annuelles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            enseignant_id INTEGER NOT NULL,
            annee_scolaire TEXT NOT NULL,
            saisie_json TEXT NOT NULL DEFAULT '{}',
            maj_par TEXT DEFAULT '',
            maj_le TEXT DEFAULT '',
            UNIQUE(enseignant_id, annee_scolaire)
        );
    """,
    "rollback_sql": """
        DROP TABLE IF EXISTS evaluations_annuelles;
        DROP TABLE IF EXISTS compteur_actes;
        DROP TABLE IF EXISTS historique_affectations;
        DROP INDEX IF EXISTS idx_suivi_ens;
        DROP TABLE IF EXISTS suivi_enseignants;
        DROP TABLE IF EXISTS enseignants_dossier_admin;
        DROP TABLE IF EXISTS verrous_parametres;
        DROP TABLE IF EXISTS eleves_complements;
        DROP TABLE IF EXISTS libelles_memorises;
    """,
}

# Paramètres par défaut ajoutés en v7.5 (insérés sans jamais écraser une valeur existante)
DEFAULT_CRENEAUX = [
    {"ordre": 1, "debut": "07h00", "fin": "07h55", "type": "cours", "periode": "Matin"},
    {"ordre": 2, "debut": "07h55", "fin": "08h55", "type": "cours", "periode": "Matin"},
    {"ordre": 3, "debut": "08h55", "fin": "09h55", "type": "cours", "periode": "Matin"},
    {"ordre": 0, "debut": "09h55", "fin": "10h10", "type": "pause", "periode": "Récréation"},
    {"ordre": 4, "debut": "10h10", "fin": "11h05", "type": "cours", "periode": "Fin de matinée"},
    {"ordre": 5, "debut": "11h05", "fin": "12h00", "type": "cours", "periode": "Fin de matinée"},
    {"ordre": 0, "debut": "12h00", "fin": "15h00", "type": "pause", "periode": "Pause méridienne"},
    {"ordre": 6, "debut": "15h00", "fin": "16h00", "type": "cours", "periode": "Après-midi"},
    {"ordre": 7, "debut": "16h00", "fin": "17h00", "type": "cours", "periode": "Après-midi"},
    {"ordre": 8, "debut": "17h00", "fin": "18h00", "type": "cours", "periode": "Après-midi"},
]

V75_DEFAULT_PARAMS = {
    "creneaux_horaires": json.dumps(DEFAULT_CRENEAUX, ensure_ascii=False),
    "nom_etablissement_courant": "CEG de Diabo",
    "province": "Gourma",
    "chef_etablissement_grade": "",
    "chef_etablissement_matricule": "",
    "chef_etablissement_emploi": "",
    "chef_etablissement_categorie": "",
    "chef_etablissement_echelle": "",
    "chef_etablissement_classe": "",
    "chef_etablissement_echelon": "",
    "intendant_nom": "",
    "intendant_titre": "Attaché d'Intendance scolaire et universitaire",
    "numero_acte_suffixe": "/MESFPT/RGLM/DRESFPT/DPESFPT-GRM/CDBO",
    "entete_actes": "",
    "ministere_fonction_publique": "MINISTERE DE LA FONCTION PUBLIQUE DU TRAVAIL ET DE LA SECURITE SOCIALE",
    "ministere_institution_agent": "MESFPT",
    "date_rentree": "",
    "semaines_effectives": "",
}


def ensure_v75_defaults(conn):
    for k, v in V75_DEFAULT_PARAMS.items():
        conn.execute("INSERT OR IGNORE INTO parametres (cle, valeur) VALUES (?, ?)", (k, v))
    for dom in LOCK_DOMAINS:
        conn.execute("INSERT OR IGNORE INTO verrous_parametres (domaine, etat) VALUES (?, 'OUVERT')", (dom,))
    _seed_default_labels(conn)
    fix_legacy_official_values(conn)


def _now_s():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _params(conn):
    return {r[0]: r[1] for r in conn.execute("SELECT cle, valeur FROM parametres").fetchall()}


def _annee(conn):
    row = conn.execute("SELECT valeur FROM parametres WHERE cle='annee_scolaire'").fetchone()
    return (row[0] if row else "") or "2026-2027"


def esc(v):
    return html.escape("" if v is None else str(v), quote=True)


# =====================================================================================
# 1. LIBELLÉS MÉMORISÉS (saisies répétitives)
# =====================================================================================
LABEL_CATEGORIES = {
    "versement": "Objets de versement (reçus de caisse)",
    "depense": "Désignations de dépenses",
    "beneficiaire": "Bénéficiaires / fournisseurs",
    "motif_absence_prof": "Motifs d'absence / retard des enseignants",
    "observation_suivi": "Observations de suivi des enseignants",
    "motif_billet": "Motifs des billets de vie scolaire",
    "motif_sortie": "Motifs de sortie / départ d'élèves",
    "etablissement_origine": "Établissements d'origine des élèves",
    "observation_caisse": "Observations de clôture de caisse",
    "salle": "Salles de classe",
}

_DEFAULT_LABELS = {
    "versement": [
        "Frais d'inscription & APE", "1ère tranche frais de scolarité", "2ème tranche frais de scolarité",
        "Solde des frais de scolarité", "Cotisation APE", "Tenue scolaire", "Frais d'examen blanc",
    ],
    "depense": [
        "Achat de rames de papier A4", "Fournitures de bureau", "Craie & marqueurs",
        "Carburant / déplacement DPESFPT", "Entretien & réparations",
    ],
    "motif_absence_prof": [
        "Maladie (certificat médical)", "Convocation administrative", "Formation / séminaire pédagogique",
        "Événement familial", "Absence non justifiée", "Retard (transport)",
    ],
    "motif_sortie": ["Transfert dans un autre établissement", "Abandon", "Changement de résidence des parents"],
}


def _seed_default_labels(conn):
    for cat, labels in _DEFAULT_LABELS.items():
        for lb in labels:
            conn.execute(
                "INSERT OR IGNORE INTO libelles_memorises (categorie, libelle, nb_utilisations, epingle, dernier_usage) VALUES (?, ?, 0, 0, '')",
                (cat, lb),
            )


def _clean_label(txt):
    txt = re.sub(r"\s+", " ", str(txt or "")).strip()
    return txt[:160]


def remember_label(conn, categorie, libelle, epingle=None):
    cat = str(categorie or "").strip()
    lb = _clean_label(libelle)
    if cat not in LABEL_CATEGORIES or len(lb) < 2:
        return False
    conn.execute(
        """INSERT INTO libelles_memorises (categorie, libelle, nb_utilisations, epingle, dernier_usage)
           VALUES (?, ?, 1, ?, ?)
           ON CONFLICT(categorie, libelle) DO UPDATE SET
               nb_utilisations = nb_utilisations + 1,
               dernier_usage = excluded.dernier_usage""",
        (cat, lb, 1 if epingle else 0, _now_s()),
    )
    if epingle is not None:
        conn.execute("UPDATE libelles_memorises SET epingle = ? WHERE categorie = ? AND libelle = ?", (1 if epingle else 0, cat, lb))
    return True


def list_labels(conn, categorie="", q="", limit=30):
    sql = "SELECT id, categorie, libelle, nb_utilisations, epingle, dernier_usage FROM libelles_memorises WHERE 1=1"
    args = []
    if categorie:
        sql += " AND categorie = ?"
        args.append(categorie)
    if q:
        sql += " AND libelle LIKE ?"
        args.append(f"%{q}%")
    sql += " ORDER BY epingle DESC, nb_utilisations DESC, dernier_usage DESC, libelle COLLATE NOCASE ASC LIMIT ?"
    args.append(max(1, min(int(limit or 30), 500)))
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


# =====================================================================================
# 2. FICHE ÉLÈVE : COMPLÉMENTS & CHRONOLOGIE
# =====================================================================================
def get_student_complements(conn, eleve_id):
    row = conn.execute("SELECT * FROM eleves_complements WHERE eleve_id = ?", (int(eleve_id),)).fetchone()
    return dict(row) if row else {"eleve_id": int(eleve_id), "etablissement_origine": "", "observations": ""}


def save_student_complements(conn, eleve_id, body):
    etab = _clean_label(body.get("etablissement_origine", ""))
    obs = str(body.get("observations", "") or "").strip()[:1000]
    conn.execute(
        """INSERT INTO eleves_complements (eleve_id, etablissement_origine, observations, updated_at)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(eleve_id) DO UPDATE SET etablissement_origine = excluded.etablissement_origine,
               observations = CASE WHEN ? THEN excluded.observations ELSE observations END,
               updated_at = excluded.updated_at""",
        (int(eleve_id), etab, obs, _now_s(), 1 if "observations" in body else 0),
    )
    if etab:
        remember_label(conn, "etablissement_origine", etab)
    return get_student_complements(conn, eleve_id)


def build_student_timeline(conn, eleve_id):
    """Chronologie complète du dossier élève (inscription, versements, vie scolaire, billets, examens, documents, audit)."""
    eid = int(eleve_id)
    el = conn.execute(
        "SELECT e.*, c.nom AS classe_nom FROM eleves e LEFT JOIN classes c ON c.id = e.classe_id WHERE e.id = ?", (eid,)
    ).fetchone()
    if not el:
        return {"ok": False, "error": "Élève introuvable."}
    el = dict(el)
    events = []

    def add(dt, cat, titre, detail="", icone="•"):
        events.append({"date": str(dt or "")[:16], "categorie": cat, "titre": titre, "detail": detail, "icone": icone})

    comp = get_student_complements(conn, eid)
    origine = comp.get("etablissement_origine") or ""
    add(el.get("date_inscription"), "Scolarité", f"Inscription en {el.get('classe_nom') or '—'}",
        f"Statut : {el.get('statut_pedagogique')} · Régime : {el.get('regime_tarifaire')}"
        + (f" · Établissement d'origine : {origine}" if origine else ""), "📝")
    for p in conn.execute("SELECT * FROM paiements WHERE eleve_id = ? ORDER BY date_paiement, id", (eid,)).fetchall():
        p = dict(p)
        etat = " (ANNULÉ : " + str(p.get("motif_annulation") or "") + ")" if p.get("annule") else ""
        add(p.get("date_paiement"), "Finances", f"Reçu {p.get('numero_recu')} — {int(p.get('montant') or 0):,} FCFA".replace(",", " "),
            f"{p.get('libelle') or ''} · {p.get('mode_paiement') or ''}{etat}", "💳")
    for v in conn.execute("SELECT * FROM vie_scolaire WHERE eleve_id = ? ORDER BY trimestre", (eid,)).fetchall():
        v = dict(v)
        if any([v.get("absences_justifiees_h"), v.get("absences_non_justifiees_h"), v.get("retards"), v.get("sanctions"), v.get("observations_pp")]):
            add(f"T{v['trimestre']}", "Vie scolaire", f"Bilan vie scolaire — Trimestre {v['trimestre']}",
                f"Abs. J : {v.get('absences_justifiees_h') or 0}h · Abs. NJ : {v.get('absences_non_justifiees_h') or 0}h · "
                f"Retards : {v.get('retards') or 0} · Conduite : {v.get('conduite_statut') or '—'}"
                + (f" · Sanctions : {v.get('sanctions')}" if v.get("sanctions") else ""), "🧭")
    try:
        for b in conn.execute("SELECT * FROM billets_vie_scolaire WHERE eleve_id = ? ORDER BY date_evenement", (eid,)).fetchall():
            b = dict(b)
            add(b.get("date_evenement") or b.get("cree_le"), "Vie scolaire", f"Billet {b.get('type_billet')} ({b.get('reference_billet')})",
                f"{b.get('motif') or ''}" + (f" · Décision : {b.get('decision_censorat')}" if b.get("decision_censorat") else ""), "🎫")
    except Exception:
        pass
    try:
        for x in conn.execute("SELECT * FROM examens_candidats WHERE eleve_id = ?", (eid,)).fetchall():
            x = dict(x)
            add(x.get("mis_a_jour_le"), "Examens", f"Candidat {x.get('type_examen')} {x.get('annee_scolaire')}",
                f"PV : {x.get('numero_pv') or '—'} · Centre : {x.get('centre_examen') or '—'} · Vœu 1 : {x.get('voeu_orientation_1') or '—'}", "🎓")
    except Exception:
        pass
    nom_label = f"{el['nom']} {el['prenom']}".strip()
    try:
        for d in conn.execute(
            "SELECT reference_doc, type_document, titre, cree_le FROM archives_documentaires WHERE concerne_label LIKE ? OR concerne_label LIKE ? ORDER BY cree_le",
            (f"%{el['matricule']}%", f"%{nom_label}%"),
        ).fetchall():
            add(d["cree_le"], "Documents", f"{d['type_document']} — {d['reference_doc']}", d["titre"], "📄")
    except Exception:
        pass
    for a in conn.execute(
        "SELECT horodatage, utilisateur, action, details FROM journal_audit WHERE details LIKE ? ORDER BY horodatage LIMIT 200",
        (f"%{el['matricule']}%",),
    ).fetchall():
        if a["action"] in ("ENCAISSEMENT",):
            continue
        add(a["horodatage"], "Journal", a["action"].replace("_", " ").title(), f"{a['details']} — par {a['utilisateur']}", "🗂️")
    if el.get("statut_actif") and el.get("statut_actif") != "Actif":
        add("", "Scolarité", f"Sortie : {el.get('statut_actif')}", el.get("motif_sortie") or "", "🚪")

    def sort_key(ev):
        d = ev["date"]
        return (0, d) if re.match(r"^\d{4}-\d{2}-\d{2}", d) else (1, d)

    events.sort(key=sort_key)
    return {"ok": True, "eleve_id": eid, "etablissement_origine": origine, "evenements": events}


# =====================================================================================
# 3. MODE D'ÉDITION VERROUILLABLE DES PARAMÈTRES CRITIQUES
# =====================================================================================
LOCK_DOMAINS = {
    "classes_noms": {"label": "Noms des classes (ex. « 6e A » → « 6e »)", "param_keys": []},
    "coefficients": {"label": "Coefficients des matières par classe", "param_keys": []},
    "frais_scolarite": {"label": "Frais de scolarité, APE & catalogue des frais annexes", "param_keys": ["catalogue_frais_annexes"]},
    "formule_annuelle": {"label": "Formule officielle de la moyenne annuelle", "param_keys": ["formule_annuelle"]},
    "entete_officiel": {
        "label": "En-tête officiel des imprimés (timbre, établissement, signataire)",
        "param_keys": ["timbre_ligne1", "timbre_region", "timbre_direction_regionale", "timbre_direction_provinciale",
                       "nom_etablissement", "code_etablissement", "devise_pays", "chef_etablissement_titre",
                       "chef_etablissement_nom", "numero_acte_suffixe", "entete_actes"],
    },
    "creneaux_horaires": {"label": "Créneaux horaires de l'emploi du temps", "param_keys": ["creneaux_horaires"]},
}
EDITION_WINDOW_MINUTES = 20


class LockedError(Exception):
    """Levée quand une valeur critique verrouillée est modifiée depuis un écran courant."""


def list_locks(conn):
    out = []
    now = datetime.now()
    for dom, meta in LOCK_DOMAINS.items():
        row = conn.execute("SELECT * FROM verrous_parametres WHERE domaine = ?", (dom,)).fetchone()
        d = dict(row) if row else {"domaine": dom, "etat": "OUVERT", "valide_par": "", "valide_le": "", "edition_jusqu_a": "", "motif": ""}
        if d["etat"] == "EDITION":
            try:
                if datetime.strptime(d["edition_jusqu_a"], "%Y-%m-%d %H:%M:%S") < now:
                    d["etat"] = "VERROUILLE"
            except Exception:
                d["etat"] = "VERROUILLE"
        d["label"] = meta["label"]
        d["modifiable"] = d["etat"] in ("OUVERT", "EDITION")
        out.append(d)
    return out


def is_domain_editable(conn, domaine):
    for d in list_locks(conn):
        if d["domaine"] == domaine:
            return d["modifiable"]
    return True


def require_editable(conn, domaine):
    if not is_domain_editable(conn, domaine):
        raise LockedError(
            f"🔒 « {LOCK_DOMAINS[domaine]['label']} » est validé et verrouillé. "
            "Pour le modifier : Paramètres › Centre d'édition sécurisée › Rouvrir l'édition (mot de passe Directeur)."
        )


def validate_and_lock(conn, domaine, actor):
    doms = list(LOCK_DOMAINS) if domaine == "ALL" else [domaine]
    for dom in doms:
        if dom not in LOCK_DOMAINS:
            raise ValueError("Domaine de verrouillage inconnu.")
        conn.execute(
            """INSERT INTO verrous_parametres (domaine, etat, valide_par, valide_le, edition_jusqu_a, motif)
               VALUES (?, 'VERROUILLE', ?, ?, '', '')
               ON CONFLICT(domaine) DO UPDATE SET etat='VERROUILLE', valide_par=excluded.valide_par,
                   valide_le=excluded.valide_le, edition_jusqu_a=''""",
            (dom, actor, _now_s()),
        )
    return doms


def reopen_for_edition(conn, domaine, actor, motif="", minutes=EDITION_WINDOW_MINUTES):
    if domaine not in LOCK_DOMAINS:
        raise ValueError("Domaine de verrouillage inconnu.")
    until = (datetime.now() + timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """INSERT INTO verrous_parametres (domaine, etat, valide_par, valide_le, edition_jusqu_a, motif)
           VALUES (?, 'EDITION', ?, ?, ?, ?)
           ON CONFLICT(domaine) DO UPDATE SET etat='EDITION', edition_jusqu_a=excluded.edition_jusqu_a, motif=excluded.motif""",
        (domaine, actor, _now_s(), until, str(motif or "")[:300]),
    )
    return until


def check_param_changes_allowed(conn, body):
    """Refuse toute modification d'une clé de paramètre appartenant à un domaine verrouillé (valeur réellement changée)."""
    current = _params(conn)
    for dom, meta in LOCK_DOMAINS.items():
        changed = []
        for k in meta["param_keys"]:
            if k in body:
                v = body[k]
                new_s = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else str(v)
                old_s = current.get(k, "")
                if k in ("catalogue_frais_annexes", "creneaux_horaires"):
                    try:
                        same = json.loads(new_s) == json.loads(old_s or "null")
                    except Exception:
                        same = new_s == old_s
                else:
                    same = new_s.strip() == str(old_s).strip()
                if not same:
                    changed.append(k)
        if changed:
            require_editable(conn, dom)


def apply_structure_edits(conn, body, actor, log_fn):
    """Édition sécurisée : noms de classes, frais par classe, coefficients (avec ancienne → nouvelle valeur au journal)."""
    nb = 0
    for c in body.get("classes", []) or []:
        cid = int(c["id"])
        row = conn.execute("SELECT nom, frais_scolarite, frais_ape FROM classes WHERE id = ?", (cid,)).fetchone()
        if not row:
            continue
        if "nom" in c:
            new_nom = re.sub(r"\s+", " ", str(c["nom"] or "")).strip()
            if not new_nom:
                raise ValueError("Le nom d'une classe ne peut pas être vide.")
            if new_nom != row["nom"]:
                require_editable(conn, "classes_noms")
                dup = conn.execute("SELECT id FROM classes WHERE nom = ? AND id != ?", (new_nom, cid)).fetchone()
                if dup:
                    raise ValueError(f"Une autre classe porte déjà le nom « {new_nom} ».")
                conn.execute("UPDATE classes SET nom = ? WHERE id = ?", (new_nom, cid))
                log_fn(conn, actor, "EDITION_SECURISEE", f"Classe #{cid} : nom « {row['nom']} » → « {new_nom} »")
                nb += 1
        for key in ("frais_scolarite", "frais_ape"):
            if key in c and c[key] not in (None, ""):
                new_v = int(c[key])
                if new_v < 0:
                    raise ValueError("Montant de frais invalide.")
                if new_v != int(row[key] or 0):
                    require_editable(conn, "frais_scolarite")
                    conn.execute(f"UPDATE classes SET {key} = ? WHERE id = ?", (new_v, cid))
                    log_fn(conn, actor, "EDITION_SECURISEE", f"Classe {row['nom']} : {key} {row[key]} → {new_v} FCFA")
                    nb += 1
    for cm in body.get("coefficients", []) or []:
        cm_id = int(cm["cm_id"])
        coef = cm.get("coefficient")
        if coef in (None, ""):
            continue
        coef = int(coef)
        if coef < 1 or coef > 10:
            raise ValueError("Un coefficient doit être compris entre 1 et 10.")
        row = conn.execute(
            """SELECT cm.coefficient, c.nom AS classe_nom, m.nom AS matiere_nom FROM classe_matieres cm
               JOIN classes c ON c.id = cm.classe_id JOIN matieres m ON m.id = cm.matiere_id WHERE cm.id = ?""",
            (cm_id,),
        ).fetchone()
        if row and int(row["coefficient"]) != coef:
            require_editable(conn, "coefficients")
            conn.execute("UPDATE classe_matieres SET coefficient = ? WHERE id = ?", (coef, cm_id))
            log_fn(conn, actor, "EDITION_SECURISEE", f"Coefficient {row['matiere_nom']} en {row['classe_nom']} : {row['coefficient']} → {coef}")
            nb += 1
    return nb


def get_structure_snapshot(conn):
    classes = [dict(r) for r in conn.execute(
        "SELECT id, nom, niveau, serie, frais_scolarite, frais_ape, ordre FROM classes ORDER BY ordre, id").fetchall()]
    cms = [dict(r) for r in conn.execute(
        """SELECT cm.id AS cm_id, cm.classe_id, cm.matiere_id, cm.coefficient, m.nom AS matiere_nom, m.code AS matiere_code, m.ordre
           FROM classe_matieres cm JOIN matieres m ON m.id = cm.matiere_id ORDER BY m.ordre, m.id""").fetchall()]
    matieres = [dict(r) for r in conn.execute("SELECT id, nom, code FROM matieres ORDER BY ordre, id").fetchall()]
    return {"classes": classes, "classe_matieres": cms, "matieres": matieres}


# =====================================================================================
# 4. AFFECTATIONS DES CLASSES (création + réaffectation en cours d'année)
# =====================================================================================
def apply_teacher_assignments(conn, ens_id, affectations, actor):
    """Remplace la répartition d'un professeur et journalise les ajouts / retraits (historique de réaffectation)."""
    ens_id = int(ens_id)
    before = {(r["classe_id"], r["matiere_id"]) for r in conn.execute(
        "SELECT classe_id, matiere_id FROM classe_matieres WHERE enseignant_id = ?", (ens_id,)).fetchall()}
    conn.execute("UPDATE classe_matieres SET enseignant_id = NULL WHERE enseignant_id = ?", (ens_id,))
    after = set()
    total_vh = 0
    for item in affectations or []:
        cid = int(item["classe_id"])
        mid = int(item["matiere_id"])
        vh = int(item.get("volume_horaire", 3) or 3)
        total_vh += vh
        after.add((cid, mid))
        ex = conn.execute("SELECT id FROM classe_matieres WHERE classe_id = ? AND matiere_id = ?", (cid, mid)).fetchone()
        if ex:
            conn.execute("UPDATE classe_matieres SET enseignant_id = ?, volume_horaire = ? WHERE id = ?", (ens_id, vh, ex["id"]))
        else:
            # Coefficient de référence : celui de la même matière dans une classe du même niveau, sinon 2
            coef_row = conn.execute(
                """SELECT cm.coefficient FROM classe_matieres cm JOIN classes c ON c.id = cm.classe_id
                   WHERE cm.matiere_id = ? AND c.niveau = (SELECT niveau FROM classes WHERE id = ?) LIMIT 1""",
                (mid, cid),
            ).fetchone()
            coef = int(item.get("coefficient") or (coef_row["coefficient"] if coef_row else 2))
            conn.execute(
                "INSERT INTO classe_matieres (classe_id, matiere_id, coefficient, enseignant_id, volume_horaire) VALUES (?, ?, ?, ?, ?)",
                (cid, mid, coef, ens_id, vh),
            )
    now = _now_s()
    for (cid, mid) in sorted(after - before):
        conn.execute("INSERT INTO historique_affectations (enseignant_id, classe_id, matiere_id, action, horodatage, auteur) VALUES (?, ?, ?, 'AJOUT', ?, ?)",
                     (ens_id, cid, mid, now, actor))
    for (cid, mid) in sorted(before - after):
        conn.execute("INSERT INTO historique_affectations (enseignant_id, classe_id, matiere_id, action, horodatage, auteur) VALUES (?, ?, ?, 'RETRAIT', ?, ?)",
                     (ens_id, cid, mid, now, actor))
    return {"nb_affectations": len(after), "total_vh": total_vh, "ajouts": len(after - before), "retraits": len(before - after)}


def list_assignment_history(conn, ens_id=0, limit=100):
    sql = """SELECT h.*, c.nom AS classe_nom, m.nom AS matiere_nom, e.nom_complet AS enseignant_nom
             FROM historique_affectations h
             LEFT JOIN classes c ON c.id = h.classe_id
             LEFT JOIN matieres m ON m.id = h.matiere_id
             LEFT JOIN enseignants e ON e.id = h.enseignant_id"""
    args = []
    if ens_id:
        sql += " WHERE h.enseignant_id = ?"
        args.append(int(ens_id))
    sql += " ORDER BY h.id DESC LIMIT ?"
    args.append(int(limit))
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


# =====================================================================================
# 5. CRÉNEAUX HORAIRES
# =====================================================================================
_TIME_RE = re.compile(r"(\d{1,2})\s*[hH:]\s*(\d{2})?")


def parse_time_minutes(txt):
    m = _TIME_RE.search(str(txt or ""))
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2) or 0)


def parse_slot_range(label):
    """'07h00 - 08h55' → (420, 535) ; None si illisible."""
    parts = re.split(r"\s*[-–—à]\s*", str(label or "").strip(), maxsplit=1)
    if len(parts) != 2:
        return None
    a, b = parse_time_minutes(parts[0]), parse_time_minutes(parts[1])
    if a is None or b is None or b <= a:
        return None
    return (a, b)


def ranges_overlap(r1, r2):
    return r1[0] < r2[1] and r2[0] < r1[1]


def get_creneaux(conn):
    raw = _params(conn).get("creneaux_horaires") or ""
    try:
        data = json.loads(raw)
        if isinstance(data, list) and data:
            return data
    except Exception:
        pass
    return DEFAULT_CRENEAUX


def validate_creneaux(lst):
    if not isinstance(lst, list) or not lst:
        raise ValueError("La liste des créneaux est vide.")
    prev_end = -1
    out = []
    for s in lst:
        a, b = parse_time_minutes(s.get("debut")), parse_time_minutes(s.get("fin"))
        if a is None or b is None or b <= a:
            raise ValueError(f"Créneau invalide : {s.get('debut')} - {s.get('fin')}")
        if a < prev_end:
            raise ValueError(f"Les créneaux se chevauchent autour de {s.get('debut')}.")
        prev_end = b
        out.append(s)
    ordre = 0
    for s in out:
        if s.get("type") == "pause":
            s["ordre"] = 0
        else:
            ordre += 1
            s["ordre"] = ordre
    return out


def find_edt_conflict(conn, jour, creneau, ens_id, classe_id, salle="", exclude_id=0):
    """
    Détection de chevauchement réel (et non plus seulement d'égalité stricte des libellés) :
    même professeur, même classe, OU même salle déjà occupée par un autre prof/une autre classe.
    Le dict retourné porte "type_conflit" ("horaire" pour prof/classe, "salle" pour une salle
    partagée) afin que l'appelant puisse formuler un message précis.
    """
    rng = parse_slot_range(creneau)
    salle_norm = str(salle or "").strip()
    rows = conn.execute(
        """SELECT edt.id, edt.creneau, edt.salle, edt.enseignant_id, edt.classe_id,
                  e.nom_complet, c.nom AS classe_nom
           FROM emplois_du_temps edt
           JOIN enseignants e ON e.id = edt.enseignant_id
           JOIN classes c ON c.id = edt.classe_id
           WHERE edt.jour = ? AND edt.id != ?
             AND (edt.enseignant_id = ? OR edt.classe_id = ?
                  OR (? != '' AND edt.salle != '' AND LOWER(edt.salle) = LOWER(?)))""",
        (jour, int(exclude_id or 0), int(ens_id), int(classe_id), salle_norm, salle_norm),
    ).fetchall()
    for r in rows:
        overlap = r["creneau"] == creneau
        if not overlap:
            r2 = parse_slot_range(r["creneau"])
            overlap = bool(rng and r2 and ranges_overlap(rng, r2))
        if not overlap:
            continue
        d = dict(r)
        same_prof = int(r["enseignant_id"]) == int(ens_id)
        same_classe = int(r["classe_id"]) == int(classe_id)
        same_salle = bool(salle_norm) and bool(r["salle"]) and r["salle"].strip().lower() == salle_norm.lower()
        d["type_conflit"] = "salle" if (same_salle and not same_prof and not same_classe) else "horaire"
        return d
    return None


# =====================================================================================
# 6. SUIVI DES ENSEIGNANTS & FICHE B
# =====================================================================================
SUIVI_TYPES = {
    "ABSENCE": "Absence",
    "RETARD": "Retard",
    "CAHIER_TEXTES": "Contrôle du cahier de textes",
    "OBSERVATION": "Observation / visite de classe",
}


def add_followup_event(conn, body, actor):
    ens_id = int(body.get("enseignant_id") or 0)
    if not conn.execute("SELECT id FROM enseignants WHERE id = ?", (ens_id,)).fetchone():
        raise ValueError("Enseignant introuvable.")
    t = str(body.get("type_evenement") or "").upper()
    if t not in SUIVI_TYPES:
        raise ValueError("Type d'événement de suivi inconnu.")
    d = str(body.get("date_jour") or date.today().isoformat())[:10]
    try:
        datetime.strptime(d, "%Y-%m-%d")
    except Exception:
        raise ValueError("Date invalide (AAAA-MM-JJ).")
    heures = float(body.get("heures") or 0)
    minutes = int(body.get("minutes_retard") or 0)
    sp = int(body.get("seances_prevues") or 0)
    sr = int(body.get("seances_renseignees") or 0)
    if heures < 0 or heures > 60 or minutes < 0 or minutes > 600 or sp < 0 or sr < 0:
        raise ValueError("Valeurs hors bornes.")
    if t == "ABSENCE" and heures <= 0:
        raise ValueError("Indiquez le nombre d'heures de cours manquées.")
    if t == "RETARD" and minutes <= 0:
        raise ValueError("Indiquez la durée du retard en minutes.")
    if t == "CAHIER_TEXTES":
        if sp <= 0:
            raise ValueError("Indiquez le nombre de séances prévues à la date du contrôle.")
        if sr > sp:
            raise ValueError("Les séances renseignées ne peuvent pas dépasser les séances prévues.")
    motif = _clean_label(body.get("motif", ""))
    obs = str(body.get("observation", "") or "").strip()[:600]
    cur = conn.execute(
        """INSERT INTO suivi_enseignants (enseignant_id, annee_scolaire, date_jour, type_evenement, heures, minutes_retard,
               seances_prevues, seances_renseignees, justifiee, motif, observation, saisi_par, cree_le)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (ens_id, _annee(conn), d, t, heures, minutes, sp, sr, 1 if body.get("justifiee") else 0, motif, obs, actor, _now_s()),
    )
    if motif:
        remember_label(conn, "motif_absence_prof", motif)
    if obs and t == "OBSERVATION":
        remember_label(conn, "observation_suivi", obs)
    return cur.lastrowid


def list_followup_events(conn, ens_id, annee=None):
    return [dict(r) for r in conn.execute(
        "SELECT * FROM suivi_enseignants WHERE enseignant_id = ? AND annee_scolaire = ? ORDER BY date_jour DESC, id DESC",
        (int(ens_id), annee or _annee(conn)),
    ).fetchall()]


def _weeks_elapsed(conn, annee):
    p = _params(conn)
    try:
        if str(p.get("semaines_effectives") or "").strip():
            return max(0.0, min(40.0, float(p["semaines_effectives"])))
    except Exception:
        pass
    try:
        start = datetime.strptime(str(p.get("date_rentree") or "").strip(), "%Y-%m-%d").date()
    except Exception:
        start = date(int(annee[:4]), 10, 1)
    end = min(date.today(), date(int(annee[:4]) + 1, 6, 30))
    if end <= start:
        return 0.0
    return round(min(32.0, (end - start).days / 7.0), 1)


def bareme_realisation_attentes(taux):
    """Barème officiel Fiche B : taux arrondi à 2 décimales ; 0–10,99 % → 1 … 81–90,99 % → 9 ; ≥ 91 % → 10."""
    if taux is None:
        return None
    t = round(float(taux) + 1e-9, 2)
    if t >= 91:
        return 10
    if t < 11:
        return 1
    return int((t - 1) // 10) + 1


def _suggest_binary(taux):
    if taux is None:
        return None
    if taux >= 95:
        return 1
    if taux >= 85:
        return 0.5
    return 0


def compute_teacher_followup(conn, annee=None):
    annee = annee or _annee(conn)
    semaines = _weeks_elapsed(conn, annee)
    out = []
    for e in conn.execute("SELECT id, matricule, nom_complet, specialite, statut FROM enseignants WHERE actif = 1 ORDER BY nom_complet COLLATE NOCASE").fetchall():
        eid = e["id"]
        vh = conn.execute("SELECT COALESCE(SUM(volume_horaire), 0) FROM classe_matieres WHERE enseignant_id = ?", (eid,)).fetchone()[0] or 0
        ag = conn.execute(
            """SELECT
                 COALESCE(SUM(CASE WHEN type_evenement='ABSENCE' THEN heures END), 0) AS h_abs,
                 COALESCE(SUM(CASE WHEN type_evenement='ABSENCE' AND justifiee=1 THEN heures END), 0) AS h_abs_j,
                 COALESCE(SUM(CASE WHEN type_evenement='ABSENCE' THEN 1 END), 0) AS nb_abs,
                 COALESCE(SUM(CASE WHEN type_evenement='RETARD' THEN 1 END), 0) AS nb_ret,
                 COALESCE(SUM(CASE WHEN type_evenement='RETARD' THEN minutes_retard END), 0) AS min_ret,
                 COALESCE(SUM(CASE WHEN type_evenement='CAHIER_TEXTES' THEN seances_prevues END), 0) AS ct_prev,
                 COALESCE(SUM(CASE WHEN type_evenement='CAHIER_TEXTES' THEN seances_renseignees END), 0) AS ct_ren,
                 COALESCE(SUM(CASE WHEN type_evenement='CAHIER_TEXTES' THEN 1 END), 0) AS nb_ct
               FROM suivi_enseignants WHERE enseignant_id = ? AND annee_scolaire = ?""",
            (eid, annee),
        ).fetchone()
        heures_dues = round_school(vh * semaines, 1)
        h_abs = float(ag["h_abs"] or 0)
        taux_ass = round_school(max(0.0, 100.0 * (1 - h_abs / heures_dues)), 2) if heures_dues > 0 else None
        taux_ponc = round_school(max(0.0, 100.0 * (1 - (ag["nb_ret"] or 0) / heures_dues)), 2) if heures_dues > 0 else None
        taux_ct = round_school(100.0 * ag["ct_ren"] / ag["ct_prev"], 2) if ag["ct_prev"] else None
        motifs = [r[0] for r in conn.execute(
            "SELECT motif || CASE WHEN justifiee=1 THEN ' (J)' ELSE ' (NJ)' END FROM suivi_enseignants WHERE enseignant_id=? AND annee_scolaire=? AND type_evenement='ABSENCE' AND motif != '' ORDER BY date_jour DESC LIMIT 5",
            (eid, annee)).fetchall()]
        out.append({
            "enseignant_id": eid, "matricule": e["matricule"], "nom_complet": e["nom_complet"],
            "specialite": e["specialite"], "statut": e["statut"],
            "volume_hebdo": vh, "semaines_ecoulees": semaines, "heures_dues": heures_dues,
            "heures_absence": h_abs, "heures_absence_justifiees": float(ag["h_abs_j"] or 0),
            "nb_absences": ag["nb_abs"], "nb_retards": ag["nb_ret"], "minutes_retard": ag["min_ret"],
            "cahier_seances_prevues": ag["ct_prev"], "cahier_seances_renseignees": ag["ct_ren"], "nb_controles_cahier": ag["nb_ct"],
            "taux_assiduite": taux_ass, "taux_ponctualite": taux_ponc, "taux_cahier_textes": taux_ct,
            "derniers_motifs": motifs,
            "suggestions_fiche_b": {
                "realisation_attentes": bareme_realisation_attentes(taux_ct),
                "ponctualite": _suggest_binary(taux_ponc),
                "assiduite": _suggest_binary(taux_ass),
            },
        })
    return {"annee_scolaire": annee, "semaines_ecoulees": semaines, "enseignants": out,
            "methode": "Heures dues = volume horaire hebdomadaire × semaines écoulées depuis la rentrée ; "
                       "Assiduité = 1 − heures d'absence / heures dues ; Ponctualité = 1 − retards / séances dues ; "
                       "Cahier de textes = séances renseignées / séances prévues (contrôles du Censeur)."}


def get_teacher_dossier(conn, ens_id):
    e = conn.execute(
        """SELECT e.*, m1.nom AS matiere_1_nom FROM enseignants e LEFT JOIN matieres m1 ON m1.id = e.matiere_id_1 WHERE e.id = ?""",
        (int(ens_id),),
    ).fetchone()
    if not e:
        return None
    d = conn.execute("SELECT * FROM enseignants_dossier_admin WHERE enseignant_id = ?", (int(ens_id),)).fetchone()
    dossier = dict(d) if d else {"enseignant_id": int(ens_id)}
    for k in ("emploi", "option_discipline", "categorie", "echelle", "classe_grade", "echelon", "note_service_numero",
              "note_service_date", "date_prise_service", "date_cessation", "note_cessation_numero", "note_cessation_date",
              "nouvelle_affectation"):
        dossier.setdefault(k, "")
    dossier.setdefault("loge", 0)
    if not dossier["option_discipline"]:
        dossier["option_discipline_suggeree"] = re.sub(r"\s*\(.*?\)\s*", "", e["matiere_1_nom"] or "").strip()
    return {"agent": dict(e), "dossier": dossier}


DOSSIER_FIELDS = ("emploi", "option_discipline", "categorie", "echelle", "classe_grade", "echelon", "note_service_numero",
                  "note_service_date", "date_prise_service", "date_cessation", "note_cessation_numero", "note_cessation_date",
                  "nouvelle_affectation")


def save_teacher_dossier(conn, body):
    ens_id = int(body.get("enseignant_id") or 0)
    if not conn.execute("SELECT id FROM enseignants WHERE id = ?", (ens_id,)).fetchone():
        raise ValueError("Enseignant introuvable.")
    vals = {k: str(body.get(k, "") or "").strip()[:200] for k in DOSSIER_FIELDS}
    for k in ("note_service_date", "date_prise_service", "date_cessation", "note_cessation_date"):
        if vals[k]:
            try:
                datetime.strptime(vals[k], "%Y-%m-%d")
            except Exception:
                raise ValueError(f"Date invalide pour {k} (AAAA-MM-JJ).")
    loge = 1 if body.get("loge") in (1, "1", True, "true") else 0
    cols = ", ".join(DOSSIER_FIELDS)
    qs = ", ".join("?" for _ in DOSSIER_FIELDS)
    upd = ", ".join(f"{k}=excluded.{k}" for k in DOSSIER_FIELDS)
    conn.execute(
        f"""INSERT INTO enseignants_dossier_admin (enseignant_id, {cols}, loge, updated_at) VALUES (?, {qs}, ?, ?)
            ON CONFLICT(enseignant_id) DO UPDATE SET {upd}, loge=excluded.loge, updated_at=excluded.updated_at""",
        (ens_id, *[vals[k] for k in DOSSIER_FIELDS], loge, _now_s()),
    )
    # Le matricule officiel peut être corrigé ici (ex. « 412871 Y » au lieu de « ENS-001 »)
    mat = str(body.get("matricule", "") or "").strip()
    if mat:
        dup = conn.execute("SELECT id FROM enseignants WHERE matricule = ? AND id != ?", (mat, ens_id)).fetchone()
        if dup:
            raise ValueError("Ce matricule est déjà attribué à un autre agent.")
        conn.execute("UPDATE enseignants SET matricule = ? WHERE id = ?", (mat, ens_id))
    if body.get("sexe") in ("M", "F"):
        conn.execute("UPDATE enseignants SET sexe = ? WHERE id = ?", (body["sexe"], ens_id))
    return get_teacher_dossier(conn, ens_id)


# ---------------------------------- Mise en forme commune ----------------------------------
MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def date_fr_longue(iso):
    try:
        d = datetime.strptime(str(iso)[:10], "%Y-%m-%d")
        return f"{d.day:02d} {MOIS_FR[d.month - 1]} {d.year}"
    except Exception:
        return ""


def date_fr_courte(iso):
    try:
        return datetime.strptime(str(iso)[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except Exception:
        return ""


DEVISE_BF = "La Patrie ou la Mort, Nous Vaincrons"
_LEGACY_DEVISES = {
    "la patrie ou la mort, nous vaincrons !", "la patrie ou la mort, nous vaincrons", "la patrie ou la mort nous vaincrons",
    "unité - progrès - justice", "unité – progrès – justice", "unite - progres - justice",
}


def fix_legacy_official_values(conn):
    """Corrige une seule fois les valeurs officielles erronées héritées (devise nationale, ampliations)."""
    row = conn.execute("SELECT valeur FROM parametres WHERE cle = 'devise_pays'").fetchone()
    if row is None or str(row[0] or "").strip().lower() in _LEGACY_DEVISES:
        conn.execute("INSERT OR REPLACE INTO parametres (cle, valeur) VALUES ('devise_pays', ?)", (DEVISE_BF,))
    for k, old, new in (("ampliation_prefecture", "Préfecture de Diabo", "Préfecture"), ("ampliation_dpesfpt", "DPESFPT-Gourma", "DPESFPT")):
        conn.execute("UPDATE parametres SET valeur = ? WHERE cle = ? AND valeur = ?", (new, k, old))
    conn.execute("UPDATE parametres SET valeur = ? WHERE cle = 'entete_actes' AND TRIM(COALESCE(valeur, '')) = ''", (DEFAULT_ENTETE_ACTES,))
    conn.execute("UPDATE parametres SET valeur = 'MESFPT' WHERE cle = 'ministere_institution_agent' AND valeur = ?",
                 ("Ministère de l'Enseignement Secondaire et de la Formation Professionnelle et Technique (MESFPT)",))


def _fmt_note(v):
    if v is None or v == "":
        return ""
    try:
        f = float(v)
        return str(int(f)) if f == int(f) else (f"{f:.2f}".rstrip("0").rstrip(".")).replace(".", ",")
    except Exception:
        return esc(v)


def _ed(key, value="", ph="", style="", block=False):
    """Zone éditable dans l'aperçu : la valeur pré-remplie, ou le pointillé d'origine du modèle si la case est vide.
    Le pointillé (data-ph) s'imprime tel quel ; il disparaît dès que l'on tape dans la case."""
    tag = "div" if block else "span"
    v = "" if value is None else str(value)
    return (f'<{tag} class="pp-edit{" pp-edit-block" if block else ""}" contenteditable="true" spellcheck="false" '
            f'data-f="{esc(key)}" data-ph="{esc(ph)}" style="{style}">{esc(v)}</{tag}>')


EDITABLE_CSS = """
<style>
  .pp-edit{outline:none;}
  .pp-edit:empty::before{content:attr(data-ph);}
  .pp-edit-block{white-space:pre-wrap;}
  .pp-edit-block:empty::before{white-space:pre;display:block;overflow:hidden;}
  @media screen{
    .pp-edit[contenteditable="true"]{background:rgba(37,99,235,.07);box-shadow:inset 0 -1px 0 rgba(37,99,235,.45);cursor:text;min-width:14px;}
    .pp-edit[contenteditable="true"]:focus{background:rgba(250,204,21,.25);}
  }
  @media print{ .pp-edit{background:none !important;box-shadow:none !important;} }
</style>"""


# -------------------------------------------------------------------------------------
# FICHE B — reproduction fidèle du modèle officiel (Ministère de la Fonction publique)
# -------------------------------------------------------------------------------------
FICHE_B_CRITERES = [
    ("competence", "Compétence professionnelle", 12, [
        ("realisation_attentes", "Réalisation des attentes", 10),
        ("sens_organisation", "Sens de l’organisation", 1),
        ("esprit_initiative", "Esprit d’initiative", 1),
    ]),
    ("conscience", "Conscience professionnelle", 4, [
        ("ponctualite", "Ponctualité", 1),
        ("assiduite", "Assiduité", 1),
        ("ethique", "Ethique professionnelle", 2),
    ]),
    ("service_public", "Sens du service public", 4, [
        ("esprit_sacrifice", "Esprit de sacrifice", 1),
        ("respect_bien_public", "Respect du bien public", 2),
        ("respect_hierarchie", "Respect de la hiérarchie", 1),
    ]),
]
_FICHE_B_MAX = {k: mx for _, _, _, subs in FICHE_B_CRITERES for k, _, mx in subs}

# Toutes les cases à renseigner de la fiche (hors notes) — chacune est éditable dans le logiciel
FICHE_B_CHAMPS = (
    "annee",
    "ag_ministere", "ag_unite", "ag_nom", "ag_matricule", "ag_emploi", "ag_categorie", "ag_echelle", "ag_classe", "ag_echelon",
    "sup_nom", "sup_matricule", "sup_fonction", "sup_emploi", "sup_categorie", "sup_echelle", "sup_classe", "sup_echelon",
    "observations", "contraintes", "divergences", "fait_a", "fait_le",
    "tot_competence", "tot_conscience", "tot_service_public", "note_globale",
    "propositions", "a_lieu", "a_le",
)
_LEGACY_FICHE_KEYS = {"lieu": "fait_a", "annee_reference": "annee"}


def normalize_fiche_b_saisie(saisie):
    saisie = saisie or {}
    notes = {}
    src_notes = saisie.get("notes") or {}
    for k, mx in _FICHE_B_MAX.items():
        if k not in src_notes:
            continue
        v = src_notes.get(k)
        if v in (None, ""):
            notes[k] = ""
            continue
        try:
            f = float(str(v).replace(",", ".").strip())
        except ValueError:
            raise ValueError(f"Note invalide pour « {k} » : {v}")
        if f < 0 or f > mx:
            raise ValueError(f"Note hors barème pour « {k} » (maximum {mx}).")
        notes[k] = f
    champs = {}
    src = dict(saisie.get("champs") or {})
    for old, new in _LEGACY_FICHE_KEYS.items():          # compatibilité des saisies v7.5 initiales
        if old in saisie and new not in src:
            src[new] = saisie[old]
    for k in ("observations", "contraintes", "divergences", "propositions"):
        if k in saisie and k not in src:
            src[k] = saisie[k]
    if saisie.get("date_entretien") and "fait_le" not in src:
        src["fait_le"] = date_fr_longue(saisie["date_entretien"]) or saisie["date_entretien"]
    for k in FICHE_B_CHAMPS:
        if k in src:
            champs[k] = str(src.get(k) or "").replace("\r", "").strip()[:3000]
    return {"notes": notes, "champs": champs}


def _merge_fiche(base, upd):
    base = normalize_fiche_b_saisie(base or {})
    upd = normalize_fiche_b_saisie(upd or {})
    return {"notes": {**base["notes"], **upd["notes"]}, "champs": {**base["champs"], **upd["champs"]}}


def save_fiche_b(conn, ens_id, annee, saisie, actor):
    merged = _merge_fiche(load_fiche_b(conn, ens_id, annee), saisie)
    conn.execute(
        """INSERT INTO evaluations_annuelles (enseignant_id, annee_scolaire, saisie_json, maj_par, maj_le) VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(enseignant_id, annee_scolaire) DO UPDATE SET saisie_json=excluded.saisie_json, maj_par=excluded.maj_par, maj_le=excluded.maj_le""",
        (int(ens_id), annee, json.dumps(merged, ensure_ascii=False), actor, _now_s()),
    )
    return merged


def load_fiche_b(conn, ens_id, annee):
    row = conn.execute("SELECT saisie_json FROM evaluations_annuelles WHERE enseignant_id = ? AND annee_scolaire = ?", (int(ens_id), annee)).fetchone()
    if not row:
        return None
    try:
        return normalize_fiche_b_saisie(json.loads(row[0]))
    except Exception:
        return None


def fiche_b_prefill(conn, ens_id, annee):
    """Valeurs pré-remplies depuis le dossier de l'agent et les paramètres (toutes modifiables)."""
    info = get_teacher_dossier(conn, ens_id)
    if not info:
        raise ValueError("Enseignant introuvable.")
    p = _params(conn)
    ag, ds = info["agent"], info["dossier"]
    titre = re.sub(r"^(Le|La)\s+", "", (p.get("chef_etablissement_titre") or "Le Directeur").strip())
    etab = p.get("nom_etablissement_courant") or "CEG de Diabo"
    m = re.search(r"(\d{4})\s*$", str(annee or ""))
    return {
        "annee": m.group(1) if m else "",
        "ag_ministere": p.get("ministere_institution_agent") or "",
        "ag_unite": etab,
        "ag_nom": ag.get("nom_complet") or "",
        "ag_matricule": ag.get("matricule") or "",
        "ag_emploi": ds.get("emploi") or "",
        "ag_categorie": ds.get("categorie") or "",
        "ag_echelle": ds.get("echelle") or "",
        "ag_classe": ds.get("classe_grade") or "",
        "ag_echelon": ds.get("echelon") or "",
        "sup_nom": p.get("chef_etablissement_nom") or "",
        "sup_matricule": p.get("chef_etablissement_matricule") or "",
        "sup_fonction": f"{titre} du {etab}",
        "sup_emploi": p.get("chef_etablissement_emploi") or "",
        "sup_categorie": p.get("chef_etablissement_categorie") or "",
        "sup_echelle": p.get("chef_etablissement_echelle") or "",
        "sup_classe": p.get("chef_etablissement_classe") or "",
        "sup_echelon": p.get("chef_etablissement_echelon") or "",
        "fait_a": p.get("ville") or "",
        "a_lieu": p.get("ville") or "",
    }


def build_fiche_b_html(conn, ens_id, annee=None, saisie=None):
    annee = annee or _annee(conn)
    pre = fiche_b_prefill(conn, ens_id, annee)
    s = _merge_fiche(load_fiche_b(conn, ens_id, annee), saisie) if saisie is not None else (load_fiche_b(conn, ens_id, annee) or {"notes": {}, "champs": {}})
    notes, ch = s["notes"], s["champs"]

    def val(k):
        return ch[k] if k in ch else pre.get(k, "")

    def total(cid):
        subs = next(x[3] for x in FICHE_B_CRITERES if x[0] == cid)
        vals = [notes.get(k, "") for k, _, _ in subs]
        if any(v in ("", None) for v in vals):
            return None
        return sum(float(v) for v in vals)

    tots = {cid: total(cid) for cid, _, _, _ in FICHE_B_CRITERES}
    tot_txt = {cid: (_fmt_note(t) if t is not None else val(f"tot_{cid}")) for cid, t in tots.items()}
    ng = round_school(sum(tots.values()) / 2.0, 2) if all(t is not None for t in tots.values()) else None
    ng_txt = _fmt_note(ng) if ng is not None else val("note_globale")

    # Polices du modèle : Century (texte) et Arial gras (numéros, en-têtes)
    CEN = "font-family:Century,'Century Schoolbook','TeX Gyre Schola','New Century Schoolbook',Georgia,serif;"
    ARI = "font-family:Arial,Helvetica,sans-serif;"
    TNR = "font-family:'Times New Roman',Times,serif;"
    u = "text-decoration:underline;"
    thin = "0.75pt solid #000"
    thick = "2.25pt solid #000"
    sheet = f"background:#fff;color:#000;{CEN}font-size:12pt;line-height:1.2;width:190mm;min-height:268mm;margin:0 auto;padding:6mm 8mm;box-sizing:border-box;display:flex;flex-direction:column;"
    page = '@page{size:A4;margin:8mm 10mm;}'

    def dots(n):
        return "…" * n

    def cell_lbl(lbl, key, attrs="", align_bottom=False, height=""):
        va = "bottom" if align_bottom else "top"
        h = f"height:{height};" if height else ""
        return (f'<td {attrs} style="border:{thin};padding:0 4pt;vertical-align:{va};line-height:1.15;{h}">{lbl}'
                f'{_ed(key, val(key), "", "min-width:30pt;display:inline-block;")}</td>')

    def sec_title(num, txt, size="12pt", num_size="12pt", sup=""):
        return (f'<div style="margin:3pt 0 2pt 0;padding-left:5pt;"><span style="{ARI}font-weight:bold;font-size:{num_size};display:inline-block;width:18pt;">{num}</span>'
                f'<span style="{CEN}font-size:{size};{u}">{txt}{sup}</span></div>')

    # ---------- PAGE 1 ----------
    header = f"""
      <table style="width:100%;border-collapse:collapse;{ARI}font-weight:bold;font-size:11pt;line-height:1.15;">
        <tr><td style="text-align:center;width:58%;">MINISTERE DE LA FONCTION PUBLIQUE<br>DU TRAVAIL ET DE LA SECURITE SOCIALE</td>
            <td style="text-align:center;">BURKINA FASO<br>{esc(DEVISE_BF)}</td></tr>
      </table>
      <div style="border:{thin};background:#e7e6e6;text-align:center;{ARI}font-weight:bold;margin-top:1pt;padding:1pt 0 2pt;">
        <div style="font-size:12pt;">Fiche d’évaluation et de notation des agents&nbsp;&nbsp; de la fonction publique</div>
        <div style="font-size:20pt;{u}line-height:1.1;">FICHE B</div>
        <div style="font-size:12pt;">(Agents non investis du pouvoir de notation)</div>
      </div>
      <div style="padding-left:61%;margin-top:3pt;"><span style="{u}">Année </span>: {_ed("annee", val("annee"), "2…….")}</div>"""

    ident_agent = f"""
      {sec_title("1.", "Identification de l’agent à noter")}
      <table style="width:100%;border-collapse:collapse;table-layout:fixed;">
        <colgroup><col style="width:24.6%"><col style="width:20.3%"><col style="width:4%"><col style="width:24.4%"><col style="width:26.7%"></colgroup>
        <tr>{cell_lbl("Ministère/ Institution : ", "ag_ministere", 'colspan="3"')}{cell_lbl("Unité administrative : ", "ag_unite", 'colspan="2"')}</tr>
        <tr>{cell_lbl("Nom et prénom (s) : ", "ag_nom", 'colspan="5"')}</tr>
        <tr>{cell_lbl("Matricule : ", "ag_matricule", 'colspan="2"')}{cell_lbl("Emploi : ", "ag_emploi", 'colspan="3"')}</tr>
        <tr>{cell_lbl("Catégorie : ", "ag_categorie", "", False, "30pt")}{cell_lbl("Echelle : ", "ag_echelle")}{cell_lbl("Classe : ", "ag_classe", 'colspan="2"')}{cell_lbl("Echelon : ", "ag_echelon")}</tr>
      </table>"""

    ident_sup = f"""
      {sec_title("2.", "Identification du supérieur hiérarchique immédiat")}
      <table style="width:100%;border-collapse:collapse;table-layout:fixed;">
        <colgroup><col style="width:25.5%"><col style="width:17.9%"><col style="width:18.1%"><col style="width:18.1%"><col style="width:20.4%"></colgroup>
        <tr>{cell_lbl("Nom et prénom (s) : ", "sup_nom", 'colspan="5"', True, "30pt")}</tr>
        <tr>{cell_lbl("Matricule : ", "sup_matricule", "", True, "30pt")}{cell_lbl("Fonction : ", "sup_fonction", 'colspan="4"', True)}</tr>
        <tr>{cell_lbl("Emploi : ", "sup_emploi", "", False, "30pt")}{cell_lbl(" Catégorie : ", "sup_categorie")}{cell_lbl("Echelle : ", "sup_echelle")}{cell_lbl("Classe : ", "sup_classe")}{cell_lbl("Echelon : ", "sup_echelon")}</tr>
      </table>"""

    # Grille d'évaluation (section 3) — barème strictement identique au modèle
    g = "font-size:7.9pt;"
    td = f"border:{thin};padding:1pt 4pt;{g}height:13pt;vertical-align:top;"
    bareme = [("Taux compris entre 0 et 10,99%", "1"), ("Taux compris entre 11 et 20,99%", "2"), ("Taux compris entre 21et 30,99%", "3"),
              ("Taux compris entre 31 et40,99%", "4"), ("Taux compris entre 41 et 50,99%", "5"), ("Taux compris entre 51 et 60,99%", "6"),
              ("Taux compris entre 61 et 70,99%", "7"), ("Taux compris entre 71 et 80,99%", "8"), ("Taux compris entre 81 et 90,99%", "9"),
              ("Taux supérieur ou égal à 91%", "10")]
    rows = [f'<tr><td rowspan="13" style="border:{thin};border-left:{thick};border-bottom:{thick};{g}font-weight:bold;text-align:center;vertical-align:top;padding:1pt 3pt;">Compétence<br>professionnelle</td>'
            f'<td style="{td}font-weight:bold;height:22pt;">Réalisation des attentes<sup style="font-size:5pt;">1</sup></td><td style="{td}"></td>'
            f'<td rowspan="13" style="border:{thin};border-right:{thick};border-bottom:{thick};{g}font-weight:bold;text-align:center;vertical-align:middle;">12</td></tr>']
    for lbl, n in bareme:
        rows.append(f'<tr><td style="{td}">{lbl}</td><td style="{td}text-align:center;font-weight:bold;">{n}</td></tr>')
    rows.append(f'<tr><td style="{td}font-weight:bold;">Sens de l’organisation</td><td style="{td}text-align:center;">1</td></tr>')
    rows.append(f'<tr><td style="{td}font-weight:bold;border-bottom:{thick};">Esprit d’initiative</td><td style="{td}text-align:center;font-size:10pt;border-bottom:{thick};">1</td></tr>')
    for clabel, subs, last in (("Conscience<br>professionnelle", [("Ponctualité", "1"), ("Assiduité", "1"), ("Ethique professionnelle", "2")], False),
                               ("Sens du service public", [("Esprit de sacrifice", "1"), ("Respect du bien public", "2"), ("Respect de la hiérarchie", "1")], True)):
        for i, (sl, n) in enumerate(subs):
            bb = f"border-bottom:{thick};" if i == 2 else ""
            first = f'<td style="{td}border-left:{thick};font-weight:bold;{bb}">{clabel if i == 0 else ""}</td>'
            tot_c = (f'<td rowspan="3" style="border:{thin};border-right:{thick};border-bottom:{thick};{g}text-align:center;vertical-align:top;padding-top:2pt;">4</td>' if i == 0 else "")
            rows.append(f'<tr>{first}<td style="{td}font-weight:bold;{bb}">{sl}</td><td style="{td}text-align:center;font-size:10pt;{bb}">{n}</td>{tot_c}</tr>')
    grille = f"""
      {sec_title("3.", "Grille d’évaluation")}
      <table style="width:91.5%;border-collapse:collapse;table-layout:fixed;border:{thick};">
        <colgroup><col style="width:23%"><col style="width:31.8%"><col style="width:29.2%"><col style="width:16%"></colgroup>
        <tr><td style="border:{thin};border-bottom:{thick};text-align:center;vertical-align:top;font-size:12pt;">Critères<br>d’évaluation</td>
            <td style="border:{thin};border-bottom:{thick};text-align:center;vertical-align:top;font-size:12pt;">Sous critères</td>
            <td colspan="2" style="border:{thin};border-bottom:{thick};text-align:right;vertical-align:top;font-size:12pt;padding-right:4pt;height:34pt;">Note correspondante</td></tr>
        {"".join(rows)}
      </table>"""

    def footnotes(items):
        return (f'<div style="margin-top:auto;padding-top:6pt;{TNR}font-size:10pt;line-height:1.15;text-align:justify;">'
                f'<div style="width:150pt;border-top:0.75pt solid #000;margin-bottom:2pt;"></div>'
                + "".join(f'<div style="margin-bottom:2pt;"><sup style="font-size:6.5pt;">{n}</sup> {t}</div>' for n, t in items)
                + "</div>")

    def page_num(n):
        return f'<div style="text-align:right;font-size:12pt;margin-top:4pt;">{n}</div>'

    page1 = f"""
    <div class="official-sheet fiche-b" style="{sheet}">
      {header}{ident_agent}{ident_sup}{grille}
      {footnotes([("1", "Le taux de réalisation des attentes est arrondi à deux (o2)  chiffres après la virgule.")])}
      {page_num(1)}
    </div>"""

    # ---------- PAGE 2 ----------
    A10 = f"{ARI}font-size:10pt;"
    line_ph = dots(150)

    def lines_block(key, bold=False, n=2):
        ph = "\n".join([line_ph] * n)
        st = f"{CEN}font-size:9.1pt;line-height:11pt;min-height:{11 * n}pt;" + ("font-weight:bold;" if bold else "")
        return _ed(key, val(key), ph, st, block=True)

    sec4 = f"""
      <div style="border:{thick};border-bottom:none;padding:6pt 4pt 6pt 4pt;">
        <div style="margin:4pt 0 8pt 4pt;"><span style="{ARI}font-weight:bold;font-size:12pt;display:inline-block;width:18pt;">4.</span><span style="{u}">Procès-verbal de l’entretien d’évaluation<sup style="{ARI}font-weight:bold;font-size:7.9pt;">2</sup></span></div>
        <div style="{A10}font-weight:bold;">1°) <span style="{u}">Observations sur le niveau de performance de l’agent :</span></div>
        {lines_block("observations")}
        <div style="{A10}"><span style="{CEN}font-size:9.1pt;">2°)</span> <span style="font-weight:bold;{u}">Contraintes de réalisation ( éventuellement )<sup style="font-size:6.5pt;">3</sup></span></div>
        {lines_block("contraintes")}
        <div style="{A10}font-weight:bold;margin-top:4pt;">2°) <span style="{u}">Points de divergence (s’il y a lieu)</span> :</div>
        <div style="margin-top:3pt;">{lines_block("divergences", bold=True)}</div>
        <div style="{A10}text-align:center;margin-top:5pt;">Fait à {_ed("fait_a", val("fait_a"), "………………..……….…..")}, le {_ed("fait_le", val("fait_le"), "…………………………2………………….")}</div>
        <table style="width:100%;{A10}margin-top:16pt;"><tr>
          <td style="width:40%;padding-left:8%;vertical-align:top;">Signature de l’évalué</td>
          <td style="text-align:center;vertical-align:top;">Signature du supérieur hiérarchique<br>immédiat- évaluateur</td></tr></table>
        <div style="height:40pt;"></div>
        <div style="{A10}text-align:center;"><span style="{u}">N.B</span>. : L’agent noté dispose de deux (2) voies de recours : Le recours administratif et le recours juridictionnel</div>
      </div>"""

    t5 = "font-size:7.9pt;text-align:center;vertical-align:middle;padding:1pt 2pt;"
    hdr_sub = [("Réalisation<br>des attentes", 0), ("Sens de<br>l’organisation", 0), ("Esprit<br>d’initiative", 1),
               ("Ponctualité", 0), ("Assiduité", 0), ("Ethique<br>professionnelle", 1),
               ("Esprit de<br>sacrifice", 0), ("Respect<br>du bien<br>public", 0), ("Respect de<br>la<br>hiérarchie", 1)]
    keys = [k for _, _, _, subs in FICHE_B_CRITERES for k, _, _ in subs]

    def bR(flag):
        return f"border-right:{thick};" if flag else ""

    sub_cells = "".join(f'<td style="border:{thin};{bR(r)}{t5}height:40pt;">{t}</td>' for t, r in hdr_sub)
    note_cells = "".join(
        f'<td style="border:{thin};{bR(hdr_sub[i][1])}{t5}height:27pt;font-size:11pt;font-weight:bold;">'
        f'{_ed("note_" + k, _fmt_note(notes.get(k, "")), "", "display:inline-block;min-width:24pt;min-height:14pt;")}</td>'
        for i, k in enumerate(keys))
    diag = ('<svg viewBox="0 0 100 100" preserveAspectRatio="none" style="position:absolute;left:0;top:0;width:100%;height:100%;">'
            '<line x1="0" y1="0" x2="100" y2="100" stroke="#000" stroke-width="0.9" vector-effect="non-scaling-stroke"/></svg>')

    def tot_cell(cid, label, mx, last=False):
        return (f'<td colspan="3" style="border:{thin};border-top:{thick};{bR(not last)}{"border-right:" + thick + ";" if last else ""}font-size:7.9pt;vertical-align:top;padding:1pt 3pt;height:34pt;">'
                f'<div style="display:flex;justify-content:space-between;"><span>{label}</span><strong>/{mx}</strong></div>'
                f'<div style="text-align:center;font-size:11pt;font-weight:bold;margin-top:4pt;">{_ed("tot_" + cid, tot_txt[cid], "", "display:inline-block;min-width:30pt;min-height:14pt;")}</div></td>')

    sec5 = f"""
      <table style="width:100%;border-collapse:collapse;table-layout:fixed;border:{thick};">
        <colgroup><col style="width:13.4%"><col style="width:10.8%"><col style="width:11.4%"><col style="width:10%"><col style="width:10.2%"><col style="width:8.8%"><col style="width:12.5%"><col style="width:7.4%"><col style="width:7%"><col style="width:8.5%"></colgroup>
        <tr><td colspan="10" style="border-bottom:{thick};text-align:center;padding:5pt 0;height:16pt;">
          <span style="{ARI}font-weight:bold;font-size:9.1pt;margin-right:14pt;">5.</span><span style="font-size:12pt;{u}">Tableau d’évaluation à renseigner par le supérieur hiérarchique immédiat</span></td></tr>
        <tr><td style="border:{thin};border-right:{thick};{t5}font-size:9.1pt;font-weight:bold;height:24pt;">Critère</td>
            <td colspan="3" style="border:{thin};border-right:{thick};{t5}font-size:9.1pt;font-weight:bold;">Compétence professionnelle</td>
            <td colspan="3" style="border:{thin};border-right:{thick};{t5}font-size:9.1pt;font-weight:bold;">Conscience professionnelle</td>
            <td colspan="3" style="border:{thin};{t5}font-size:9.1pt;font-weight:bold;">Sens du service public</td></tr>
        <tr><td style="border:{thin};border-right:{thick};{t5}">Sous- critère</td>{sub_cells}</tr>
        <tr><td style="border:{thin};border-right:{thick};position:relative;height:27pt;font-size:10.1pt;padding:0;">{diag}
              <div style="position:relative;text-align:right;padding:1pt 3pt 0 0;">Note</div><div style="position:relative;padding:0 0 1pt 2pt;">Catégorie</div></td>{note_cells}</tr>
        <tr><td style="border:{thin};border-top:{thick};border-right:{thick};"></td>
            {tot_cell("competence", "Total Compétence&nbsp; professionnelle", 12)}
            {tot_cell("conscience", "Total Conscience professionnelle", 4)}
            {tot_cell("service_public", "Total Sens du service public", 4, last=True)}</tr>
      </table>"""

    after = f"""
      <div style="margin:14pt 0 0 9%;display:flex;align-items:center;">
        <span style="{ARI}font-weight:bold;font-size:12pt;display:inline-block;width:18pt;">6.</span>
        <span style="{u}">Note globale <sup style="{ARI}font-weight:bold;font-size:7.9pt;">4</sup></span><span style="{ARI}font-weight:bold;">&nbsp;:</span>
        <span style="display:inline-block;margin-left:42pt;border:0.75pt solid #000;padding:0 2pt;{ARI}font-weight:bold;font-size:12pt;">{_ed("note_globale", ng_txt, "…………")}/ 10</span>
      </div>
      <div style="margin:10pt 0 0 9%;"><span style="{ARI}font-weight:bold;font-size:12pt;display:inline-block;width:18pt;">7.</span><span style="{u}">Propositions d’amélioration ou de motivation de l’agent</span></div>
      <div style="margin-left:6%;margin-right:8%;">{_ed("propositions", val("propositions"), chr(10).join([dots(110)] * 2), CEN + "font-size:10.1pt;line-height:12pt;min-height:24pt;", block=True)}</div>
      <div style="padding-left:39%;font-size:12pt;">A {_ed("a_lieu", val("a_lieu"), "……..…………………..", "font-size:10.1pt;")}, le {_ed("a_le", val("a_le"), "…………….……. 2…....", "font-size:10.1pt;")}</div>
      <div style="padding-left:31%;margin-top:16pt;font-weight:bold;">Signature du supérieur hiérarchique immédiat-évaluateur</div>"""

    page2 = f"""
    <div class="official-sheet fiche-b" style="{sheet}">
      <div style="height:10mm;"></div>
      {sec4}{sec5}{after}
      {footnotes([
          ("2", "L’entretien d’évaluation a obligatoirement lieu avant la notation . Il porte essentiellement sur les aspects suivants : le bilan&nbsp; des résultats de l’année de référence, la vérification de la capacité de l’agent à prendre en charge les exigences du poste occupé, les besoins de formation de l’agent,&nbsp; les besoins de l’agent en équipement, l’appui-conseil du supérieur hiérarchique immédiat de l’agent, les contraintes de réalisation des attentes assignées à l’agent, les activités réalisées hors attentes initialement prévues."),
          ("3", "En cas de besoin, utiliser une feuille complète paraphée par l’évalué et&nbsp; le supérieur hiérarchique immédiat-évaluateur&nbsp; et précisant les contraintes de réalisation relevées."),
          ("4", "La note globale s’obtient en divisant par deux (02) le total des notes obtenues."),
      ])}
      {page_num(2)}
    </div>"""

    return f"{EDITABLE_CSS}<style>{page}</style>{page1}{page2}"


# -------------------------------------------------------------------------------------
# ACTES ADMINISTRATIFS — chaque acte suit son modèle (texte, gras, cadre, soulignement)
# -------------------------------------------------------------------------------------
ACTE_TYPES = {
    "ADMINISTRATIF": "CERTIFICAT ADMINISTRATIF",
    "NON_LOGEMENT": "CERTIFICAT DE NON LOGEMENT",
    "PRISE_SERVICE": "CERTIFICAT DE PRISE DE SERVICE",
    "CESSATION": "CERTIFICAT DE CESSATION DE SERVICE",
}
INDEMNITES_DEFAUT = ["Logement", "Technicité", "Astreinte", "Spécifique Harmonisée"]
DEFAULT_ENTETE_ACTES = (
    "MINISTERE DE L'ENSEIGNEMENT SECONDAIRE ET\nDE LA FORMATION PROFESSIONNELLE ET\nTECHNIQUE\n\n"
    "REGION DE L'EST\n\n"
    "DIRECTION REGIONALE DE L'ENSEIGNEMENT SECONDAIRE\nET DE LA FORMATION PROFESSIONNELLE ET TECHNIQUE\n\n"
    "DIRECTION PROVINCIALE DE L'ENSEIGNEMENT SECONDAIRE\nET DE LA FORMATION PROFESSIONNELLE ET TECHNIQUE\nDU GOURMA\n\n"
    "COLLEGE D'ENSEIGNEMENT GENERAL DE DIABO"
)
V75_DEFAULT_PARAMS["entete_actes"] = DEFAULT_ENTETE_ACTES

# Ampliations : reprises mot pour mot des modèles
AMPLIATIONS_MODELES = {
    "NON_LOGEMENT": ["-Préfecture", "-DPESFPT", "- Intéressé", "-Chrono/Archives"],
    "CESSATION": ["- Préfecture", "- DPESFPT", "- Intéressé", "- Archives/chrono"],
}
ACTE_CHAMPS = ("civ", "nom", "matricule", "emploi", "option", "ns_numero", "ns_date", "dps", "pc_date",
               "nc_numero", "nc_date", "date_cessation", "lieu_date", "chef_nom", "chef_grade", "intendant_nom", "intendant_titre")


def next_acte_number(conn, annee_civile, consume):
    row = conn.execute("SELECT dernier_numero FROM compteur_actes WHERE annee = ?", (str(annee_civile),)).fetchone()
    n = (row[0] if row else 0) + 1
    if consume:
        conn.execute(
            "INSERT INTO compteur_actes (annee, dernier_numero) VALUES (?, ?) ON CONFLICT(annee) DO UPDATE SET dernier_numero = excluded.dernier_numero",
            (str(annee_civile), n),
        )
    return n


def _entete_blocks(p):
    raw = str(p.get("entete_actes") or DEFAULT_ENTETE_ACTES).replace("\r", "")
    return [b.strip("\n") for b in re.split(r"\n\s*\n", raw) if b.strip()]


def build_acte_html(conn, type_acte, ens_id, opts=None, numero=None):
    opts = opts or {}
    if type_acte not in ACTE_TYPES:
        raise ValueError("Type d'acte inconnu.")
    info = get_teacher_dossier(conn, ens_id)
    if not info:
        raise ValueError("Enseignant introuvable.")
    p = _params(conn)
    ag, ds = info["agent"], info["dossier"]
    ov = {k: str(v).strip()[:500] for k, v in (opts.get("champs") or {}).items() if k in ACTE_CHAMPS or re.match(r"pc_date_\d+$", str(k))}
    date_doc = str(opts.get("date_document") or date.today().isoformat())[:10]
    annee_civile = date_doc[:4]
    suffixe = p.get("numero_acte_suffixe") or ""
    ville = p.get("ville") or "Diabo"
    etab = p.get("nom_etablissement_courant") or "CEG de Diabo"
    titre_chef = (p.get("chef_etablissement_titre") or "Le Directeur").strip()
    titre_sans_art = re.sub(r"^(Le|La)\s+", "", titre_chef)
    fem = ag.get("sexe") == "F"
    e = "e" if fem else ""
    civ_auto = "Madame" if fem else "Monsieur"

    def v(key, default):
        return ov[key] if key in ov else (default or "")

    def F(key, default, ph="……………………", bold=False, style=""):
        st = ("font-weight:bold;" if bold else "") + style
        return _ed(key, v(key, default), ph, st)

    nom = F("nom", ag.get("nom_complet"), bold=True)
    mat = F("matricule", ag.get("matricule"), "…………", bold=True)
    emploi = F("emploi", ds.get("emploi"), "……………………………………")
    option = F("option", ds.get("option_discipline") or ds.get("option_discipline_suggeree"), "……………………")
    ns_num = F("ns_numero", ds.get("note_service_numero"), "……………………………………", bold=True)
    ns_date = F("ns_date", date_fr_longue(ds.get("note_service_date")), "…………………")
    dps = F("dps", date_fr_longue(ds.get("date_prise_service")), "…………………", bold=True)
    chef_nom_v = v("chef_nom", p.get("chef_etablissement_nom"))
    chef_grade_v = v("chef_grade", p.get("chef_etablissement_grade"))
    script = "font-family:'Monotype Corsiva','Lucida Calligraphy','Apple Chancery',cursive;font-style:italic;"

    # ----- styles propres à chaque modèle -----
    if type_acte == "PRISE_SERVICE":
        font = "font-family:Calibri,Carlito,'Segoe UI',Arial,sans-serif;"
        sep_html = '<div style="letter-spacing:0;">…………………………………</div>'
        sep_align = "left"
    else:
        font = "font-family:Arial,'Arial Narrow',Helvetica,sans-serif;"
        sep_html = None
        sep_align = "center"

    blocks = _entete_blocks(p)
    stars = ["********", "********", "********", "************", "************"]
    left = ""
    for i, b in enumerate(blocks):
        txt = esc(b.upper()).replace("\n", "<br>")
        single = "\n" not in b
        align = "center" if (single and type_acte in ("NON_LOGEMENT", "ADMINISTRATIF") and 0 < i < len(blocks) - 1) else "left"
        left += f'<div style="text-align:{align};">{txt}</div>'
        if type_acte == "PRISE_SERVICE":
            if i < len(blocks) - 1:
                left += sep_html
        else:
            star = stars[min(i, len(stars) - 1)]
            if type_acte == "CESSATION":
                left += f'<div style="text-align:left;letter-spacing:1px;line-height:1;">{star}</div>'
            else:
                left += f'<div style="text-align:{sep_align};letter-spacing:1px;line-height:1.1;">{star}</div>'

    if numero:
        num_core = f"{annee_civile}-{numero:03d}"
    else:
        num_core = f"{annee_civile}-____"
    pending = '' if numero else ' <span class="no-print" style="color:#b45309;font-size:10px;font-style:normal;">(numéro attribué à la validation)</span>'
    if type_acte == "PRISE_SERVICE":
        numero_html = f'<div style="font-weight:bold;font-size:15px;margin-top:14px;">N<sup>o</sup> {esc(num_core)}{esc(suffixe)}{pending}</div>'
    else:
        numero_html = f'<div style="font-style:italic;font-size:12px;margin-top:4px;">N°<strong>{esc(num_core)}</strong>{esc(suffixe)}{pending}</div>'

    # Lieu et date
    if type_acte == "CESSATION":
        lieu_date_default = f"{ville}, le {date_fr_courte(date_doc)}"
    elif type_acte == "PRISE_SERVICE":
        lieu_date_default = f"Fait à {ville}, {date_fr_longue(date_doc)}"
    else:
        lieu_date_default = f"le {date_fr_longue(date_doc)}"
    if type_acte in ("NON_LOGEMENT", "ADMINISTRATIF"):
        lieu_date = f'{esc(ville)}, <span style="font-style:italic;">{_ed("lieu_date", v("lieu_date", lieu_date_default), "le ……………")}</span>'
    else:
        lieu_date = _ed("lieu_date", v("lieu_date", lieu_date_default), "……………, le ……………")

    right_top = (f'<div style="font-weight:bold;">BURKINA FASO</div>'
                 + ('' if type_acte == "PRISE_SERVICE" else '<div style="font-weight:bold;letter-spacing:1px;line-height:1;">*******</div>')
                 + f'<div style="font-size:11px;">{esc(DEVISE_BF)}</div>')
    if type_acte in ("NON_LOGEMENT", "ADMINISTRATIF"):
        right_top += f'<div style="margin-top:58px;font-size:13px;">{lieu_date}</div>'
    elif type_acte == "CESSATION":
        right_top += f'<div style="margin-top:118px;font-size:13px;">{lieu_date}</div>'

    header = f"""
      <table style="width:100%;border-collapse:collapse;"><tr>
        <td style="vertical-align:top;width:60%;font-weight:bold;font-size:11.5px;line-height:1.3;">{left}</td>
        <td style="vertical-align:top;text-align:center;font-size:12px;">{right_top}</td>
      </tr></table>
      <div style="white-space:nowrap;">{numero_html}</div>"""

    titre = ACTE_TYPES[type_acte]
    if type_acte == "PRISE_SERVICE":
        title_html = (f'<div style="text-align:center;margin:26px 0 22px;"><span style="font-family:Algerian,\'Castellar\',\'Times New Roman\',serif;'
                      f'font-weight:bold;font-size:17px;text-decoration:underline;letter-spacing:0.5px;">{esc(titre)}</span></div>')
    else:
        title_html = (f'<div style="text-align:center;margin:18px 0 20px;"><span style="display:inline-block;border:1.5px solid #000;outline:1px solid #000;'
                      f'outline-offset:2px;box-shadow:5px 5px 0 #8a8a8a;padding:3px 9px;font-weight:bold;font-size:19px;">{esc(titre)}</span></div>')

    P = "text-align:justify;text-indent:48px;margin:0 0 12px;line-height:1.85;font-size:15px;"
    P0 = "text-align:justify;margin:0 0 12px;line-height:1.85;font-size:15px;"
    civ = F("civ", opts.get("civilite") or civ_auto, "………")

    if type_acte == "PRISE_SERVICE":
        camarade = "la Camarade" if fem else "le Camarade"
        corps = (f"<p style='{P}'>Je soussigné Camarade {esc(titre_sans_art)} du {esc(etab)}, certifie que {camarade} {nom}, matricule {mat}, "
                 f"{emploi} option : {F('option', ds.get('option_discipline') or ds.get('option_discipline_suggeree'), '…………', bold=True)}, affecté{e} selon la note de service "
                 f"{F('ns_numero', ds.get('note_service_numero'), '……………………………………')} du {ns_date} portant affectation pour nécessité de service au "
                 f"{esc(etab)}, Province du {esc(p.get('province') or 'Gourma')}, a pris service le "
                 f"{F('dps', date_fr_longue(ds.get('date_prise_service')), '…………………')} et est présent{e}.</p>"
                 f"<p style='{P}'>En foi de quoi, le présent certificat lui est établi pour servir et valoir ce que de droit.</p>"
                 f"<p style='text-align:right;font-size:15px;margin:14px 30px 0 0;'>{lieu_date}</p>")
    elif type_acte in ("NON_LOGEMENT", "ADMINISTRATIF"):
        corps = (f"<p style='{P}'>{esc(titre_chef)} du {esc(etab)}, soussigné, certifie que {civ} {nom}, matricule {mat}, {emploi}, option "
                 f"{option}, affecté{e} au {esc(etab)} suivant la Note de service <strong>N°</strong>{ns_num} du {ns_date} pour nécessité "
                 f"de service, n’est pas logé{e} dans un bâtiment administratif depuis sa date de prise de service le {dps}.</p>")
        if type_acte == "ADMINISTRATIF":
            indem = opts.get("indemnites") or INDEMNITES_DEFAUT
            pc = v("pc_date", date_fr_courte(opts.get("date_pc") or ds.get("date_prise_service")))
            rows = "".join(
                f"<tr><td style='padding:1px 18px 1px 34px;'>-</td><td style='padding:1px 26px 1px 0;font-weight:bold;font-style:italic;'>{esc(x)}</td>"
                f"<td style='padding:1px 30px 1px 0;font-style:italic;'>P/C</td>"
                f"<td style='font-weight:bold;'>{_ed('pc_date' if i == 0 else f'pc_date_{i}', pc if i == 0 else v(f'pc_date_{i}', pc), '……/……/……')}</td></tr>"
                for i, x in enumerate(indem))
            corps += (f"<p style='{P0}'>Par conséquent, l’intéressé{e} peut prétendre aux indemnités suivantes :</p>"
                      f"<table style='font-size:15px;margin:0 0 10px;'>{rows}</table>")
        corps += f"<p style='{P0}'>En foi de quoi le présent certificat est établi pour servir et valoir de ce que de droit.</p>"
    else:  # CESSATION
        nc_num = F("nc_numero", ds.get("note_cessation_numero"), "……………………………………", bold=True)
        nc_date = F("nc_date", date_fr_longue(ds.get("note_cessation_date")), "…………………", bold=True)
        dcess = F("date_cessation", date_fr_longue(ds.get("date_cessation")), "…………………", bold=True)
        corps = (f"<p style='{P}'>{esc(titre_chef)} du {esc(etab)}, soussigné, certifie que {civ} {nom}, matricule {mat}, {emploi}, option "
                 f"{option}, précédemment en service au {esc(etab)} et affecté{e} suivant <strong>Note de service N°</strong>{nc_num} du {nc_date} "
                 f"pour nécessité de service, a effectivement cessé service au {esc(etab)}, le {dcess}<strong>.</strong></p>"
                 f"<p style='{P}'>En foi de quoi le présent certificat est établi pour servir et valoir ce que de droit.</p>")

    chef_nom = _ed("chef_nom", chef_nom_v, "……………………………")
    chef_grade = _ed("chef_grade", chef_grade_v, "")
    if type_acte == "ADMINISTRATIF":
        signatures = f"""
          <table style="width:100%;margin-top:14px;font-size:14px;"><tr>
            <td style="width:50%;vertical-align:top;">Proposé par l’Intendant<div style="height:66px;"></div>
              <div style="font-weight:bold;text-decoration:underline;">{_ed("intendant_nom", v("intendant_nom", p.get("intendant_nom")), "……………………………")}</div>
              <div style="{script}font-size:12px;margin-top:6px;">{_ed("intendant_titre", v("intendant_titre", p.get("intendant_titre")), "")}</div></td>
            <td style="vertical-align:top;padding-left:20px;">Certifié exact par {esc(titre_chef[:1].lower() + titre_chef[1:])}<div style="height:66px;"></div>
              <div style="font-weight:bold;">{chef_nom}</div>
              <div style="{script}font-size:12px;margin-top:6px;padding-left:40px;">{chef_grade}</div></td>
          </tr></table>"""
    elif type_acte == "PRISE_SERVICE":
        signatures = f"""
          <div style="margin:26px 0 0 62%;font-size:15px;">
            <div style="padding-left:12px;">{esc(titre_chef)}</div><div style="height:74px;"></div>
            <div style="text-decoration:underline;padding-left:12px;">{chef_nom}</div>
            <div style="font-style:italic;font-size:11px;">{chef_grade}</div>
          </div>"""
    else:
        amp_items = AMPLIATIONS_MODELES[type_acte]
        if type_acte == "NON_LOGEMENT":
            amp_title = '<div><span style="text-decoration:underline;">Ampliations :</span></div>'
            chef_title = f'<div style="font-size:16px;">{esc(titre_chef)}</div>'
        else:
            amp_title = '<div><span style="font-weight:bold;text-decoration:underline;">Ampliations</span> :</div>'
            chef_title = f'<div style="font-size:16px;font-weight:bold;">{esc(titre_chef)}</div>'
        amp = (amp_title + "".join(f"<div>{esc(x)}</div>" for x in amp_items)) if opts.get("ampliations", True) else ""
        signatures = f"""
          <table style="width:100%;margin-top:30px;font-size:14px;"><tr>
            <td style="width:45%;vertical-align:top;padding-top:18px;">{amp}</td>
            <td style="vertical-align:top;text-align:center;">{chef_title}<div style="height:110px;"></div>
              <div style="font-weight:bold;text-decoration:underline;font-size:15px;">{chef_nom}</div>
              <div style="{script}font-size:12px;">{chef_grade}</div></td>
          </tr></table>"""

    num_txt = f"N°{num_core}{suffixe}" if numero else ""
    return {
        "numero": num_txt,
        "titre": f"{titre.title()} — {ag.get('nom_complet') or ''}",
        "html": f"""{EDITABLE_CSS}
        <div class="official-sheet acte-administratif" style="background:#fff;color:#000;{font}padding:26px 34px;">
          {header}
          {title_html}
          {corps}
          {signatures}
        </div>""",
    }


def generate_acte(conn, body, user, archive_fn):
    type_acte = str(body.get("type_acte") or "")
    ens_id = int(body.get("enseignant_id") or 0)
    opts = body.get("options") or {}
    valider = bool(body.get("valider"))
    if valider and user["role"] != "DIRECTEUR":
        raise PermissionError("Seul le Directeur peut numéroter, signer et archiver un acte administratif.")
    date_doc = str(opts.get("date_document") or date.today().isoformat())[:10]
    numero = next_acte_number(conn, date_doc[:4], consume=valider) if valider else None
    doc = build_acte_html(conn, type_acte, ens_id, opts, numero=numero)
    if valider:
        ag = conn.execute("SELECT nom_complet, matricule FROM enseignants WHERE id = ?", (ens_id,)).fetchone()
        archived = archive_fn(conn, {
            "titre": f"{ACTE_TYPES[type_acte].title()} {doc['numero']}",
            "contenu_html": doc["html"].replace(' contenteditable="true"', ""),
            "type_document": ACTE_TYPES[type_acte].title(),
            "concerne_label": f"{ag['nom_complet']} ({ag['matricule']})",
        }, user)
        doc["archive"] = archived
    return doc


def list_issued_actes(conn, limit=50):
    types = [v.title() for v in ACTE_TYPES.values()] + ["Fiche B de notation"]
    qs = ",".join("?" for _ in types)
    return [dict(r) for r in conn.execute(
        f"SELECT id, reference_doc, type_document, titre, concerne_label, cree_par, cree_le FROM archives_documentaires WHERE type_document IN ({qs}) ORDER BY id DESC LIMIT ?",
        (*types, int(limit)),
    ).fetchall()]


# =====================================================================================
# 8. À PROPOS / CONCEPTEUR
# =====================================================================================
A_PROPOS = {
    "logiciel": "BIOLAB_VISION 7.0 NEBULA",
    "version": "v7.8 « Pilotage » — Alertes pédagogiques · Courbe de progression · Journal des modifications lisible (+ v7.7 Correctifs d'audit, v7.6 Fenêtre Windows)",
    "concepteur": "KI DIE LAWALIA HUBERT",
    "titre": "Professeur Certifié des Lycées et Collèges en Sciences de la Vie et de la Terre (PCLC-SVT)",
    "genese": ("Issu d'une observation directe des réalités et des défis quotidiens rencontrés au sein de nos établissements "
               "scolaires, ce logiciel de gestion avancée a été conçu pour moderniser, sécuriser et simplifier l'administration scolaire."),
    "besoins": [
        {"titre": "Alléger la charge administrative",
         "texte": "Automatiser les tâches répétitives : reçus, emplois du temps, certificats administratifs et fiches de notation."},
        {"titre": "Fiabiliser et sécuriser les données",
         "texte": "Centraliser l'historique des élèves, les finances et le suivi pédagogique tout en limitant les erreurs humaines."},
        {"titre": "Optimiser le suivi pédagogique",
         "texte": "Évaluer objectivement l'assiduité, la ponctualité et la progression des enseignements (cahiers de textes)."},
        {"titre": "Offrir un outil adapté aux réalités locales",
         "texte": "Un outil flexible et intuitif, aligné sur les règles de la fonction publique et du système éducatif national."},
    ],
    "assistance": {
        "objet": "Assistance à l'utilisation, au paramétrage et au déblocage",
        "telephones": ["77 46 30 35", "73 06 35 58"],
        "email": "hubertlawaliaki@gmail.com",
    },
}
