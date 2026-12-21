"""
BIOLAB NEBULA 7.10 — Cahier de textes numérique avec progression de programme.

Deux tables additives :
  - programme_chapitres : la liste de référence des chapitres attendus pour une classe et une
    matière (le « programme »), avec un nombre de séances prévues par chapitre.
  - cahier_textes_seances : le journal réel des séances données, rattachées (ou non) à un chapitre.

La progression d'une classe/matière est calculée en comparant les séances réellement données à
chaque chapitre au nombre de séances prévues pour ce chapitre. Ce module est indépendant du
contrôle de conformité déjà existant (suivi_enseignants / type_evenement='CAHIER_TEXTES', qui ne
compte qu'un nombre global lors des contrôles du Censeur) : ici, c'est le contenu réel, chapitre
par chapitre, qui est consigné par l'enseignant lui-même.
"""
from datetime import datetime

MIGRATION_7100 = {
    "version": "7.10.0",
    "description": "Cahier de textes numérique : programme de référence par chapitre et journal des séances données, avec calcul de progression",
    "up_sql": """
        CREATE TABLE IF NOT EXISTS programme_chapitres (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            classe_id INTEGER NOT NULL,
            matiere_id INTEGER NOT NULL,
            ordre INTEGER NOT NULL DEFAULT 1,
            titre TEXT NOT NULL,
            nb_seances_prevues INTEGER NOT NULL DEFAULT 1,
            trimestre_prevu INTEGER,
            cree_par TEXT DEFAULT '',
            cree_le TEXT DEFAULT '',
            FOREIGN KEY(classe_id) REFERENCES classes(id) ON DELETE CASCADE,
            FOREIGN KEY(matiere_id) REFERENCES matieres(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_programme_chapitres_cm ON programme_chapitres(classe_id, matiere_id);

        CREATE TABLE IF NOT EXISTS cahier_textes_seances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            classe_id INTEGER NOT NULL,
            matiere_id INTEGER NOT NULL,
            enseignant_id INTEGER,
            chapitre_id INTEGER,
            trimestre INTEGER NOT NULL,
            date_seance TEXT NOT NULL,
            titre_seance TEXT NOT NULL DEFAULT '',
            contenu TEXT DEFAULT '',
            duree_heures REAL NOT NULL DEFAULT 1,
            saisi_par TEXT DEFAULT '',
            cree_le TEXT DEFAULT '',
            FOREIGN KEY(classe_id) REFERENCES classes(id) ON DELETE CASCADE,
            FOREIGN KEY(matiere_id) REFERENCES matieres(id) ON DELETE CASCADE,
            FOREIGN KEY(chapitre_id) REFERENCES programme_chapitres(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_cahier_textes_seances_cm ON cahier_textes_seances(classe_id, matiere_id);
    """,
    "rollback_sql": """
        DROP TABLE IF EXISTS cahier_textes_seances;
        DROP TABLE IF EXISTS programme_chapitres;
    """,
}


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def list_programme(conn, classe_id, matiere_id):
    rows = conn.execute(
        """SELECT pc.*,
                  COALESCE((SELECT COUNT(*) FROM cahier_textes_seances s WHERE s.chapitre_id = pc.id), 0) AS nb_seances_faites
           FROM programme_chapitres pc
           WHERE pc.classe_id = ? AND pc.matiere_id = ?
           ORDER BY pc.ordre ASC, pc.id ASC""",
        (int(classe_id), int(matiere_id)),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        prevues = max(1, int(d["nb_seances_prevues"]))
        d["pct_progression"] = round(min(100.0, 100.0 * d["nb_seances_faites"] / prevues), 1)
        d["termine"] = d["nb_seances_faites"] >= d["nb_seances_prevues"]
        out.append(d)
    return out


def add_chapitre(conn, classe_id, matiere_id, titre, nb_seances_prevues, trimestre_prevu, actor):
    titre = str(titre or "").strip()
    if not titre:
        raise ValueError("Le titre du chapitre est obligatoire.")
    row = conn.execute(
        "SELECT COALESCE(MAX(ordre), 0) + 1 AS n FROM programme_chapitres WHERE classe_id = ? AND matiere_id = ?",
        (int(classe_id), int(matiere_id)),
    ).fetchone()
    cur = conn.execute(
        """INSERT INTO programme_chapitres (classe_id, matiere_id, ordre, titre, nb_seances_prevues, trimestre_prevu, cree_par, cree_le)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (int(classe_id), int(matiere_id), row["n"], titre, max(1, int(nb_seances_prevues or 1)),
         int(trimestre_prevu) if trimestre_prevu else None, actor, _now()),
    )
    return cur.lastrowid


def update_chapitre(conn, chapitre_id, titre, nb_seances_prevues, trimestre_prevu):
    titre = str(titre or "").strip()
    if not titre:
        raise ValueError("Le titre du chapitre est obligatoire.")
    conn.execute(
        "UPDATE programme_chapitres SET titre = ?, nb_seances_prevues = ?, trimestre_prevu = ? WHERE id = ?",
        (titre, max(1, int(nb_seances_prevues or 1)), int(trimestre_prevu) if trimestre_prevu else None, int(chapitre_id)),
    )


def supprimer_chapitre(conn, chapitre_id):
    conn.execute("DELETE FROM programme_chapitres WHERE id = ?", (int(chapitre_id),))


def list_seances(conn, classe_id, matiere_id, trimestre=None):
    q = """SELECT s.*, pc.titre AS chapitre_titre
           FROM cahier_textes_seances s
           LEFT JOIN programme_chapitres pc ON pc.id = s.chapitre_id
           WHERE s.classe_id = ? AND s.matiere_id = ?"""
    params = [int(classe_id), int(matiere_id)]
    if trimestre:
        q += " AND s.trimestre = ?"
        params.append(int(trimestre))
    q += " ORDER BY s.date_seance DESC, s.id DESC"
    return [dict(r) for r in conn.execute(q, params).fetchall()]


def add_seance(conn, classe_id, matiere_id, enseignant_id, chapitre_id, trimestre, date_seance, titre_seance, contenu, duree_heures, actor):
    date_seance = str(date_seance or "").strip()
    if not date_seance:
        raise ValueError("La date de la séance est obligatoire.")
    cur = conn.execute(
        """INSERT INTO cahier_textes_seances
               (classe_id, matiere_id, enseignant_id, chapitre_id, trimestre, date_seance, titre_seance, contenu, duree_heures, saisi_par, cree_le)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            int(classe_id), int(matiere_id), int(enseignant_id) if enseignant_id else None,
            int(chapitre_id) if chapitre_id else None, int(trimestre), date_seance,
            str(titre_seance or "").strip(), str(contenu or "").strip(),
            float(duree_heures or 1), actor, _now(),
        ),
    )
    return cur.lastrowid


def supprimer_seance(conn, seance_id):
    conn.execute("DELETE FROM cahier_textes_seances WHERE id = ?", (int(seance_id),))


def compute_progression(conn, classe_id, matiere_id):
    chapitres = list_programme(conn, classe_id, matiere_id)
    total_prevues = sum(max(1, c["nb_seances_prevues"]) for c in chapitres)
    total_faites = sum(min(c["nb_seances_faites"], c["nb_seances_prevues"]) for c in chapitres)
    pct_global = round(min(100.0, 100.0 * total_faites / total_prevues), 1) if total_prevues else None
    nb_chapitres_termines = sum(1 for c in chapitres if c["termine"])
    return {
        "nb_chapitres": len(chapitres),
        "nb_chapitres_termines": nb_chapitres_termines,
        "total_seances_prevues": total_prevues,
        "total_seances_faites": total_faites,
        "pct_progression": pct_global,
    }
