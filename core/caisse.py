# -*- coding: utf-8 -*-
"""
BIOLAB_VISION v7.7 — Caisse fiabilisée (audit « Problème / Correctif »).

- Numéro de reçu / de pièce = DERNIER numéro + 1, calculé et inséré SOUS VERROU (fini le comptage
  COUNT(*)+1 qui échouait sur encaissements simultanés ou après une synchronisation avec trou).
- Contrôles de saisie : montant entier > 0, date réelle AAAA-MM-JJ, élève existant, désignation obligatoire.
- Période de caisse clôturée : paiements, dépenses et annulations réservés au Directeur (et tracés).
- Un reçu déjà annulé ne peut plus l'être.
- Matricules robustes : dernier numéro + 1 (un trou dans la numérotation ne bloque plus rien).
"""

import re
import threading
from datetime import date, datetime, timedelta

# Verrou unique d'écriture des numérotations (serveur multi-fils ThreadingHTTPServer)
NUMEROTATION_LOCK = threading.RLock()

MONTANT_MAX = 100_000_000  # garde-fou contre une faute de frappe (100 millions FCFA)
_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class CaisseClotureeError(PermissionError):
    """Opération dans une période clôturée tentée par un profil non Directeur."""


# --------------------------------------------------------------------------------------------
# Contrôles élémentaires
# --------------------------------------------------------------------------------------------
def parse_montant(value, champ="Le montant"):
    try:
        if isinstance(value, bool):
            raise ValueError
        if isinstance(value, float):
            if value != int(value):
                raise ValueError
        txt = str(value).strip().replace(" ", "").replace("\u00a0", "")
        if txt == "":
            raise ValueError
        m = int(float(txt)) if re.fullmatch(r"-?\d+(\.0+)?", txt) else int(txt)
    except (TypeError, ValueError):
        raise ValueError(f"{champ} doit être un nombre entier de FCFA.")
    if m <= 0:
        raise ValueError(f"{champ} doit être supérieur à 0 FCFA.")
    if m > MONTANT_MAX:
        raise ValueError(f"{champ} est anormalement élevé ({m:,} FCFA) : vérifiez la saisie.".replace(",", " "))
    return m


def parse_date_iso(value, champ="La date", defaut_aujourdhui=True, futur_max_jours=1):
    """Date réelle au format AAAA-MM-JJ (le 31/02 est refusé), entre 2000 et aujourd'hui + 1 jour."""
    txt = str(value or "").strip()
    if not txt:
        if defaut_aujourdhui:
            return date.today().strftime("%Y-%m-%d")
        raise ValueError(f"{champ} est obligatoire.")
    if not _ISO_RE.match(txt):
        raise ValueError(f"{champ} est invalide : « {txt} » (format attendu AAAA-MM-JJ).")
    try:
        d = datetime.strptime(txt, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"{champ} n'existe pas dans le calendrier : « {txt} ».")
    if d.year < 2000:
        raise ValueError(f"{champ} est trop ancienne : « {txt} ».")
    if futur_max_jours is not None and d > date.today() + timedelta(days=futur_max_jours):
        raise ValueError(f"{champ} est dans le futur : « {txt} ».")
    return txt


def require_text(value, champ):
    txt = str(value or "").strip()
    if not txt:
        raise ValueError(f"{champ} est obligatoire.")
    return txt


def require_eleve(conn, eleve_id):
    try:
        eid = int(eleve_id)
    except (TypeError, ValueError):
        raise ValueError("Élève non précisé.")
    row = conn.execute("SELECT id FROM eleves WHERE id = ?", (eid,)).fetchone()
    if not row:
        raise ValueError(f"Élève introuvable (n° {eid}).")
    return eid


# --------------------------------------------------------------------------------------------
# Numérotations « dernier + 1 »
# --------------------------------------------------------------------------------------------
def _max_suffix(conn, table, column, prefix):
    best = 0
    for (val,) in conn.execute(f"SELECT {column} FROM {table} WHERE {column} LIKE ?", (prefix + "%",)):
        tail = str(val or "")[len(prefix):]
        m = re.match(r"^(\d+)", tail)
        if m:
            best = max(best, int(m.group(1)))
    return best


def _next_unique(conn, table, column, prefix, width):
    n = _max_suffix(conn, table, column, prefix) + 1
    while True:
        cand = f"{prefix}{n:0{width}d}"
        if not conn.execute(f"SELECT 1 FROM {table} WHERE {column} = ?", (cand,)).fetchone():
            return cand
        n += 1


def next_receipt_number(conn, annee_debut):
    return _next_unique(conn, "paiements", "numero_recu", f"REC-{annee_debut}-", 4)


