"""
BIOLAB NEBULA 7.11 — Rattrapage ciblé par compétence/chapitre.

S'appuie directement sur le cahier de textes (core/cahier_textes.py) : un rattrapage est toujours
rattaché à un chapitre précis du programme de référence, jamais à la matière en général. Le
professeur choisit lui-même les élèves concernés ; le logiciel propose seulement, à titre
indicatif, les élèves dont la moyenne de la matière est inférieure à 10/20 ce trimestre (aucune
note fine par chapitre n'existe dans le logiciel, cette suggestion reste donc une aide, pas un
diagnostic automatique).
"""
from datetime import datetime

import db_init

RESULTATS_VALIDES = ("Non évalué", "Acquis", "En cours d'acquisition", "Non acquis")

MIGRATION_7110 = {
    "version": "7.11.0",
    "description": "Rattrapage ciblé par chapitre : séances de rattrapage et suivi individuel des élèves concernés",
    "up_sql": """
        CREATE TABLE IF NOT EXISTS rattrapages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            classe_id INTEGER NOT NULL,
            matiere_id INTEGER NOT NULL,
            chapitre_id INTEGER NOT NULL,
            trimestre INTEGER NOT NULL,
            date_rattrapage TEXT NOT NULL,
            objectifs TEXT DEFAULT '',
            saisi_par TEXT DEFAULT '',
            cree_le TEXT DEFAULT '',
            FOREIGN KEY(classe_id) REFERENCES classes(id) ON DELETE CASCADE,
            FOREIGN KEY(matiere_id) REFERENCES matieres(id) ON DELETE CASCADE,
            FOREIGN KEY(chapitre_id) REFERENCES programme_chapitres(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_rattrapages_cm ON rattrapages(classe_id, matiere_id);

        CREATE TABLE IF NOT EXISTS rattrapage_eleves (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rattrapage_id INTEGER NOT NULL,
            eleve_id INTEGER NOT NULL,
            present INTEGER NOT NULL DEFAULT 0,
            resultat TEXT NOT NULL DEFAULT 'Non évalué',
            observation TEXT DEFAULT '',
            UNIQUE(rattrapage_id, eleve_id),
            FOREIGN KEY(rattrapage_id) REFERENCES rattrapages(id) ON DELETE CASCADE,
            FOREIGN KEY(eleve_id) REFERENCES eleves(id) ON DELETE CASCADE
        );
    """,
    "rollback_sql": """
        DROP TABLE IF EXISTS rattrapage_eleves;
        DROP TABLE IF EXISTS rattrapages;
    """,
}


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def list_candidats_rattrapage(conn, classe_id, matiere_id, trimestre):
    """Élèves actifs de la classe dont la moyenne de cette matière est < 10/20 ce trimestre
    (simple suggestion indicative ; le professeur choisit librement les élèves du rattrapage)."""
    cfg = conn.execute(
        "SELECT nb_devoirs, has_compo FROM config_eval_trimestre WHERE classe_id = ? AND trimestre = ? AND matiere_id = ?",
        (classe_id, trimestre, matiere_id),
    ).fetchone()
    nb_devoirs = cfg["nb_devoirs"] if cfg else 2
    has_compo = cfg["has_compo"] if cfg else 1

    eleves = conn.execute(
        "SELECT id, nom, prenom, matricule FROM eleves WHERE classe_id = ? AND statut_actif = 'Actif' "
        "ORDER BY nom COLLATE NOCASE ASC, prenom COLLATE NOCASE ASC",
        (classe_id,),
    ).fetchall()
    out = []
    for el in eleves:
        nrow = conn.execute(
            "SELECT devoir1, devoir2, devoir3, composition, dispense FROM notes WHERE eleve_id = ? AND matiere_id = ? AND trimestre = ?",
            (el["id"], matiere_id, trimestre),
        ).fetchone()
        if not nrow:
            continue
        calc = db_init.compute_diabo_subject_grade(
            nrow["devoir1"], nrow["devoir2"], nrow["devoir3"], nrow["composition"],
            nb_devoirs=nb_devoirs, has_compo=has_compo, is_dispense=nrow["dispense"],
        )
        if calc["moy_trim"] is not None and calc["moy_trim"] < 10.0:
            out.append({"id": el["id"], "nom": el["nom"], "prenom": el["prenom"], "matricule": el["matricule"], "moyenne": calc["moy_trim"]})
    return out


