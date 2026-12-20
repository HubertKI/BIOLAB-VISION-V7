"""
BIOLAB NEBULA 7.9 — Vie scolaire renforcée.

Trois ajouts non destructifs par rapport à la vie scolaire existante (absences/h, conduite) :
  1. Retraits chiffrés sur la note pondérée du bulletin : -0,5 point par journée complète
     d'absence non justifiée, et des points par sanction d'indiscipline (barème ci-dessous).
  2. Alerte Abandon (non automatique) : signale au Directeur tout élève sans aucun
     signalement (contact, justification, observation) depuis 30 jours consécutifs ou plus.
     Le logiciel alerte seulement ; la confirmation du statut Abandon reste une décision humaine.
  3. Statistiques et liste des élèves à besoins particuliers (handicap, déplacés internes,
     orphelins), utiles au Conseil de classe et aux rapports DPEPS.
"""
from datetime import datetime

SANCTION_BAREME = {
    "Avertissement": 1.0,
    "Blame": 2.0,
    "Exclusion_Temporaire": 5.0,
    "Exclusion_Definitive": 0.0,
}

SANCTION_LABELS = {
    "Avertissement": "Avertissement",
    "Blame": "Blâme",
    "Exclusion_Temporaire": "Exclusion temporaire",
    "Exclusion_Definitive": "Exclusion définitive (décision du conseil de discipline)",
}

HANDICAP_TYPES = ("Aucun", "Visuel", "Moteur", "Auditif", "Mental")
ORPHELIN_TYPES = ("Aucun", "Pere", "Mere", "Total")
ORPHELIN_LABELS = {"Aucun": "Aucun", "Pere": "Orphelin de père", "Mere": "Orphelin de mère", "Total": "Orphelin des deux parents"}

ABANDON_SEUIL_JOURS = 30

MIGRATION_790 = {
    "version": "7.9.0",
    "description": (
        "Vie scolaire renforcée : retraits de points sur la note pondérée (absences & sanctions), "
        "alerte Abandon (30 jours sans signalement), catégories d'élèves à besoins particuliers"
    ),
    "up_sql": """
        CREATE TABLE IF NOT EXISTS sanctions_disciplinaires (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            eleve_id INTEGER NOT NULL,
            trimestre INTEGER NOT NULL,
            type_sanction TEXT NOT NULL,
            points REAL NOT NULL DEFAULT 0,
            motif TEXT DEFAULT '',
            date_sanction TEXT NOT NULL,
            annulee INTEGER NOT NULL DEFAULT 0,
            saisi_par TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY(eleve_id) REFERENCES eleves(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS suivi_assiduite (
            eleve_id INTEGER PRIMARY KEY,
            dernier_signalement_date TEXT DEFAULT '',
            dernier_signalement_motif TEXT DEFAULT '',
            jours_acknowledges INTEGER NOT NULL DEFAULT 0,
            abandon_confirme INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT DEFAULT '',
            FOREIGN KEY(eleve_id) REFERENCES eleves(id) ON DELETE CASCADE
        );

        ALTER TABLE eleves ADD COLUMN type_handicap TEXT DEFAULT 'Aucun';
        ALTER TABLE eleves ADD COLUMN situation_orpheline TEXT DEFAULT 'Aucun';
    """,
    "rollback_sql": """
        ALTER TABLE eleves DROP COLUMN situation_orpheline;
        ALTER TABLE eleves DROP COLUMN type_handicap;
        DROP TABLE IF EXISTS suivi_assiduite;
        DROP TABLE IF EXISTS sanctions_disciplinaires;
    """,
}


def ensure_v79_defaults(conn):
    conn.execute(
        "INSERT OR IGNORE INTO parametres (cle, valeur) VALUES ('heures_par_jour_absence', '8')"
    )


def jours_absence_non_justifiee(absences_non_justifiees_h, heures_par_jour):
    try:
        h = int(absences_non_justifiees_h or 0)
        hpj = max(1, int(heures_par_jour or 8))
    except (TypeError, ValueError):
        return 0
    return h // hpj


def retrait_absences(absences_non_justifiees_h, heures_par_jour):
    """Retourne (jours comptés, points à retirer de la note pondérée) : -0,5 point par journée complète."""
    jours = jours_absence_non_justifiee(absences_non_justifiees_h, heures_par_jour)
    return jours, round(jours * 0.5, 2)