def next_expense_reference(conn, annee_debut):
    return _next_unique(conn, "depenses", "reference_piece", f"DEP-{annee_debut}-", 3)


def next_matricule(conn, annee_debut, reserved=None):
    """Matricule CEGD-AAAA-NNNN : dernier numéro + 1, en sautant ceux déjà réservés dans le même import."""
    prefix = f"CEGD-{annee_debut}-"
    n = _max_suffix(conn, "eleves", "matricule", prefix) + 1
    reserved = reserved if reserved is not None else set()
    while True:
        cand = f"{prefix}{n:04d}"
        if cand not in reserved and not conn.execute("SELECT 1 FROM eleves WHERE matricule = ?", (cand,)).fetchone():
            reserved.add(cand)
            return cand
        n += 1


# --------------------------------------------------------------------------------------------
# Périodes clôturées
# --------------------------------------------------------------------------------------------
def find_closed_period(conn, date_iso):
    """Référence de la clôture couvrant cette date, ou None."""
    if not date_iso:
        return None
    try:
        row = conn.execute(
            """SELECT reference FROM clotures_financieres
               WHERE ? BETWEEN periode_debut AND periode_fin
                 AND COALESCE(statut, 'Validée') NOT IN ('Annulée', 'Annulee')
               ORDER BY id DESC LIMIT 1""",
            (str(date_iso)[:10],),
        ).fetchone()
    except Exception:
        return None
    return row[0] if row else None


def guard_closed_period(conn, user, date_iso, action_label):
    """
    Lève CaisseClotureeError si la date tombe dans une période clôturée et que l'utilisateur n'est pas Directeur.
    Retourne la référence de clôture (Directeur : l'appelant trace l'opération exceptionnelle), sinon None.
    """
    ref = find_closed_period(conn, date_iso)
    if ref and (user or {}).get("role") != "DIRECTEUR":
        raise CaisseClotureeError(
            f"{action_label} impossible : la période du {date_iso} est clôturée ({ref}). "
            "Seul le Directeur peut intervenir sur une période clôturée (opération tracée au journal)."
        )
    return ref


# --------------------------------------------------------------------------------------------
# Opérations de caisse complètes (verrou + validation + insertion)
# --------------------------------------------------------------------------------------------
def enregistrer_paiement(conn, body, user, annee_debut, *, libelle_defaut="Versement Frais scolaires / APE",
                         eleve_id=None, date_defaut=None):
    """Valide et insère un paiement ; retourne dict(id, numero_recu, montant, date, cloture_ref). Ne commit pas."""
    eid = require_eleve(conn, eleve_id if eleve_id is not None else body.get("eleve_id"))
    montant = parse_montant(body.get("montant"))
    dt_p = parse_date_iso(body.get("date_paiement") or date_defaut, "La date du paiement")
    libelle = str(body.get("libelle") or "").strip() or libelle_defaut
    mode = str(body.get("mode_paiement") or "").strip() or "Espèces"
    ref = str(body.get("reference") or "").strip()
    actor = (user or {}).get("nom_complet") or "Système"
    with NUMEROTATION_LOCK:
        cloture_ref = guard_closed_period(conn, user, dt_p, "Encaissement")
        num = next_receipt_number(conn, annee_debut)
        cur = conn.execute(
            """INSERT INTO paiements (numero_recu, eleve_id, montant, date_paiement, libelle, mode_paiement, reference, caissier, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (num, eid, montant, dt_p, libelle, mode, ref, actor, datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
    return {"id": cur.lastrowid, "numero_recu": num, "montant": montant, "date": dt_p, "libelle": libelle,
            "mode": mode, "eleve_id": eid, "cloture_ref": cloture_ref}


def enregistrer_depense(conn, body, user, annee_debut):
    """Valide et insère une dépense ; retourne dict(reference, montant, date, cloture_ref). Ne commit pas."""
    montant = parse_montant(body.get("montant"), "Le montant de la dépense")
    dt_d = parse_date_iso(body.get("date_depense"), "La date de la dépense")
    designation = require_text(body.get("designation"), "La désignation de la dépense")
    categorie = str(body.get("categorie") or "").strip() or "Fonctionnement"
    beneficiaire = str(body.get("beneficiaire") or "").strip()
    mode = str(body.get("mode_reglement") or "").strip() or "Espèces"
    with NUMEROTATION_LOCK:
        cloture_ref = guard_closed_period(conn, user, dt_d, "Dépense")
        ref_p = str(body.get("reference_piece") or "").strip()
        if ref_p and conn.execute("SELECT 1 FROM depenses WHERE reference_piece = ?", (ref_p,)).fetchone():
            raise ValueError(f"La pièce justificative « {ref_p} » est déjà enregistrée.")
        if not ref_p:
            ref_p = next_expense_reference(conn, annee_debut)
        conn.execute(
            """INSERT INTO depenses (reference_piece, date_depense, categorie, designation, beneficiaire, montant, mode_reglement)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (ref_p, dt_d, categorie, designation, beneficiaire, montant, mode),
        )
    return {"reference": ref_p, "montant": montant, "date": dt_d, "designation": designation,
            "beneficiaire": beneficiaire, "cloture_ref": cloture_ref}