def create_rattrapage(conn, classe_id, matiere_id, chapitre_id, trimestre, date_rattrapage, objectifs, eleve_ids, actor):
    date_rattrapage = str(date_rattrapage or "").strip()
    if not date_rattrapage:
        raise ValueError("La date du rattrapage est obligatoire.")
    if not chapitre_id:
        raise ValueError("Un rattrapage doit être rattaché à un chapitre du programme.")
    eleve_ids = [int(x) for x in (eleve_ids or [])]
    if not eleve_ids:
        raise ValueError("Sélectionnez au moins un élève concerné.")

    cur = conn.execute(
        """INSERT INTO rattrapages (classe_id, matiere_id, chapitre_id, trimestre, date_rattrapage, objectifs, saisi_par, cree_le)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (int(classe_id), int(matiere_id), int(chapitre_id), int(trimestre), date_rattrapage, str(objectifs or "").strip(), actor, _now()),
    )
    rid = cur.lastrowid
    for eid in eleve_ids:
        conn.execute(
            "INSERT OR IGNORE INTO rattrapage_eleves (rattrapage_id, eleve_id) VALUES (?, ?)",
            (rid, eid),
        )
    return rid


def list_rattrapages(conn, classe_id, matiere_id):
    rows = conn.execute(
        """SELECT r.*, pc.titre AS chapitre_titre,
                  (SELECT COUNT(*) FROM rattrapage_eleves re WHERE re.rattrapage_id = r.id) AS nb_eleves,
                  (SELECT COUNT(*) FROM rattrapage_eleves re WHERE re.rattrapage_id = r.id AND re.resultat = 'Acquis') AS nb_acquis
           FROM rattrapages r
           LEFT JOIN programme_chapitres pc ON pc.id = r.chapitre_id
           WHERE r.classe_id = ? AND r.matiere_id = ?
           ORDER BY r.date_rattrapage DESC, r.id DESC""",
        (int(classe_id), int(matiere_id)),
    ).fetchall()
    return [dict(r) for r in rows]


def get_rattrapage_detail(conn, rattrapage_id):
    r = conn.execute(
        """SELECT r.*, pc.titre AS chapitre_titre FROM rattrapages r
           LEFT JOIN programme_chapitres pc ON pc.id = r.chapitre_id WHERE r.id = ?""",
        (int(rattrapage_id),),
    ).fetchone()
    if not r:
        return None
    eleves = conn.execute(
        """SELECT re.*, e.nom, e.prenom, e.matricule FROM rattrapage_eleves re
           JOIN eleves e ON e.id = re.eleve_id
           WHERE re.rattrapage_id = ? ORDER BY e.nom COLLATE NOCASE ASC, e.prenom COLLATE NOCASE ASC""",
        (int(rattrapage_id),),
    ).fetchall()
    out = dict(r)
    out["eleves"] = [dict(x) for x in eleves]
    return out


def update_resultat_eleve(conn, rattrapage_id, eleve_id, present, resultat, observation):
    resultat = resultat if resultat in RESULTATS_VALIDES else "Non évalué"
    conn.execute(
        "UPDATE rattrapage_eleves SET present = ?, resultat = ?, observation = ? WHERE rattrapage_id = ? AND eleve_id = ?",
        (1 if present else 0, resultat, str(observation or "").strip(), int(rattrapage_id), int(eleve_id)),
    )


def supprimer_rattrapage(conn, rattrapage_id):
    conn.execute("DELETE FROM rattrapages WHERE id = ?", (int(rattrapage_id),))


def classe_matiere_of_rattrapage(conn, rattrapage_id):
    row = conn.execute("SELECT classe_id, matiere_id FROM rattrapages WHERE id = ?", (int(rattrapage_id),)).fetchone()
    return (row["classe_id"], row["matiere_id"]) if row else (0, 0)