def retrait_indiscipline(conn, eleve_id, trimestre):
    row = conn.execute(
        "SELECT COALESCE(SUM(points), 0) AS total FROM sanctions_disciplinaires WHERE eleve_id = ? AND trimestre = ? AND annulee = 0",
        (eleve_id, trimestre),
    ).fetchone()
    return round(float(row["total"] or 0.0), 2)


def list_sanctions(conn, classe_id, trimestre):
    rows = conn.execute(
        """SELECT s.*, e.nom, e.prenom, e.matricule
           FROM sanctions_disciplinaires s
           JOIN eleves e ON e.id = s.eleve_id
           WHERE e.classe_id = ? AND s.trimestre = ? AND s.annulee = 0
           ORDER BY s.date_sanction DESC, s.id DESC""",
        (classe_id, trimestre),
    ).fetchall()
    return [dict(r) for r in rows]


def add_sanction(conn, eleve_id, trimestre, type_sanction, motif, date_sanction, saisi_par):
    if type_sanction not in SANCTION_BAREME:
        raise ValueError("Type de sanction inconnu.")
    points = SANCTION_BAREME[type_sanction]
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.execute(
        """INSERT INTO sanctions_disciplinaires (eleve_id, trimestre, type_sanction, points, motif, date_sanction, saisi_par, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            int(eleve_id), int(trimestre), type_sanction, points,
            str(motif or "").strip(), str(date_sanction or now_s[:10]), saisi_par, now_s,
        ),
    )
    return cur.lastrowid


def annuler_sanction(conn, sanction_id):
    conn.execute("UPDATE sanctions_disciplinaires SET annulee = 1 WHERE id = ?", (int(sanction_id),))


def jours_absence_non_signalee(conn, eleve_id, heures_par_jour):
    """
    Jours cumulés (toutes trimestres confondus) d'absence non justifiée qui n'ont encore fait
    l'objet d'aucun signalement (justification reçue, contact famille, observation du PP...).
    Un élève assidu, sans absence enregistrée, a toujours 0 ici : seule une absence réellement
    saisie par la vie scolaire peut déclencher l'alerte, jamais le simple écoulement du temps.
    """
    row = conn.execute(
        "SELECT COALESCE(SUM(absences_non_justifiees_h), 0) AS total_h FROM vie_scolaire WHERE eleve_id = ?",
        (int(eleve_id),),
    ).fetchone()
    jours_total = jours_absence_non_justifiee(row["total_h"], heures_par_jour)
    ack_row = conn.execute(
        "SELECT jours_acknowledges FROM suivi_assiduite WHERE eleve_id = ?", (int(eleve_id),)
    ).fetchone()
    jours_acq = int(ack_row["jours_acknowledges"]) if ack_row else 0
    return max(0, jours_total - jours_acq), jours_total


def signaler_contact(conn, eleve_id, motif, acteur="", heures_par_jour=8):
    """
    Enregistre un signalement (justification reçue, observation, contact famille...) à la date du
    jour, et marque comme « traité » le volume d'absence non justifiée connu à cet instant :
    l'alerte Abandon ne se redéclenchera que si l'absence continue à s'accumuler au-delà.
    """
    _, jours_total = jours_absence_non_signalee(conn, eleve_id, heures_par_jour)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today = now_s[:10]
    motif_final = str(motif or "").strip() or (f"Signalé par {acteur}" if acteur else "Signalement")
    conn.execute(
        """INSERT INTO suivi_assiduite (eleve_id, dernier_signalement_date, dernier_signalement_motif, jours_acknowledges, updated_at)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(eleve_id) DO UPDATE SET
               dernier_signalement_date = excluded.dernier_signalement_date,
               dernier_signalement_motif = excluded.dernier_signalement_motif,
               jours_acknowledges = excluded.jours_acknowledges,
               abandon_confirme = 0,
               updated_at = excluded.updated_at""",
        (int(eleve_id), today, motif_final, jours_total, now_s),
    )


def list_alertes_abandon(conn, heures_par_jour, seuil_jours=ABANDON_SEUIL_JOURS):
    eleves = conn.execute(
        """SELECT e.id, e.nom, e.prenom, e.matricule, c.nom AS classe_nom
           FROM eleves e JOIN classes c ON c.id = e.classe_id
           WHERE e.statut_actif = 'Actif'"""
    ).fetchall()
    out = []
    for e in eleves:
        d = dict(e)
        row = conn.execute(
            "SELECT dernier_signalement_date, abandon_confirme FROM suivi_assiduite WHERE eleve_id = ?", (d["id"],)
        ).fetchone()
        if row and row["abandon_confirme"]:
            continue
        jours_non_signales, jours_total = jours_absence_non_signalee(conn, d["id"], heures_par_jour)
        if jours_non_signales >= seuil_jours:
            d["jours_absence_non_signalee"] = jours_non_signales
            d["jours_absence_total"] = jours_total
            d["dernier_signalement_date"] = row["dernier_signalement_date"] if row else ""
            out.append(d)
    out.sort(key=lambda x: x["jours_absence_non_signalee"], reverse=True)
    return out


def confirmer_abandon(conn, eleve_id, motif, acteur):
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "UPDATE eleves SET statut_actif = 'Abandon', motif_sortie = ? WHERE id = ?",
        (str(motif or "Abandon confirmé — 30 jours consécutifs sans signalement"), int(eleve_id)),
    )
    conn.execute(
        """INSERT INTO suivi_assiduite (eleve_id, dernier_signalement_date, dernier_signalement_motif, abandon_confirme, updated_at)
           VALUES (?, '', ?, 1, ?)
           ON CONFLICT(eleve_id) DO UPDATE SET abandon_confirme = 1, updated_at = excluded.updated_at""",
        (int(eleve_id), f"Abandon confirmé par {acteur}", now_s),
    )


def stats_besoins_particuliers(conn):
    """NB : les élèves déplacés internes sont déjà suivis par le champ existant `est_edi` (EDI)."""
    rows = conn.execute(
        """SELECT type_handicap, situation_orpheline, est_edi, COUNT(*) AS n
           FROM eleves WHERE statut_actif = 'Actif'
           GROUP BY type_handicap, situation_orpheline, est_edi"""
    ).fetchall()
    handicap = {t: 0 for t in HANDICAP_TYPES if t != "Aucun"}
    orphelin = {t: 0 for t in ORPHELIN_TYPES if t != "Aucun"}
    deplaces = 0
    total_actifs = 0
    for r in rows:
        n = r["n"]
        total_actifs += n
        th = r["type_handicap"] or "Aucun"
        if th in handicap:
            handicap[th] += n
        orph = r["situation_orpheline"] or "Aucun"
        if orph in orphelin:
            orphelin[orph] += n
        if r["est_edi"]:
            deplaces += n
    return {
        "total_actifs": total_actifs,
        "handicap": handicap,
        "orphelins": orphelin,
        "deplaces_internes": deplaces,
    }


def update_besoins_particuliers(conn, eleve_id, type_handicap, situation_orpheline, est_edi):
    th = type_handicap if type_handicap in HANDICAP_TYPES else "Aucun"
    orph = situation_orpheline if situation_orpheline in ORPHELIN_TYPES else "Aucun"
    conn.execute(
        "UPDATE eleves SET type_handicap = ?, situation_orpheline = ?, est_edi = ? WHERE id = ?",
        (th, orph, 1 if est_edi else 0, int(eleve_id)),
    )


def list_eleves_besoins_particuliers(conn):
    rows = conn.execute(
        """SELECT e.id, e.nom, e.prenom, e.matricule, e.type_handicap, e.situation_orpheline, e.est_edi AS deplace_interne, c.nom AS classe_nom
           FROM eleves e JOIN classes c ON c.id = e.classe_id
           WHERE e.statut_actif = 'Actif'
             AND (e.type_handicap != 'Aucun' OR e.situation_orpheline != 'Aucun' OR e.est_edi = 1)
           ORDER BY c.ordre ASC, e.nom COLLATE NOCASE ASC"""
    ).fetchall()
    return [dict(r) for r in rows]


def list_eleves_classe_pour_edition(conn, classe_id):
    rows = conn.execute(
        """SELECT e.id, e.nom, e.prenom, e.matricule, e.type_handicap, e.situation_orpheline, e.est_edi
           FROM eleves e
           WHERE e.classe_id = ? AND e.statut_actif = 'Actif'
           ORDER BY e.nom COLLATE NOCASE ASC, e.prenom COLLATE NOCASE ASC""",
        (int(classe_id),),
    ).fetchall()
    return [dict(r) for r in rows]