def annuler_paiement(conn, paiement_id, motif, user):
    """Annule un reçu une seule fois ; période clôturée réservée au Directeur. Ne commit pas."""
    try:
        pid = int(paiement_id)
    except (TypeError, ValueError):
        raise ValueError("Reçu non précisé.")
    row = conn.execute("SELECT id, numero_recu, date_paiement, annule, montant FROM paiements WHERE id = ?", (pid,)).fetchone()
    if not row:
        raise ValueError(f"Reçu introuvable (n° {pid}).")
    if int(row["annule"] or 0) == 1:
        raise ValueError(f"Le reçu {row['numero_recu']} est déjà annulé : il ne peut pas l'être une seconde fois.")
    motif = str(motif or "").strip() or "Erreur de saisie signalée"
    with NUMEROTATION_LOCK:
        cloture_ref = guard_closed_period(conn, user, row["date_paiement"], "Annulation du reçu")
        cur = conn.execute("UPDATE paiements SET annule = 1, motif_annulation = ? WHERE id = ? AND annule = 0", (motif, pid))
        if cur.rowcount != 1:
            raise ValueError(f"Le reçu {row['numero_recu']} est déjà annulé.")
    return {"id": pid, "numero_recu": row["numero_recu"], "montant": row["montant"], "motif": motif, "cloture_ref": cloture_ref}


# --------------------------------------------------------------------------------------------
# Exports Excel / CSV : aucune cellule ne doit s'exécuter comme formule
# --------------------------------------------------------------------------------------------
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def neutralize_workbook_formulas(wb):
    """
    Toute cellule interprétée comme formule (texte commençant par « = ») est reconvertie en TEXTE :
    un nom saisi « =HYPERLINK(...) » ou « =1+1 » s'affiche tel quel à l'ouverture dans Excel.
    Retourne le nombre de cellules neutralisées. (Les exports BIOLAB ne contiennent aucune formule légitime.)
    """
    n = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if cell.data_type == "f" or (isinstance(cell.value, str) and cell.value.startswith("=")):
                    val = cell.value
                    cell.value = None
                    cell.value = val
                    cell.data_type = "s"
                    n += 1
    return n


def csv_safe(value):
    """Valeur sûre pour un CSV ouvert dans Excel : préfixe « ' » devant = + - @ (sauf numéros de téléphone +226…)."""
    txt = "" if value is None else str(value)
    if txt.startswith(_FORMULA_PREFIXES):
        if txt.startswith("+") and txt[1:].replace(" ", "").isdigit():
            return txt
        if txt.startswith("-") and txt[1:].replace(" ", "").replace(",", "").replace(".", "").isdigit():
            return txt
        return "'" + txt
    return txt


# --------------------------------------------------------------------------------------------
# Effacements massifs (« Base vierge », « Remise à neuf ») : mot EFFACER + tout ou rien
# --------------------------------------------------------------------------------------------
MOT_CONFIRMATION_EFFACEMENT = "EFFACER"


def require_effacer_confirmation(body):
    mot = str((body or {}).get("confirmation") or "").strip().upper()
    if mot != MOT_CONFIRMATION_EFFACEMENT:
        raise ValueError("Opération irréversible : saisissez le mot EFFACER pour confirmer l'effacement.")
    return True


def existing_tables(conn, names):
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    present = {r[0] for r in rows}
    return [n for n in names if n in present]


def purge_tables_atomic(conn, tables):
    """
    Vide les tables EN UNE SEULE TRANSACTION : si une seule suppression échoue, TOUT est annulé
    (aucune base à moitié vidée). Lève RuntimeError avec un message clair. Ne commit pas en cas de succès
    (l'appelant ajoute son journal puis commit).
    """
    try:
        conn.commit()  # clôt toute transaction implicite antérieure (ex. sauvegarde préalable)
        conn.execute("BEGIN IMMEDIATE")
        counts = {}
        for t in tables:
            counts[t] = conn.execute(f"DELETE FROM {t}").rowcount
        return counts
    except Exception as exc:
        try:
            conn.rollback()
        except Exception:
            pass
        raise RuntimeError(f"Effacement interrompu et ANNULÉ (aucune donnée supprimée) : {exc}")
