# -*- coding: utf-8 -*-
"""
Serveur Web Local & API REST Sécurisée — COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO
100 % autonome hors-ligne (Python 3 standard + SQLite WAL + OpenPyXL).
Inclut : Authentification par profil (Directeur / Scolarité / Intendant),
Import Excel (.xlsx/.csv), Verrouillage de trimestre, Passage d'année & Sauvegardes atomiques.
"""
import io
import os
import re
import sys
import csv
import time
import json
import base64
import secrets
import sqlite3
import socket
import shutil
import tempfile
import mimetypes
import threading
import traceback
import subprocess
import webbrowser
import unicodedata
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, date
from http.cookies import SimpleCookie
from urllib.parse import urlparse, parse_qs
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

# Support 100 % hors-ligne : charge openpyxl depuis ./vendor si non installé sur le PC Windows
_VENDOR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
if os.path.isdir(_VENDOR_DIR) and _VENDOR_DIR not in sys.path:
    sys.path.append(_VENDOR_DIR)

from db_init import (
    init_db,
    get_connection,
    DB_PATH,
    BACKUP_DIR,
    hash_password,
    verify_password,
    round_school,
    calculate_age,
    format_date_naissance_fr,
    appreciation_for_grade,
    compute_conduite_label,
    mention_conseil,
    decision_annuelle,
    compute_diabo_subject_grade,
)
from core.database import run_versioned_migrations
from core.audit import (
    query_audit_history,
    build_technical_health_status,
    record_security_alert,
    list_active_security_alerts,
)
from core.authentication import (
    COOKIE_NAME,
    MIN_PASSWORD_LENGTH,
    validate_and_touch_session,
    check_login_rate_limit,
    record_login_attempt,
    build_secure_session_cookie,
    create_user_session,
)
from core.backup import (
    ensure_daily_automatic_backup,
    create_encrypted_backup_snapshot,
    decrypt_backup_bytes,
    encrypt_backup_bytes,
    verify_sqlite_backup_integrity,
    verify_backup_file,
    get_latest_backup_info,
    get_backup_passphrase,
    get_active_backup_passphrase,
    is_backup_encryption_active,
    set_backup_passphrase,
    clear_backup_passphrase,
    _NO_PASSPHRASE_OVERRIDE,
)
from core.permissions import PREVIEW_MODE, TRAINING_MODE, validate_origin_strict
from routes.registry import enforce_central_api_gate
from routes import auth_routes
from routes import petits_plus_routes
from routes import pilotage_routes  # v7.8 « Pilotage »
from core import pilotage as pilot_mod
from core.messages_fr import traduire_erreur, traduire_message  # v7.8 : erreurs toujours en français
from core import petits_plus as pp
from core import caisse as caisse_mod
from core import vie_scolaire_plus as vsp
from core import cahier_textes as ct
from core import rattrapage as rtg
from core import qr_pairing as qrp
from core.caisse import neutralize_workbook_formulas as _neutralize_formulas
from routes.sync_crypto import (
    sign_biolab_pack_secure,
    verify_biolab_pack_secure,
    strip_private_params,
    is_central_station,
    NON_IMPORTABLE_PARAM_KEYS,
)
from core.spaces_services import (
    build_student_school_history,
    compute_pedagogical_statistics,
    compute_financial_period_summary,
    list_financial_closures,
    create_financial_closure,
    list_archived_documents,
    get_archived_document_detail,
    archive_official_document,
    get_student_photos_map,
    save_or_delete_student_photo,
    build_conseil_et_palmares_classe,
)
from core.exams_parents_services import (
    build_examens_et_orientation,
    save_examens_et_orientation,
    list_vie_scolaire_et_campagnes,
    create_billet_vie_scolaire,
    build_diagnostic_mise_en_service,
    build_modele_rentree_xlsx,
    execute_bascule_base_vierge,
)
from core.nebula_engine import (
    is_client_ip_allowed,
    list_active_sessions,
    revoke_sessions,
    verify_sqlite_backup_integrity,
    restore_backup_into_live_db,
    build_nebula_notifications,
    run_global_omnibox_search,
    compute_pedagogical_control_report,
    preview_biolab_packages,
    list_readonly_archives,
    inspect_archive_readonly,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")


def _norm_login_key(s: str) -> str:
    """Normalise un nom d'utilisateur pour comparaison souple (sans accents ni casse)."""
    if not s:
        return ""
    txt = unicodedata.normalize("NFKD", str(s).strip())
    txt = "".join(ch for ch in txt if not unicodedata.combining(ch))
    return " ".join(txt.lower().replace(".", " ").split())


def detect_system_printers():
    """
    Détecte automatiquement les imprimantes installées sur le système (Windows WMI/Spooler ou Linux CUPS).
    """
    printers = []
    os_platform = "Windows" if os.name == "nt" else "Linux/POSIX"

    if os.name == "nt":
        try:
            ps_cmd = (
                "Get-CimInstance -ClassName Win32_Printer | "
                "Select-Object Name,Default,WorkOffline,PrinterStatus,PortName | "
                "ConvertTo-Json -Compress"
            )
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=4,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if proc.returncode == 0 and proc.stdout.strip():
                raw = json.loads(proc.stdout.strip())
                items = raw if isinstance(raw, list) else [raw]
                for it in items:
                    name = str(it.get("Name") or "").strip()
                    if not name or name.lower() in ("fax", "microsoft xps document writer", "onenote (desktop)"):
                        continue
                    offline = bool(it.get("WorkOffline"))
                    printers.append({
                        "name": name,
                        "default": bool(it.get("Default")),
                        "online": not offline,
                        "port": str(it.get("PortName") or "USB/Spooler"),
                        "type": "Virtuelle PDF" if "pdf" in name.lower() else "Physique / Spooler Windows",
                    })
        except Exception:
            pass
    else:
        lpstat_bin = shutil.which("lpstat")
        if lpstat_bin:
            try:
                proc_d = subprocess.run([lpstat_bin, "-d"], capture_output=True, text=True, timeout=3)
                default_name = ""
                if ":" in (proc_d.stdout or ""):
                    default_name = proc_d.stdout.split(":", 1)[1].strip()
                proc_p = subprocess.run([lpstat_bin, "-p"], capture_output=True, text=True, timeout=3)
                for line in (proc_p.stdout or "").splitlines():
                    parts = line.split()
                    if len(parts) >= 2 and parts[0] in ("printer", "imprimante"):
                        pname = parts[1]
                        online = "disabled" not in line.lower() and "désactiv" not in line.lower()
                        printers.append({
                            "name": pname,
                            "default": pname == default_name,
                            "online": online,
                            "port": "CUPS Local/USB",
                            "type": "Physique / CUPS",
                        })
            except Exception:
                pass

    physical = [p for p in printers if "pdf" not in p["name"].lower()]
    default_p = next((p["name"] for p in printers if p.get("default")), printers[0]["name"] if printers else "")
    return {
        "os_platform": os_platform,
        "auto_detected": len(physical) > 0 or len(printers) > 0,
        "physical_count": len(physical),
        "default_printer": default_p,
        "printers": printers,
    }


def _probe_printer_ip(ip_addr: str):
    """Teste rapidement les ports standards d'impression réseau (9100 JetDirect RAW / 631 IPP)."""
    for port, proto in ((9100, "JetDirect RAW 9100"), (631, "IPP / AirPrint 631")):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.30)
        try:
            if s.connect_ex((ip_addr, port)) == 0:
                return {
                    "name": f"Imprimante Réseau ({ip_addr})",
                    "default": False,
                    "online": True,
                    "port": f"{ip_addr}:{port}",
                    "type": proto,
                }
        except Exception:
            pass
        finally:
            s.close()
    return None


def search_printers_fallback(query_str: str = ""):
    """
    Recherche approfondie lorsque la détection automatique initiale n'a pas trouvé l'imprimante :
    1) Relance l'analyse du Spooler USB/Système,
    2) Sonde l'adresse IP ou le sous-réseau local (ports 9100 / 631) si renseigné ou détecté.
    """
    base = detect_system_printers()
    found = list(base["printers"])
    q = str(query_str or "").strip()

    ips_to_test = []
    refus_reseau = ""
    parts = q.split(".")
    if len(parts) == 4 and all(p.isdigit() and 0 <= int(p) <= 255 for p in parts):
        ips_to_test.append(q)
    elif len(parts) == 3 and all(p.isdigit() and 0 <= int(p) <= 255 for p in parts):
        prefix = ".".join(parts)
        ips_to_test = [f"{prefix}.{i}" for i in range(1, 255)]
    # v7.7 : sondage limité au réseau local privé du collège (aucune adresse Internet, ni locale/réservée)
    if ips_to_test and not all(is_private_lan_ipv4(ip) for ip in ips_to_test[:1] + ips_to_test[-1:]):
        refus_reseau = "Recherche limitée au réseau local privé (192.168.x.x, 10.x.x.x, 172.16-31.x.x)."
        ips_to_test = []

    if ips_to_test:
        with ThreadPoolExecutor(max_workers=24) as ex:
            for res in ex.map(_probe_printer_ip, ips_to_test):
                if res and not any(p["port"] == res["port"] for p in found):
                    found.append(res)

    if q and not ips_to_test:
        # Filtrer par nom ou conserver tout si recherche textuelle
        ql = q.lower()
        filtered = [p for p in found if ql in p["name"].lower() or ql in p["port"].lower()]
        if filtered:
            found = filtered

    default_p = next((p["name"] for p in found if p.get("default")), found[0]["name"] if found else "")
    return {
        "os_platform": base["os_platform"],
        "auto_detected": len(found) > 0,
        "default_printer": default_p,
        "printers": found,
        "searched_query": q,
        "refus_reseau": refus_reseau,
    }


def is_private_lan_ipv4(ip_str):
    """Vrai uniquement pour une adresse IPv4 privée RFC 1918 (réseau local), hors boucle locale et adresses réservées."""
    import ipaddress as _ipa
    try:
        ip = _ipa.ip_address(str(ip_str).strip())
    except ValueError:
        return False
    if ip.version != 4 or ip.is_loopback or ip.is_multicast or ip.is_unspecified or ip.is_link_local:
        return False
    return any(ip in _ipa.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def get_enriched_enseignants(conn):
    cur = conn.cursor()
    cur.execute(
        """SELECT e.*,
                  m1.nom AS matiere_1_nom, m1.code AS matiere_1_code,
                  m2.nom AS matiere_2_nom, m2.code AS matiere_2_code,
                  u.identifiant AS compte_identifiant, u.actif AS compte_actif
           FROM enseignants e
           LEFT JOIN matieres m1 ON m1.id = e.matiere_id_1
           LEFT JOIN matieres m2 ON m2.id = e.matiere_id_2
           LEFT JOIN utilisateurs u ON u.enseignant_id = e.id
           WHERE e.actif = 1
           ORDER BY e.nom_complet COLLATE NOCASE ASC"""
    )
    profs = [dict(r) for r in cur.fetchall()]
    for p in profs:
        cur.execute(
            """SELECT cm.id AS cm_id, cm.classe_id, c.nom AS classe_nom, c.salle,
                      cm.matiere_id, m.nom AS matiere_nom, m.code AS matiere_code,
                      cm.coefficient, cm.volume_horaire
               FROM classe_matieres cm
               JOIN classes c ON c.id = cm.classe_id
               JOIN matieres m ON m.id = cm.matiere_id
               WHERE cm.enseignant_id = ?
               ORDER BY c.ordre ASC, m.ordre ASC""",
            (p["id"],),
        )
        p["classes_tenues"] = [dict(x) for x in cur.fetchall()]
        cur.execute("SELECT COUNT(*) AS nb FROM emplois_du_temps WHERE enseignant_id = ?", (p["id"],))
        p["nb_creneaux_edt"] = cur.fetchone()["nb"]
    return profs


_REQUEST_CTX = threading.local()


def _current_client_ip():
    return getattr(_REQUEST_CTX, "client_ip", "") or ""


def log_audit(conn, utilisateur, action, details):
    """Journal d'audit enrichi (v7.4) : l'adresse IP source de la requête est enregistrée automatiquement."""
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        conn.execute(
            "INSERT INTO journal_audit (horodatage, utilisateur, action, details, ip_source) VALUES (?, ?, ?, ?, ?)",
            (now_s, utilisateur or "Système", action, details, _current_client_ip()),
        )
    except sqlite3.OperationalError:
        conn.execute(
            "INSERT INTO journal_audit (horodatage, utilisateur, action, details) VALUES (?, ?, ?, ?)",
            (now_s, utilisateur or "Système", action, details),
        )


def get_params_dict(conn):
    cur = conn.cursor()
    cur.execute("SELECT cle, valeur FROM parametres")
    out = {r["cle"]: r["valeur"] for r in cur.fetchall()}
    try:
        out["catalogue_frais_annexes_parsed"] = json.loads(out.get("catalogue_frais_annexes", "[]"))
    except Exception:
        out["catalogue_frais_annexes_parsed"] = []
    return out


def get_ref_year(params):
    try:
        return int(str(params.get("annee_scolaire", "2026-2027"))[:4])
    except Exception:
        return 2026


def is_trimester_locked(conn, classe_id, trimestre):
    cur = conn.cursor()
    cur.execute(
        "SELECT verrouille, verrouille_par, verrouille_le FROM trimestres_verrouilles WHERE classe_id = ? AND trimestre = ?",
        (int(classe_id), int(trimestre)),
    )
    r = cur.fetchone()
    if r and int(r["verrouille"]):
        return True, r["verrouille_par"], r["verrouille_le"]
    return False, "", ""


def create_consistent_db_backup_bytes(src_conn):
    """Crée une copie SQLite atomique 100 % cohérente (même en mode WAL actif)."""
    fd, tmp_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        dst_conn = sqlite3.connect(tmp_path)
        src_conn.backup(dst_conn)
        dst_conn.execute("PRAGMA journal_mode=DELETE;")
        dst_conn.commit()
        dst_conn.close()
        with open(tmp_path, "rb") as f:
            return f.read()
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def save_local_backup(src_conn, label="auto", passphrase=_NO_PASSPHRASE_OVERRIDE):
    """Crée une sauvegarde locale horodatée. Si une phrase de chiffrement automatique est configurée
    par le Directeur (ou explicitement fournie via `passphrase`), le fichier est chiffré (.biolab_enc) ;
    sinon il reste en clair (.db) comme avant. S'applique à toute sauvegarde passant par cette fonction :
    manuelle, avant clôture d'année, avant remise à neuf, et secours avant restauration."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_lbl = "".join(ch for ch in label if ch.isalnum() or ch in ("-", "_"))[:24] or "auto"
    pwd = get_active_backup_passphrase(src_conn) if passphrase is _NO_PASSPHRASE_OVERRIDE else str(passphrase or "")
    raw = create_consistent_db_backup_bytes(src_conn)
    if pwd:
        fname = f"Sauvegarde_CEG_Diabo_{stamp}_{safe_lbl}.biolab_enc"
        payload = encrypt_backup_bytes(raw, pwd)
    else:
        fname = f"Sauvegarde_CEG_Diabo_{stamp}_{safe_lbl}.db"
        payload = raw
    fpath = os.path.join(BACKUP_DIR, fname)
    with open(fpath, "wb") as f:
        f.write(payload)
    return fname, len(payload)


def compute_ranks(items, key="moyenne", feminine_key="sexe"):
    """Calcule les rangs scolaires francophones avec gestion exacte des ex-æquo."""
    valid = [it for it in items if it.get(key) is not None]
    invalid = [it for it in items if it.get(key) is None]
    valid.sort(key=lambda x: x[key], reverse=True)

    n = len(valid)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(valid[j + 1][key] - valid[i][key]) < 1e-6:
            j += 1
        rank_num = i + 1
        is_tie = (j > i)
        for k in range(i, j + 1):
            sexe = valid[k].get(feminine_key, "M")
            base = ("1ère" if sexe == "F" else "1er") if rank_num == 1 else f"{rank_num}e"
            valid[k]["rang_num"] = rank_num
            valid[k]["rang_label"] = f"{base} ex" if is_tie else base
        i = j + 1

    for it in invalid:
        it["rang_num"] = None
        it["rang_label"] = "—"


def compute_class_bulletins(conn, classe_id, trimestre):
    """
    Calcule l'ensemble des bulletins officiels d'une classe pour un trimestre donné :
    - Calcul des moyennes par matière en arrière-plan (Devoirs + Compo selon la règle Diabo)
    - Sur le bulletin : Disciplines | Moyenne /20 | Coef. | Note pondérée | Appréciation | Professeur | Signature
    - La Conduite N'EST PAS une matière : affichée au-dessus de Distinction / Conseil de classe ('Bonne' par défaut)
    - Appréciation générale stricte : Faible, Insuffisant, Passable, Bien, Très bien
    - Moyenne annuelle par défaut : (T1 + T2 + T3) / 3
    """
    params = get_params_dict(conn)
    ref_year = get_ref_year(params)
    formule_annuelle = params.get("formule_annuelle", "SOMME_DIV_3")

    cur = conn.cursor()
    cur.execute(
        """SELECT c.*, e.nom_complet AS pp_nom
           FROM classes c
           LEFT JOIN enseignants e ON e.id = c.prof_principal_id
           WHERE c.id = ?""",
        (classe_id,),
    )
    classe = cur.fetchone()
    if not classe:
        return None
    classe_dict = dict(classe)

    heures_par_jour_absence = int(params.get("heures_par_jour_absence", 8) or 8)

    cur.execute(
        """SELECT cm.matiere_id, cm.coefficient, cm.volume_horaire,
                  m.code, m.nom AS matiere_nom, m.ordre, m.categorie,
                  ens.nom_complet AS prof_nom
           FROM classe_matieres cm
           JOIN matieres m ON m.id = cm.matiere_id
           LEFT JOIN enseignants ens ON ens.id = cm.enseignant_id
           WHERE cm.classe_id = ?
           ORDER BY m.ordre ASC, m.nom ASC""",
        (classe_id,),
    )
    matieres = [dict(r) for r in cur.fetchall()]

    cur.execute(
        "SELECT * FROM eleves WHERE classe_id = ? AND statut_actif = 'Actif' ORDER BY nom COLLATE NOCASE ASC, prenom COLLATE NOCASE ASC",
        (classe_id,),
    )
    eleves = []
    for r in cur.fetchall():
        d = dict(r)
        d["date_naissance_fr"] = format_date_naissance_fr(d.get("date_naissance"))
        eleves.append(d)

    def _compute_single_trimester_map(t_num):
        cur.execute(
            "SELECT matiere_id, nb_devoirs, has_compo, verrouille FROM config_eval_trimestre WHERE classe_id = ? AND trimestre = ?",
            (classe_id, t_num),
        )
        cfg_map = {r["matiere_id"]: dict(r) for r in cur.fetchall()}

        cur.execute(
            "SELECT * FROM notes WHERE classe_id = ? AND trimestre = ?",
            (classe_id, t_num),
        )
        notes_map = {(r["eleve_id"], r["matiere_id"]): dict(r) for r in cur.fetchall()}

        cur.execute(
            """SELECT vs.* FROM vie_scolaire vs
               JOIN eleves el ON el.id = vs.eleve_id
               WHERE el.classe_id = ? AND vs.trimestre = ?""",
            (classe_id, t_num),
        )
        vs_map = {r["eleve_id"]: dict(r) for r in cur.fetchall()}

        eleve_lines = {el["id"]: [] for el in eleves}

        for m in matieres:
            mid = m["matiere_id"]
            cfg = cfg_map.get(mid, {"nb_devoirs": 2, "has_compo": 1, "verrouille": 0})
            for el in eleves:
                eid = el["id"]
                nrow = notes_map.get((eid, mid), {})
                calc = compute_diabo_subject_grade(
                    nrow.get("devoir1", ""),
                    nrow.get("devoir2", ""),
                    nrow.get("devoir3", ""),
                    nrow.get("composition", ""),
                    nb_devoirs=cfg["nb_devoirs"],
                    has_compo=cfg["has_compo"],
                    is_dispense=nrow.get("dispense", 0),
                )
                moy_m = calc["moy_trim"]
                coef = int(m["coefficient"])
                pts = round_school(moy_m * coef) if moy_m is not None else None
                entry = {
                    "eleve_id": eid,
                    "sexe": el["sexe"],
                    "matiere_id": mid,
                    "matiere_code": m["code"],
                    "matiere_nom": m["matiere_nom"],
                    "categorie": m["categorie"] or "Générale",
                    "prof_nom": m["prof_nom"] or "—",
                    "nb_devoirs": cfg["nb_devoirs"],
                    "has_compo": cfg["has_compo"],
                    "status": calc["status"],
                    "moy_devoirs": calc["moy_devoirs"],
                    "compo_num": calc["compo_num"],
                    "moyenne": moy_m,
                    "coefficient": coef,
                    "points": pts,
                    "appreciation": nrow.get("appreciation_perso") or (
                        "Dispensé(e)" if calc["status"] == "DISP"
                        else ("Absent(e) justifié(e)" if calc["status"] == "AJ_TOTAL" else appreciation_for_grade(moy_m))
                    ),
                    "detail_calcul": calc["detail"],
                }
                eleve_lines[eid].append(entry)

        def _bilan_categorie(lines, cat):
            ls = [l for l in lines if l["categorie"] == cat and l["moyenne"] is not None and l["status"] in ("OK", "PROVISOIRE")]
            tc = sum(l["coefficient"] for l in ls)
            tp = sum(l["points"] for l in ls)
            return {
                "nb_matieres": len(ls),
                "total_coef": tc,
                "total_points": round_school(tp) if tc > 0 else None,
                "moyenne": round_school(tp / tc) if tc > 0 else None,
            }

        syntheses = []
        for el in eleves:
            eid = el["id"]
            vs = vs_map.get(eid, {
                "absences_justifiees_h": 0,
                "absences_non_justifiees_h": 0,
                "retards": 0,
                "conduite_statut": "RAS",
                "sanctions": "",
                "observations_pp": "",
            })
            total_coef = 0
            total_pts = 0.0
            nb_matieres_eval = 0
            lines = list(eleve_lines[eid])

            for ln in lines:
                if ln["moyenne"] is not None and ln["status"] in ("OK", "PROVISOIRE"):
                    total_coef += ln["coefficient"]
                    total_pts += ln["points"]
                    nb_matieres_eval += 1

            moy_brute = round_school(total_pts / total_coef) if total_coef > 0 and nb_matieres_eval > 0 else None

            retrait_abs_jours, retrait_abs_pts = vsp.retrait_absences(
                vs.get("absences_non_justifiees_h", 0), heures_par_jour_absence
            )
            retrait_indiscipline_pts = vsp.retrait_indiscipline(conn, eid, t_num)
            total_retraits = round_school(retrait_abs_pts + retrait_indiscipline_pts) or 0.0
            if total_coef > 0 and moy_brute is not None:
                total_pts_definitif = max(0.0, total_pts - total_retraits)
                moy_definitive = round_school(total_pts_definitif / total_coef)
            else:
                total_pts_definitif = None
                moy_definitive = None

            conduite_lbl = compute_conduite_label(vs)

            syntheses.append({
                "eleve": el,
                "eleve_id": eid,
                "sexe": el["sexe"],
                "lignes": lines,
                "total_coef": total_coef,
                "total_points_brut": round_school(total_pts) if total_coef > 0 else None,
                "retrait_absences_jours": retrait_abs_jours,
                "retrait_absences_pts": retrait_abs_pts,
                "retrait_indiscipline_pts": retrait_indiscipline_pts,
                "total_points": round_school(total_pts_definitif) if total_pts_definitif is not None else None,
                "moyenne_brute": moy_brute,
                "moyenne": moy_definitive,
                "vie_scolaire": vs,
                "conduite": conduite_lbl,
                "mention": mention_conseil(moy_definitive, conduite_lbl),
                "appreciation_generale": appreciation_for_grade(moy_definitive),
                "bilan_litteraire": _bilan_categorie(lines, "Littéraire"),
                "bilan_scientifique": _bilan_categorie(lines, "Scientifique"),
            })

        compute_ranks(syntheses, key="moyenne", feminine_key="sexe")
        valid_avgs = [s["moyenne"] for s in syntheses if s["moyenne"] is not None]
        stats_classe = {
            "effectif": len(eleves),
            "evalues": len(valid_avgs),
            "moyenne_classe": round_school(sum(valid_avgs) / len(valid_avgs)) if valid_avgs else None,
            "moyenne_max": max(valid_avgs) if valid_avgs else None,
            "moyenne_min": min(valid_avgs) if valid_avgs else None,
            "nb_moyenne_10": sum(1 for a in valid_avgs if a >= 10.0),
            "taux_reussite": round_school(100.0 * sum(1 for a in valid_avgs if a >= 10.0) / len(valid_avgs)) if valid_avgs else 0.0,
        }
        return syntheses, stats_classe

    t_int = int(trimestre)
    main_syntheses, main_stats = _compute_single_trimester_map(t_int)

    other_maps = {}
    for other_t in (1, 2, 3):
        if other_t == t_int:
            other_maps[other_t] = {s["eleve_id"]: s["moyenne"] for s in main_syntheses}
        else:
            syn_o, _ = _compute_single_trimester_map(other_t)
            other_maps[other_t] = {s["eleve_id"]: s["moyenne"] for s in syn_o}

    for s in main_syntheses:
        eid = s["eleve_id"]
        m1 = other_maps[1].get(eid)
        m2 = other_maps[2].get(eid)
        m3 = other_maps[3].get(eid)
        s["moy_t1"] = m1
        s["moy_t2"] = m2
        s["moy_t3"] = m3

        if m1 is not None and m2 is not None and m3 is not None:
            if formule_annuelle == "POND_T3_DOUBLE":
                m_ann = round_school((m1 + m2 + 2.0 * m3) / 4.0)
                formule_txt = "(T1 + T2 + 2×T3) / 4"
            else:
                m_ann = round_school((m1 + m2 + m3) / 3.0)
                formule_txt = "(T1 + T2 + T3) / 3"
        else:
            m_ann = None
            formule_txt = "(T1 + T2 + T3) / 3" if formule_annuelle != "POND_T3_DOUBLE" else "(T1 + T2 + 2×T3) / 4"

        s["moyenne_annuelle"] = m_ann
        s["formule_annuelle_label"] = formule_txt
        s["decision_conseil"] = decision_annuelle(m_ann)

    ann_rank_list = [{"id": s["eleve_id"], "moyenne": s["moyenne_annuelle"], "sexe": s["sexe"]} for s in main_syntheses]
    compute_ranks(ann_rank_list, key="moyenne", feminine_key="sexe")
    ann_rank_map = {x["id"]: x["rang_label"] for x in ann_rank_list}
    for s in main_syntheses:
        s["rang_annuel_label"] = ann_rank_map.get(s["eleve_id"], "—")

    locked, locked_by, locked_at = is_trimester_locked(conn, classe_id, t_int)
    return {
        "classe": classe_dict,
        "trimestre": t_int,
        "trimestre_verrouille": locked,
        "verrouille_par": locked_by,
        "verrouille_le": locked_at,
        "parametres": strip_private_params(params),
        "stats_classe": main_stats,
        "bulletins": main_syntheses,
    }


def generate_excel_eleves(conn):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    params = get_params_dict(conn)
    ref_year = get_ref_year(params)

    wb = Workbook()
    ws = wb.active
    ws.title = "Élèves CEG Diabo"

    headers = [
        "Matricule", "IUE", "Nom", "Prénom(s)", "Date de naissance", "Lieu de naissance", "Sexe",
        "Classe", "Cycle", "Statut Pédagogique", "Régime", "EDI", "Parent / Tuteur",
        "Téléphone Parent", "Localité", "Total Dû (FCFA)", "Total Payé (FCFA)", "Reste à Payer (FCFA)", "Situation", "Statut"
    ]
    ws.append(headers)
    header_fill = PatternFill("solid", fgColor="1B365D")
    header_font = Font(bold=True, color="FFFFFF")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    cur = conn.cursor()
    cur.execute(
        """SELECT e.*, c.nom AS classe_nom, c.cycle,
                  COALESCE((SELECT SUM(p.montant) FROM paiements p WHERE p.eleve_id = e.id AND p.annule = 0), 0) AS total_paye
           FROM eleves e
           JOIN classes c ON c.id = e.classe_id
           ORDER BY c.ordre ASC, e.nom COLLATE NOCASE ASC, e.prenom COLLATE NOCASE ASC"""
    )
    for r in cur.fetchall():
        reste = max(0, int(r["total_frais_du"]) - int(r["total_paye"]))
        situation_fin = "À jour" if reste <= 0 else "Non à jour"
        ws.append([
            r["matricule"], r["iue"], r["nom"], r["prenom"], format_date_naissance_fr(r["date_naissance"]),
            r["lieu_naissance"], r["sexe"], r["classe_nom"], r["cycle"],
            r["statut_pedagogique"], r["regime_tarifaire"], "Oui" if r["est_edi"] else "Non",
            r["parent_nom"], r["parent_telephone"], r["parent_localite"],
            int(r["total_frais_du"]), int(r["total_paye"]), reste, situation_fin, r["statut_actif"]
        ])

    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 34)

    buf = io.BytesIO()
    _neutralize_formulas(wb)  # v7.7 : aucune formule exécutable (nom commençant par « = »)
    wb.save(buf)
    return buf.getvalue()


def generate_modele_import_excel(conn):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = Workbook()
    ws = wb.active
    ws.title = "Modele_Import_CEG_Diabo"

    headers = [
        "Nom", "Prénom(s)", "Sexe", "Date Naissance", "Lieu Naissance",
        "Classe", "IUE", "Régime", "Redoublant", "EDI",
        "Nom Parent", "Téléphone Parent", "Localité"
    ]
    ws.append(headers)
    header_fill = PatternFill("solid", fgColor="1E40AF")
    header_font = Font(bold=True, color="FFFFFF")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    # Deux lignes d'exemple prêtes à adapter ou remplacer
    ws.append(["ZIDA", "Aminata", "F", "2014-05-12", "Diabo", "6ème A", "BF-IUE-95001", "Affecté État", "Non", "Non", "ZIDA Issaka", "+226 70 12 34 56", "Diabo Secteur 1"])
    ws.append(["NADINGA", "Yempabou", "M", "2010-09-22", "Tangaye", "3ème A", "BF-IUE-95002", "Recruté Complémentaire", "Oui", "Non", "NADINGA Paul", "+226 76 45 67 89", "Tangaye"])

    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 5, 30)

    buf = io.BytesIO()
    _neutralize_formulas(wb)  # v7.7 : aucune formule exécutable (nom commençant par « = »)
    wb.save(buf)
    return buf.getvalue()


def normalize_class_key(s):
    if not s:
        return ""
    txt = str(s).strip().lower()
    txt = txt.replace("6e ", "6ème ").replace("5e ", "5ème ").replace("4e ", "4ème ").replace("3e ", "3ème ")
    txt = txt.replace("1ere ", "1ère ").replace("terminale ", "tle ")
    return " ".join(txt.split())


def import_eleves_from_spreadsheet(conn, filename, raw_bytes, default_classe_id, actor_name, dry_run=False):
    params = get_params_dict(conn)
    annee_debut = params.get("annee_scolaire", "2026-2027")[:4]
    catalogue = params.get("catalogue_frais_annexes_parsed", [])

    cur = conn.cursor()
    cur.execute("SELECT * FROM classes ORDER BY ordre ASC")
    classes_rows = [dict(r) for r in cur.fetchall()]
    class_by_norm = {normalize_class_key(c["nom"]): c for c in classes_rows}
    class_by_id = {c["id"]: c for c in classes_rows}

    # Lecture des lignes (.xlsx ou .csv)
    rows_data = []
    fname_low = str(filename or "").lower()
    if fname_low.endswith(".csv"):
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1")
        delim = ";" if text.count(";") >= text.count(",") else ","
        reader = csv.reader(io.StringIO(text), delimiter=delim)
        rows_data = list(reader)
    else:
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(raw_bytes), data_only=True)
        ws = wb["2_ELEVES_A_IMPORTER"] if "2_ELEVES_A_IMPORTER" in wb.sheetnames else wb.active
        for row in ws.iter_rows(values_only=True):
            rows_data.append(list(row))

    if len(rows_data) < 2:
        return {"imported": 0, "skipped": 0, "details": ["Le fichier ne contient aucune ligne d'élève sous l'en-tête."]}

    header_raw = [str(c or "").strip().lower() for c in rows_data[0]]

    def find_col(*keywords):
        for idx, h in enumerate(header_raw):
            if any(k in h for k in keywords):
                return idx
        return None

    col_nom = find_col("nom") if find_col("nom") is not None else 0
    # Éviter de confondre "nom parent" avec "nom"
    for idx, h in enumerate(header_raw):
        if h in ("nom", "nom de famille", "nom élève", "nom eleve"):
            col_nom = idx
            break
    col_prenom = find_col("prénom", "prenom")
    if col_prenom is None:
        col_prenom = 1
    col_sexe = find_col("sexe", "genre")
    col_dnaiss = find_col("naissance", "date")
    col_lieu = find_col("lieu")
    col_classe = find_col("classe")
    col_iue = find_col("iue", "matricule national")
    col_regime = find_col("régime", "regime", "statut tarif")
    col_redoub = find_col("redoublant")
    col_edi = find_col("edi", "déplacé", "deplace")
    col_parent = find_col("parent", "tuteur")
    col_tel = find_col("tél", "tel", "contact")
    col_loc = find_col("localité", "localite", "village", "secteur")

    def cell_str(r, idx, default=""):
        if idx is None or idx >= len(r) or r[idx] is None:
            return default
        val = r[idx]
        if isinstance(val, (datetime, date)):
            return val.strftime("%Y-%m-%d")
        return str(val).strip()

    cur.execute("SELECT iue FROM eleves WHERE iue != ''")
    existing_iues = {r["iue"].strip().upper() for r in cur.fetchall() if r["iue"]}
    # v7.7 : détection des doublons SANS IUE (nom + prénom + date de naissance), dans la base et dans le fichier
    cur.execute("SELECT nom, prenom, date_naissance FROM eleves")
    existing_keys = {_student_identity_key(r["nom"], r["prenom"], r["date_naissance"]) for r in cur.fetchall()}
    reserved_matricules = set()

    imported = 0
    skipped = 0
    notes_import = []
    avertissements = []
    lignes_detail = []
    today_str = datetime.now().strftime("%Y-%m-%d")

    for r_idx, row in enumerate(rows_data[1:], start=2):
        nom = cell_str(row, col_nom).upper()
        prenom = cell_str(row, col_prenom)
        if not nom and not prenom:
            continue
        if not nom or not prenom:
            skipped += 1
            notes_import.append(f"Ligne {r_idx} ignorée (Nom ou Prénom manquant).")
            lignes_detail.append({"ligne": r_idx, "nom": nom, "prenom": prenom, "statut": "erreur", "message": "Nom ou prénom manquant"})
            continue

        iue_val = cell_str(row, col_iue)
        if iue_val and iue_val.upper() in existing_iues:
            skipped += 1
            notes_import.append(f"Ligne {r_idx} ignorée (IUE {iue_val} déjà présent).")
            lignes_detail.append({"ligne": r_idx, "nom": nom, "prenom": prenom, "statut": "doublon", "message": f"IUE {iue_val} déjà présent"})
            continue

        dnaiss_raw = cell_str(row, col_dnaiss, "")
        dnaiss = _normalize_import_date(dnaiss_raw)
        ligne_avertissements = []
        if dnaiss_raw and not dnaiss:
            ligne_avertissements.append(f"date de naissance illisible « {dnaiss_raw} »")
            avertissements.append(f"Ligne {r_idx} ({nom} {prenom}) : date de naissance illisible « {dnaiss_raw} » — laissée vide, à compléter.")

        ident_key = _student_identity_key(nom, prenom, dnaiss)
        if not iue_val and ident_key in existing_keys:
            skipped += 1
            notes_import.append(f"Ligne {r_idx} ignorée ({nom} {prenom}{' né(e) le ' + dnaiss if dnaiss else ''} : élève déjà inscrit, doublon probable).")
            lignes_detail.append({"ligne": r_idx, "nom": nom, "prenom": prenom, "statut": "doublon", "message": "Élève déjà inscrit ou en doublon dans le fichier"})
            continue

        raw_cl = cell_str(row, col_classe)
        target_cl = class_by_norm.get(normalize_class_key(raw_cl))
        if not target_cl:
            fallback_cl = class_by_id.get(int(default_classe_id)) if default_classe_id else None
            if not fallback_cl:
                fallback_cl = classes_rows[0]
            if raw_cl:
                ligne_avertissements.append(f"classe inconnue « {raw_cl} », placé(e) en {fallback_cl['nom']}")
                avertissements.append(f"Ligne {r_idx} ({nom} {prenom}) : classe inconnue « {raw_cl} » — élève placé en {fallback_cl['nom']}, à vérifier.")
            else:
                ligne_avertissements.append(f"classe non renseignée, placé(e) en {fallback_cl['nom']}")
                avertissements.append(f"Ligne {r_idx} ({nom} {prenom}) : classe non renseignée — élève placé en {fallback_cl['nom']}.")
            target_cl = fallback_cl

        sexe_raw = cell_str(row, col_sexe, "M").upper()
        sexe = "F" if sexe_raw.startswith("F") else "M"

        lieu = cell_str(row, col_lieu, "Diabo") or "Diabo"
        reg_raw = cell_str(row, col_regime, "Affecté État")
        if "recrut" in reg_raw.lower() or "compl" in reg_raw.lower():
            regime = "Recruté Complémentaire"
        elif "bours" in reg_raw.lower() or "exon" in reg_raw.lower():
            regime = "Boursier"
        else:
            regime = "Affecté État"

        red_raw = cell_str(row, col_redoub, "Non").lower()
        statut_peda = "Redoublant" if red_raw in ("oui", "o", "1", "redoublant", "r") else "Nouveau"
        edi_raw = cell_str(row, col_edi, "Non").lower()
        est_edi = 1 if edi_raw in ("oui", "o", "1", "edi") else 0

        base_frais = int(target_cl["frais_scolarite"] or 8000)
        frais_scol = 0 if regime == "Boursier" else (base_frais * 2 if regime == "Recruté Complémentaire" else base_frais)

        is_exam_class = ("3" in target_cl["nom"]) or ("tle" in target_cl["nom"].lower()) or ("term" in target_cl["nom"].lower())
        annexes_el = []
        for f in catalogue:
            if f.get("defaut") or (is_exam_class and f.get("code") == "EXAMEN"):
                annexes_el.append({"code": f.get("code", ""), "designation": f["designation"], "montant": int(f["montant"])})
        total_du = frais_scol + sum(x["montant"] for x in annexes_el)

        matricule = caisse_mod.next_matricule(conn, annee_debut, reserved_matricules)

        if not dry_run:
            cur.execute(
                """INSERT INTO eleves (
                    matricule, iue, nom, prenom, sexe, date_naissance, lieu_naissance, classe_id,
                    statut_pedagogique, regime_tarifaire, est_edi, parent_nom, parent_telephone,
                    parent_localite, date_inscription, frais_scolarite_du, frais_annexes_json, total_frais_du
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    matricule,
                    iue_val,
                    nom,
                    prenom,
                    sexe,
                    dnaiss,
                    lieu,
                    target_cl["id"],
                    statut_peda,
                    regime,
                    est_edi,
                    cell_str(row, col_parent, ""),
                    cell_str(row, col_tel, ""),
                    cell_str(row, col_loc, "Diabo") or "Diabo",
                    today_str,
                    frais_scol,
                    json.dumps(annexes_el, ensure_ascii=False),
                    total_du,
                ),
            )
        if iue_val:
            existing_iues.add(iue_val.upper())
        existing_keys.add(ident_key)
        imported += 1
        lignes_detail.append({
            "ligne": r_idx, "nom": nom, "prenom": prenom, "classe": target_cl["nom"],
            "matricule": matricule, "statut": "valide",
            "message": "; ".join(ligne_avertissements),
        })

    if not dry_run:
        log_audit(conn, actor_name, "IMPORT_EXCEL_ELEVES",
                  f"Importation fichier '{filename}' : {imported} élève(s) inscrit(s), {skipped} ignoré(s), {len(avertissements)} avertissement(s).")
        conn.commit()

    nb_valides = sum(1 for l in lignes_detail if l["statut"] == "valide")
    nb_doublons = sum(1 for l in lignes_detail if l["statut"] == "doublon")
    nb_erreurs = sum(1 for l in lignes_detail if l["statut"] == "erreur")
    return {"imported": imported, "skipped": skipped, "avertissements": avertissements[:200],
            "nb_avertissements": len(avertissements),
            "details": (notes_import + avertissements)[:60],
            "lignes": lignes_detail[:500],
            "resume": {"valides": nb_valides, "doublons": nb_doublons, "erreurs": nb_erreurs, "total_lignes": len(lignes_detail)},
            "dry_run": dry_run}


def _student_identity_key(nom, prenom, date_naissance):
    """Clé d'identité d'un élève sans IUE : NOM + prénom (sans accents ni casse) + date de naissance."""
    def norm(x):
        t = unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode("ascii")
        return " ".join(t.upper().replace("-", " ").split())
    return (norm(nom), norm(prenom), str(date_naissance or "").strip()[:10])


def _normalize_import_date(raw):
    """Convertit JJ/MM/AAAA, JJ-MM-AAAA, JJ.MM.AAAA ou AAAA-MM-JJ en AAAA-MM-JJ ; '' si illisible ou inexistante."""
    txt = str(raw or "").strip()
    if not txt:
        return ""
    txt = txt.split(" ")[0].split("T")[0]
    cand = None
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", txt)
    if m:
        cand = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    else:
        m = re.match(r"^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})$", txt)
        if m:
            cand = (int(m.group(3)), int(m.group(2)), int(m.group(1)))
    if not cand:
        return ""
    try:
        d = date(*cand)
    except ValueError:
        return ""
    if d.year < 1950 or d > date.today():
        return ""
    return d.strftime("%Y-%m-%d")


def compute_promotion_simulation(conn):
    """Simule les décisions de fin d'année pour toutes les classes selon la formule annuelle."""
    cur = conn.cursor()
    cur.execute("SELECT * FROM classes ORDER BY ordre ASC")
    classes = [dict(r) for r in cur.fetchall()]

    # Déterminer la classe supérieure logique par niveau
    next_level_map = {
        "6ème": "5ème",
        "5ème": "4ème",
        "4ème": "3ème",
        "3ème": "2nde",
        "2nde": "1ère",
        "1ère": "Terminale",
        "Terminale": "DIPLOME",
    }
    first_by_niveau = {}
    for c in classes:
        if c["niveau"] not in first_by_niveau:
            first_by_niveau[c["niveau"]] = c

    recap_classes = []
    decisions_eleves = []

    for c in classes:
        bul_data = compute_class_bulletins(conn, c["id"], 3)
        nxt_niv = next_level_map.get(c["niveau"], "DIPLOME")
        nxt_cl = first_by_niveau.get(nxt_niv) if nxt_niv != "DIPLOME" else None

        nb_admis = 0
        nb_redouble = 0
        nb_exclu = 0
        nb_incomplet = 0

        for b in bul_data["bulletins"]:
            # Si les 3 trimestres sont saisis, on utilise moyenne_annuelle ; sinon moyenne disponible à titre indicatif
            m_ref = b["moyenne_annuelle"]
            complet = (m_ref is not None)
            if m_ref is None:
                avail = [x for x in (b["moy_t1"], b["moy_t2"], b["moy_t3"]) if x is not None]
                m_ref = round_school(sum(avail) / len(avail)) if avail else None
                nb_incomplet += 1

            if m_ref is None:
                action = "MAINTENIR"
                action_label = "Notes incomplètes (Maintenu)"
            elif m_ref >= 10.0:
                nb_admis += 1
                if nxt_niv == "DIPLOME":
                    action = "DIPLOME"
                    action_label = "Fin de cycle / Diplômé"
                elif nxt_cl:
                    action = "PROMOUVOIR"
                    action_label = f"Admis(e) en {nxt_cl['nom']}"
                else:
                    action = "MAINTENIR"
                    action_label = "Admis(e) (Classe sup. à créer)"
            elif m_ref >= 7.0:
                nb_redouble += 1
                action = "REDOUBLER"
                action_label = f"Redouble {c['nom']}"
            else:
                nb_exclu += 1
                action = "EXCLURE"
                action_label = "Exclusion (< 7/20)"

            decisions_eleves.append({
                "eleve_id": b["eleve_id"],
                "matricule": b["eleve"]["matricule"],
                "nom_prenoms": f"{b['eleve']['nom']} {b['eleve']['prenom']}",
                "classe_actuelle_id": c["id"],
                "classe_actuelle": c["nom"],
                "moyenne_reference": m_ref,
                "annuel_complet": complet,
                "action": action,
                "cible_classe_id": nxt_cl["id"] if (action == "PROMOUVOIR" and nxt_cl) else c["id"],
                "action_label": action_label,
            })

        recap_classes.append({
            "classe_id": c["id"],
            "classe_nom": c["nom"],
            "effectif": len(bul_data["bulletins"]),
            "admis": nb_admis,
            "redoublants": nb_redouble,
            "exclus": nb_exclu,
            "incomplets": nb_incomplet,
            "classe_cible": "Sortie / BAC" if nxt_niv == "DIPLOME" else (nxt_cl["nom"] if nxt_cl else "—"),
        })

    return {"recap_classes": recap_classes, "eleves": decisions_eleves}


# ==============================================================================
# MOTEUR DE SYNCHRONISATION HORS-LIGNE & WI-FI LOCAL (TRAVAIL À DOMICILE ↔ COLLÈGE)
# ==============================================================================
# v7.4 : plus AUCUNE clé HMAC en dur. Secret maître aléatoire par établissement (parametres.sync_master_secret)
# et clés personnelles dérivées par enseignant — voir routes/sync_crypto.py


def _ensure_sync_table(conn):
    conn.execute(
        """CREATE TABLE IF NOT EXISTS journal_synchronisations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            horodatage TEXT NOT NULL,
            auteur_nom TEXT NOT NULL,
            auteur_role TEXT NOT NULL,
            canal TEXT NOT NULL,
            nb_notes_maj INTEGER DEFAULT 0,
            nb_autres_maj INTEGER DEFAULT 0,
            details TEXT DEFAULT '',
            importe_par TEXT DEFAULT ''
        )"""
    )


def get_local_lan_ips():
    """Détecte toutes les adresses IPv4 locales (Wi-Fi / Ethernet / Partage de connexion) sans aucun besoin d'Internet."""
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.2)
        s.connect(("10.255.255.255", 1))
        ip0 = s.getsockname()[0]
        s.close()
        if ip0 and not ip0.startswith("127.") and not ip0.startswith("169.254."):
            ips.append(ip0)
    except Exception:
        pass

    try:
        _, _, host_ips = socket.gethostbyname_ex(socket.gethostname())
        for hip in host_ips:
            if hip and not hip.startswith("127.") and not hip.startswith("169.254.") and hip not in ips:
                ips.append(hip)
    except Exception:
        pass

    if os.name == "nt":
        try:
            out = subprocess.check_output(["ipconfig"], stderr=subprocess.DEVNULL, timeout=3).decode("cp850", errors="ignore")
            for m in re.findall(r"(\d{1,3}(?:\.\d{1,3}){3})", out):
                if (m.startswith("192.168.") or m.startswith("10.") or m.startswith("172.")) and not m.endswith(".255") and not m.endswith(".1") or m in ips:
                    if m not in ips and not m.startswith("127.") and not m.endswith(".255") and not m.startswith("255."):
                        ips.append(m)
        except Exception:
            pass
    return ips[:5]


def _sign_biolab_pack(conn, payload_dict, target_matricule=""):
    return sign_biolab_pack_secure(conn, payload_dict, target_matricule=target_matricule)


def _verify_biolab_pack(conn, payload_dict):
    return verify_biolab_pack_secure(conn, payload_dict)


def _authenticate_credentials_raw(conn, mode, ident_raw, pwd):
    """Authentifie un utilisateur (nom+mot de passe ou code prof) et renvoie le dict utilisateur ou (None, err_msg)."""
    cur = conn.cursor()
    cur.execute(
        """SELECT u.*, e.nom_utilisateur AS ens_nom_user, e.nom_complet AS ens_nom_complet
           FROM utilisateurs u
           LEFT JOIN enseignants e ON e.id = u.enseignant_id
           WHERE u.actif = 1"""
    )
    all_users = [dict(r) for r in cur.fetchall()]
    is_prof_code_mode = mode in ("code_prof", "prof_code")
    matched_user = None

    if is_prof_code_mode and not ident_raw:
        prof_matches = [
            cand for cand in all_users
            if cand["role"] == "PROFESSEUR" and verify_password(pwd, cand["password_hash"])
        ]
        if len(prof_matches) == 1:
            matched_user = prof_matches[0]
        elif len(prof_matches) > 1:
            return None, "Plusieurs professeurs partagent ce code : précisez aussi votre Nom."
    else:
        key_in = _norm_login_key(ident_raw)
        alias_map = {
            "scolarite": "censeur",
            "econome": "intendant",
            "l intendant": "intendant",
            "le censeur": "censeur",
            "le directeur": "directeur",
        }
        key_alt = alias_map.get(key_in, key_in)
        for cand in all_users:
            if is_prof_code_mode and cand["role"] != "PROFESSEUR":
                continue
            k_id = _norm_login_key(cand.get("identifiant"))
            k_nc = _norm_login_key(cand.get("nom_complet"))
            k_eu = _norm_login_key(cand.get("ens_nom_user"))
            k_ec = _norm_login_key(cand.get("ens_nom_complet"))
            tokens_nc = set(k_nc.split()) - {"m", "mme", "mlle", "le", "la", "l"}
            if (
                key_in in (k_id, k_nc, k_eu, k_ec)
                or key_alt in (k_id, k_nc)
                or (key_in and key_in in tokens_nc)
                or (key_alt and key_alt in tokens_nc)
            ):
                if verify_password(pwd, cand["password_hash"]):
                    matched_user = cand
                    break
        # Fallback pratique : si quelqu'un tape uniquement son code prof dans un champ réseau sans nom
        if not matched_user and not ident_raw and pwd:
            prof_matches = [
                cand for cand in all_users
                if cand["role"] == "PROFESSEUR" and verify_password(pwd, cand["password_hash"])
            ]
            if len(prof_matches) == 1:
                matched_user = prof_matches[0]

    if not matched_user:
        return None, "Identifiant ou code/mot de passe incorrect sur le poste central."
    matched_user["role"] = "CENSEUR" if matched_user["role"] == "SCOLARITE" else matched_user["role"]
    return matched_user, ""


def build_school_reference_pack(conn, author_user, target_enseignant_id=None):
    """
    Construit le Pack École de Référence (.biolab) à distribuer aux professeurs et agents
    travaillant à domicile : contient classes, élèves, matières, codes d'accès profs, répartitions et EDT
    (sans exposer les opérations de caisse).
    """
    cur = conn.cursor()
    params = strip_private_params(get_params_dict(conn))
    params.pop("catalogue_frais_annexes_parsed", None)

    cur.execute("SELECT code, nom, categorie, ordre FROM matieres ORDER BY ordre, id")
    matieres = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT id, code FROM matieres")
    mat_code_by_id = {r["id"]: r["code"] for r in cur.fetchall()}

    cur.execute("SELECT * FROM enseignants ORDER BY id")
    enseignants = []
    ens_mat_by_id = {}
    for r in cur.fetchall():
        d = dict(r)
        ens_mat_by_id[d["id"]] = d["matricule"]
        enseignants.append({
            "matricule": d["matricule"],
            "nom_complet": d["nom_complet"],
            "nom_utilisateur": d.get("nom_utilisateur") or d["nom_complet"],
            "sexe": d.get("sexe", "M"),
            "telephone": d.get("telephone", ""),
            "specialite": d.get("specialite", ""),
            "matiere_1_code": mat_code_by_id.get(d.get("matiere_id_1")),
            "matiere_2_code": mat_code_by_id.get(d.get("matiere_id_2")),
            "statut": d.get("statut", "Fonctionnaire État"),
            "actif": d.get("actif", 1),
        })

    # v7.4 : uniquement le compte du professeur destinataire, SANS aucun hash de mot de passe.
    # L'enseignant définit son propre mot de passe local à la première ouverture sur son PC personnel.
    comptes = []
    target_matricule = ""
    if target_enseignant_id:
        target_matricule = ens_mat_by_id.get(int(target_enseignant_id)) or ""
        if not target_matricule:
            raise ValueError("Professeur destinataire introuvable pour ce Pack École.")
        cur.execute(
            "SELECT identifiant, nom_complet, enseignant_id, actif FROM utilisateurs WHERE role = 'PROFESSEUR' AND enseignant_id = ?",
            (int(target_enseignant_id),),
        )
        for u in cur.fetchall():
            comptes.append({
                "identifiant": u["identifiant"],
                "nom_complet": u["nom_complet"],
                "role": "PROFESSEUR",
                "ens_matricule": target_matricule,
                "actif": u["actif"],
            })

    cur.execute("SELECT * FROM classes ORDER BY id")
    classes = []
    cls_nom_by_id = {}
    for c in cur.fetchall():
        cls_nom_by_id[c["id"]] = c["nom"]
        classes.append({
            "nom": c["nom"],
            "cycle": c["cycle"],
            "niveau": c["niveau"],
            "serie": c["serie"],
            "salle": c["salle"],
            "frais_scolarite": c["frais_scolarite"],
            "prof_principal_matricule": ens_mat_by_id.get(c["prof_principal_id"]),
        })

    cur.execute("SELECT * FROM classe_matieres")
    classe_matieres = []
    for cm in cur.fetchall():
        if cm["classe_id"] in cls_nom_by_id and cm["matiere_id"] in mat_code_by_id:
            classe_matieres.append({
                "classe_nom": cls_nom_by_id[cm["classe_id"]],
                "matiere_code": mat_code_by_id[cm["matiere_id"]],
                "coefficient": cm["coefficient"],
                "ens_matricule": ens_mat_by_id.get(cm["enseignant_id"]),
                "volume_horaire": cm["volume_horaire"],
            })

    cur.execute("SELECT * FROM emplois_du_temps ORDER BY id")
    emplois_du_temps = []
    for edt in cur.fetchall():
        if edt["enseignant_id"] in ens_mat_by_id and edt["classe_id"] in cls_nom_by_id and edt["matiere_id"] in mat_code_by_id:
            emplois_du_temps.append({
                "ens_matricule": ens_mat_by_id[edt["enseignant_id"]],
                "classe_nom": cls_nom_by_id[edt["classe_id"]],
                "matiere_code": mat_code_by_id[edt["matiere_id"]],
                "jour": edt["jour"],
                "creneau": edt["creneau"],
                "ordre_creneau": edt["ordre_creneau"],
                "salle": edt["salle"],
            })

    cur.execute("SELECT * FROM eleves ORDER BY nom, prenom")
    eleves = []
    for el in cur.fetchall():
        if el["classe_id"] in cls_nom_by_id:
            eleves.append({
                "matricule": el["matricule"],
                "iue": el["iue"],
                "nom": el["nom"],
                "prenom": el["prenom"],
                "sexe": el["sexe"],
                "date_naissance": el["date_naissance"],
                "lieu_naissance": el["lieu_naissance"],
                "classe_nom": cls_nom_by_id[el["classe_id"]],
                "statut_pedagogique": el["statut_pedagogique"],
                "regime_tarifaire": el["regime_tarifaire"],
                "est_edi": el["est_edi"],
                "parent_nom": el["parent_nom"],
                "parent_telephone": el["parent_telephone"],
                "parent_localite": el["parent_localite"],
                "date_inscription": el["date_inscription"],
                "frais_scolarite_du": el["frais_scolarite_du"],
                "frais_annexes_json": el["frais_annexes_json"],
                "total_frais_du": el["total_frais_du"],
                "statut_actif": el["statut_actif"],
            })

    cur.execute("SELECT * FROM trimestres_verrouilles")
    verrous = []
    for v in cur.fetchall():
        if v["classe_id"] in cls_nom_by_id:
            verrous.append({
                "classe_nom": cls_nom_by_id[v["classe_id"]],
                "trimestre": v["trimestre"],
                "verrouille": v["verrouille"],
                "verrouille_par": v["verrouille_par"],
                "verrouille_le": v["verrouille_le"],
            })

    pack = {
        "biolab_format": "BIOLAB_VISION_SYNC_V6",
        "pack_type": "PACK_ECOLE_REFERENCE",
        "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "author_nom": author_user["nom_complet"],
        "author_role": author_user["role"],
        "annee_scolaire": params.get("annee_scolaire", "2026-2027"),
        "parametres": strip_private_params(params),
        "matieres": matieres,
        "enseignants": enseignants,
        "comptes": comptes,
        "classes": classes,
        "classe_matieres": classe_matieres,
        "emplois_du_temps": emplois_du_temps,
        "eleves": eleves,
        "trimestres_verrouilles": verrous,
    }
    return _sign_biolab_pack(conn, pack, target_matricule=target_matricule)


def apply_school_reference_pack(conn, pkg, actor_name="Poste Local"):
    """
    Applique un Pack École de Référence sur l'ordinateur à domicile d'un professeur ou agent :
    met à jour les classes, élèves, codes d'accès profs, répartitions et emplois du temps
    SANS jamais effacer ni écraser les notes déjà saisies localement à domicile !
    """
    if not isinstance(pkg, dict) or pkg.get("pack_type") != "PACK_ECOLE_REFERENCE" or not _verify_biolab_pack(conn, pkg):
        raise ValueError("Ce fichier n'est pas un Pack École BIOLAB_VISION authentique pour ce poste.")

    _ensure_sync_table(conn)
    cur = conn.cursor()
    central = is_central_station(conn)

    for k, v in (pkg.get("parametres") or {}).items():
        if k in NON_IMPORTABLE_PARAM_KEYS or k.endswith("_parsed"):
            continue
        cur.execute("INSERT INTO parametres (cle, valeur) VALUES (?, ?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur", (k, str(v)))

    # Poste « domicile » : mémoriser la clé personnelle de l'enseignant destinataire (jamais sur le poste central)
    scope_pk = str(pkg.get("key_scope") or "")
    tok_pk = str(pkg.get("home_pack_token") or "")
    if not central and scope_pk.startswith("ENS:") and len(tok_pk) == 64:
        for k_hp, v_hp in (("home_pack_signing_token", tok_pk), ("home_pack_scope", scope_pk), ("home_pack_matricule", scope_pk[4:])):
            cur.execute(
                "INSERT INTO parametres (cle, valeur) VALUES (?, ?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur",
                (k_hp, v_hp),
            )

    for m in pkg.get("matieres", []):
        cur.execute(
            """INSERT INTO matieres (code, nom, categorie, ordre) VALUES (?, ?, ?, ?)
               ON CONFLICT(code) DO UPDATE SET nom=excluded.nom, categorie=excluded.categorie, ordre=excluded.ordre""",
            (m["code"], m["nom"], m.get("categorie", "Générale"), m.get("ordre", 1)),
        )
    cur.execute("SELECT id, code FROM matieres")
    mat_id_by_code = {r["code"]: r["id"] for r in cur.fetchall()}

    for ens in pkg.get("enseignants", []):
        m1 = mat_id_by_code.get(ens.get("matiere_1_code"))
        m2 = mat_id_by_code.get(ens.get("matiere_2_code"))
        cur.execute(
            """INSERT INTO enseignants (matricule, nom_complet, nom_utilisateur, sexe, telephone, specialite, matiere_id_1, matiere_id_2, statut, actif)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(matricule) DO UPDATE SET
                 nom_complet=excluded.nom_complet, nom_utilisateur=excluded.nom_utilisateur,
                 telephone=excluded.telephone, specialite=excluded.specialite,
                 matiere_id_1=excluded.matiere_id_1, matiere_id_2=excluded.matiere_id_2,
                 statut=excluded.statut, actif=excluded.actif""",
            (
                ens["matricule"], ens["nom_complet"], ens.get("nom_utilisateur") or ens["nom_complet"],
                ens.get("sexe", "M"), ens.get("telephone", ""), ens.get("specialite", ""),
                m1, m2, ens.get("statut", "Fonctionnaire État"), ens.get("actif", 1),
            ),
        )
    cur.execute("SELECT id, matricule FROM enseignants")
    ens_id_by_mat = {r["matricule"]: r["id"] for r in cur.fetchall()}

    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # v7.4 : rôle forcé PROFESSEUR, aucun hash importé, comptes DIRECTEUR/CENSEUR/INTENDANT jamais modifiés.
    target_mat = scope_pk[4:] if scope_pk.startswith("ENS:") else ""
    for cpt in pkg.get("comptes", []):
        ens_mat = cpt.get("ens_matricule")
        eid = ens_id_by_mat.get(ens_mat)
        if not eid or (target_mat and ens_mat != target_mat):
            continue
        ident_c = str(cpt.get("identifiant") or "").strip()
        if not ident_c:
            continue
        cur.execute("SELECT id, role FROM utilisateurs WHERE identifiant = ? AND (enseignant_id IS NULL OR enseignant_id != ?)", (ident_c, eid))
        clash = cur.fetchone()
        if clash:
            continue  # Ne jamais toucher un compte existant d'un autre agent (notamment administratif)
        cur.execute("SELECT id FROM utilisateurs WHERE enseignant_id = ? AND role = 'PROFESSEUR'", (eid,))
        ex = cur.fetchone()
        if ex:
            cur.execute(
                "UPDATE utilisateurs SET identifiant=?, nom_complet=?, actif=? WHERE id=? AND role='PROFESSEUR'",
                (ident_c, cpt.get("nom_complet") or ident_c, 1 if cpt.get("actif", 1) else 0, ex["id"]),
            )
            continue
        if central:
            continue  # Le poste central ne crée pas de comptes depuis un fichier importé
        cur.execute(
            """INSERT INTO utilisateurs (identifiant, nom_complet, role, password_hash, enseignant_id, actif, created_at, must_change_password)
               VALUES (?, ?, 'PROFESSEUR', '', ?, ?, ?, 0)""",
            (ident_c, cpt.get("nom_complet") or ident_c, eid, 1 if cpt.get("actif", 1) else 0, now_s),
        )

    for cl in pkg.get("classes", []):
        pp_id = ens_id_by_mat.get(cl.get("prof_principal_matricule"))
        cur.execute(
            """INSERT INTO classes (nom, cycle, niveau, serie, salle, frais_scolarite, prof_principal_id)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(nom) DO UPDATE SET
                 cycle=excluded.cycle, niveau=excluded.niveau, serie=excluded.serie,
                 salle=excluded.salle, frais_scolarite=excluded.frais_scolarite, prof_principal_id=excluded.prof_principal_id""",
            (cl["nom"], cl["cycle"], cl["niveau"], cl["serie"], cl.get("salle", ""), cl.get("frais_scolarite", 8000), pp_id),
        )
    cur.execute("SELECT id, nom FROM classes")
    cls_id_by_nom = {r["nom"]: r["id"] for r in cur.fetchall()}

    cur.execute("DELETE FROM classe_matieres")
    for cm in pkg.get("classe_matieres", []):
        cid = cls_id_by_nom.get(cm["classe_nom"])
        mid = mat_id_by_code.get(cm["matiere_code"])
        eid = ens_id_by_mat.get(cm.get("ens_matricule"))
        if cid and mid:
            cur.execute(
                "INSERT OR REPLACE INTO classe_matieres (classe_id, matiere_id, coefficient, enseignant_id, volume_horaire) VALUES (?, ?, ?, ?, ?)",
                (cid, mid, cm.get("coefficient", 2), eid, cm.get("volume_horaire", 3)),
            )

    cur.execute("DELETE FROM emplois_du_temps")
    for edt in pkg.get("emplois_du_temps", []):
        eid = ens_id_by_mat.get(edt["ens_matricule"])
        cid = cls_id_by_nom.get(edt["classe_nom"])
        mid = mat_id_by_code.get(edt["matiere_code"])
        if eid and cid and mid:
            cur.execute(
                """INSERT INTO emplois_du_temps (enseignant_id, classe_id, matiere_id, jour, creneau, ordre_creneau, salle)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (eid, cid, mid, edt["jour"], edt["creneau"], edt.get("ordre_creneau", 1), edt.get("salle", "")),
            )

    nb_el = 0
    for el in pkg.get("eleves", []):
        cid = cls_id_by_nom.get(el["classe_nom"])
        if not cid:
            continue
        cur.execute(
            """INSERT INTO eleves (
                matricule, iue, nom, prenom, sexe, date_naissance, lieu_naissance, classe_id,
                statut_pedagogique, regime_tarifaire, est_edi, parent_nom, parent_telephone,
                parent_localite, date_inscription, frais_scolarite_du, frais_annexes_json, total_frais_du, statut_actif
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(matricule) DO UPDATE SET
                iue=excluded.iue, nom=excluded.nom, prenom=excluded.prenom, sexe=excluded.sexe,
                date_naissance=excluded.date_naissance, lieu_naissance=excluded.lieu_naissance,
                classe_id=excluded.classe_id, statut_pedagogique=excluded.statut_pedagogique,
                regime_tarifaire=excluded.regime_tarifaire, est_edi=excluded.est_edi,
                parent_nom=excluded.parent_nom, parent_telephone=excluded.parent_telephone,
                parent_localite=excluded.parent_localite, statut_actif=excluded.statut_actif""",
            (
                el["matricule"], el.get("iue", ""), el["nom"], el["prenom"], el["sexe"],
                el.get("date_naissance", ""), el.get("lieu_naissance", ""), cid,
                el.get("statut_pedagogique", "Nouveau"), el.get("regime_tarifaire", "Affecté État"),
                el.get("est_edi", 0), el.get("parent_nom", ""), el.get("parent_telephone", ""),
                el.get("parent_localite", ""), el.get("date_inscription", ""),
                el.get("frais_scolarite_du", 0), el.get("frais_annexes_json", "[]"),
                el.get("total_frais_du", 0), el.get("statut_actif", "Actif"),
            ),
        )
        nb_el += 1

    for vr in pkg.get("trimestres_verrouilles", []):
        cid = cls_id_by_nom.get(vr["classe_nom"])
        if cid:
            cur.execute(
                """INSERT INTO trimestres_verrouilles (classe_id, trimestre, verrouille, verrouille_par, verrouille_le)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(classe_id, trimestre) DO UPDATE SET
                     verrouille=excluded.verrouille, verrouille_par=excluded.verrouille_par, verrouille_le=excluded.verrouille_le""",
                (cid, vr["trimestre"], vr["verrouille"], vr.get("verrouille_par", ""), vr.get("verrouille_le", "")),
            )

    summary = f"Pack École appliqué ({nb_el} élèves, {len(pkg.get('classes', []))} classes, {len(pkg.get('emplois_du_temps', []))} créneaux EDT)."
    cur.execute(
        """INSERT INTO journal_synchronisations (horodatage, auteur_nom, auteur_role, canal, nb_notes_maj, nb_autres_maj, details, importe_par)
           VALUES (?, ?, ?, ?, 0, ?, ?, ?)""",
        (now_s, pkg.get("author_nom", "Direction"), pkg.get("author_role", "DIRECTEUR"), "Pack École (.biolab)", nb_el, summary, actor_name),
    )
    conn.commit()
    return {"summary": summary, "nb_eleves": nb_el}


def _get_prof_allowed_pairs(conn, ens_id):
    cur = conn.cursor()
    cur.execute("SELECT classe_id, matiere_id FROM classe_matieres WHERE enseignant_id = ?", (int(ens_id or 0),))
    return {(r["classe_id"], r["matiere_id"]) for r in cur.fetchall()}


def build_work_package(conn, user, trimestre_filter=None):
    """
    Construit le fichier signé d'actualisation (.biolab) du travail effectué à domicile :
    - PROFESSEUR : exporte UNIQUEMENT les notes et configurations de ses propres salles & matières attribuées.
    - CENSEUR    : exporte élèves, affectations/codes profs, EDT, vie scolaire et notes.
    - INTENDANT  : exporte encaissements (reçus), dépenses et heures des vacataires.
    - DIRECTEUR  : exporte l'ensemble pédagogique + trésorerie.
    """
    cur = conn.cursor()
    role = user["role"]
    params = get_params_dict(conn)

    cur.execute("SELECT id, nom FROM classes")
    cls_nom_by_id = {r["id"]: r["nom"] for r in cur.fetchall()}
    cur.execute("SELECT id, code FROM matieres")
    mat_code_by_id = {r["id"]: r["code"] for r in cur.fetchall()}
    cur.execute("SELECT id, matricule, nom, prenom FROM eleves")
    el_by_id = {r["id"]: dict(r) for r in cur.fetchall()}
    cur.execute("SELECT id, matricule, nom_complet FROM enseignants")
    ens_by_id = {r["id"]: dict(r) for r in cur.fetchall()}

    prof_matricule = None
    allowed_pairs = None
    if role == "PROFESSEUR":
        eid = int(user.get("enseignant_id") or 0)
        if eid in ens_by_id:
            prof_matricule = ens_by_id[eid]["matricule"]
        allowed_pairs = _get_prof_allowed_pairs(conn, eid)

    notes_out = []
    configs_out = []

    if role in ("PROFESSEUR", "CENSEUR", "DIRECTEUR"):
        q_notes = "SELECT * FROM notes"
        q_args = []
        if trimestre_filter:
            q_notes += " WHERE trimestre = ?"
            q_args.append(int(trimestre_filter))
        cur.execute(q_notes, tuple(q_args))
        for n in cur.fetchall():
            pair = (n["classe_id"], n["matiere_id"])
            if allowed_pairs is not None and pair not in allowed_pairs:
                continue
            el = el_by_id.get(n["eleve_id"])
            cnom = cls_nom_by_id.get(n["classe_id"])
            mcode = mat_code_by_id.get(n["matiere_id"])
            if not el or not cnom or not mcode:
                continue
            # N'exporter que les lignes ayant au moins une note ou dispense saisie
            if not any([str(n["devoir1"]).strip(), str(n["devoir2"]).strip(), str(n["devoir3"]).strip(), str(n["composition"]).strip(), n["dispense"]]):
                continue
            notes_out.append({
                "eleve_matricule": el["matricule"],
                "eleve_nom": el["nom"],
                "eleve_prenom": el["prenom"],
                "classe_nom": cnom,
                "matiere_code": mcode,
                "trimestre": n["trimestre"],
                "devoir1": n["devoir1"],
                "devoir2": n["devoir2"],
                "devoir3": n["devoir3"],
                "composition": n["composition"],
                "dispense": n["dispense"],
                "updated_at": n["updated_at"],
            })

        cur.execute("SELECT * FROM config_eval_trimestre")
        for cfg in cur.fetchall():
            pair = (cfg["classe_id"], cfg["matiere_id"])
            if allowed_pairs is not None and pair not in allowed_pairs:
                continue
            if trimestre_filter and int(cfg["trimestre"]) != int(trimestre_filter):
                continue
            cnom = cls_nom_by_id.get(cfg["classe_id"])
            mcode = mat_code_by_id.get(cfg["matiere_id"])
            if cnom and mcode:
                configs_out.append({
                    "classe_nom": cnom,
                    "matiere_code": mcode,
                    "trimestre": cfg["trimestre"],
                    "nb_devoirs": cfg["nb_devoirs"],
                    "has_compo": cfg["has_compo"],
                })

    vs_out = []
    censorat_ref = None
    if role in ("CENSEUR", "DIRECTEUR"):
        cur.execute("SELECT * FROM vie_scolaire")
        for vs in cur.fetchall():
            el = el_by_id.get(vs["eleve_id"])
            if el:
                vs_out.append({
                    "eleve_matricule": el["matricule"],
                    "trimestre": vs["trimestre"],
                    "absences_justifiees_h": vs["absences_justifiees_h"],
                    "absences_non_justifiees_h": vs["absences_non_justifiees_h"],
                    "retards": vs["retards"],
                    "conduite_statut": vs["conduite_statut"],
                    "sanctions": vs["sanctions"],
                })
        ref_pack = build_school_reference_pack(conn, user)
        censorat_ref = {
            k: ref_pack[k]
            for k in ("enseignants", "comptes", "classes", "classe_matieres", "emplois_du_temps", "eleves")
        }

    paiements_out = []
    depenses_out = []
    vacations_out = []
    if role in ("INTENDANT", "DIRECTEUR"):
        cur.execute("SELECT * FROM paiements ORDER BY id")
        for p in cur.fetchall():
            el = el_by_id.get(p["eleve_id"])
            if el:
                paiements_out.append({
                    "numero_recu": p["numero_recu"],
                    "eleve_matricule": el["matricule"],
                    "montant": p["montant"],
                    "date_paiement": p["date_paiement"],
                    "libelle": p["libelle"],
                    "mode_paiement": p["mode_paiement"],
                    "reference": p["reference"],
                    "annule": p["annule"],
                    "motif_annulation": p["motif_annulation"],
                    "created_at": p["created_at"],
                })
        cur.execute("SELECT * FROM depenses ORDER BY id")
        for d in cur.fetchall():
            depenses_out.append({
                "reference_piece": d["reference_piece"],
                "date_depense": d["date_depense"],
                "categorie": d["categorie"],
                "designation": d["designation"],
                "beneficiaire": d["beneficiaire"],
                "montant": d["montant"],
                "mode_reglement": d["mode_reglement"],
                "annule": d["annule"],
            })
        cur.execute("SELECT matricule, taux_horaire, heures_mois FROM enseignants")
        vacations_out = [dict(r) for r in cur.fetchall()]

    pack = {
        "biolab_format": "BIOLAB_VISION_SYNC_V6",
        "pack_type": "PACK_TRAVAIL_DOMICILE",
        "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "annee_scolaire": params.get("annee_scolaire", "2026-2027"),
        "author_identifiant": user["identifiant"],
        "author_nom": user["nom_complet"],
        "author_role": role,
        "prof_matricule": prof_matricule,
        "configs_eval": configs_out,
        "notes": notes_out,
        "vie_scolaire": vs_out,
        "censorat_ref": censorat_ref,
        "paiements": paiements_out,
        "depenses": depenses_out,
        "vacations": vacations_out,
    }
    return _sign_biolab_pack(conn, pack)


def merge_work_package(conn, pkg, importer_user, canal="Fichier .biolab"):
    with caisse_mod.NUMEROTATION_LOCK:  # v7.7 : fusion exclusive (reçus, pièces, matricules)
        return _merge_work_package_locked(conn, pkg, importer_user, canal)


def _merge_work_package_locked(conn, pkg, importer_user, canal="Fichier .biolab"):
    """
    Fusionne de manière chirurgicale et non destructive le travail d'un Professeur, du Censeur ou de l'Intendant
    dans la base centrale du Directeur / Censeur, sans jamais écraser le travail des autres collègues !
    """
    if not _verify_biolab_pack(conn, pkg):
        raise ValueError("Signature d'intégrité invalide : ce fichier .biolab est corrompu, falsifié ou signé pour un autre établissement.")

    if pkg.get("pack_type") == "PACK_ECOLE_REFERENCE":
        res = apply_school_reference_pack(conn, pkg, actor_name=importer_user["nom_complet"])
        return {
            "author_nom": pkg.get("author_nom", "Direction"),
            "author_role": pkg.get("author_role", "DIRECTEUR"),
            "nb_notes_maj": 0,
            "nb_autres_maj": res["nb_eleves"],
            "details": res["summary"],
        }

    if pkg.get("pack_type") != "PACK_TRAVAIL_DOMICILE":
        raise ValueError("Format de fichier .biolab non reconnu.")

    _ensure_sync_table(conn)
    cur = conn.cursor()
    author_role = pkg.get("author_role", "PROFESSEUR")
    author_nom = pkg.get("author_nom", "Collègue")
    imp_role = importer_user["role"]

    # Contrôle strict des droits d'importation sur le poste central
    if author_role == "INTENDANT" and imp_role != "DIRECTEUR":
        raise ValueError("Seul Le Directeur est habilité à fusionner les opérations de Caisse de l'Intendant.")
    if imp_role not in ("DIRECTEUR", "CENSEUR"):
        raise ValueError("Seuls Le Directeur et Le Censeur peuvent fusionner les travaux des collègues sur le poste central.")

    nb_notes = 0
    nb_autres = 0
    touched_rooms = set()

    # 1. Si le paquet vient du Censeur ou du Directeur : mettre à jour d'abord élèves/profs/EDT éventuels
    cref = pkg.get("censorat_ref")
    if cref and author_role in ("CENSEUR", "DIRECTEUR"):
        cur.execute("SELECT id, code FROM matieres")
        mat_id_by_code = {r["code"]: r["id"] for r in cur.fetchall()}
        cur.execute("SELECT id, nom FROM classes")
        cls_id_by_nom = {r["nom"]: r["id"] for r in cur.fetchall()}

        for el in cref.get("eleves", []):
            cid = cls_id_by_nom.get(el["classe_nom"])
            if not cid:
                continue
            cur.execute("SELECT id FROM eleves WHERE matricule = ?", (el["matricule"],))
            if not cur.fetchone():
                cur.execute(
                    """INSERT INTO eleves (
                        matricule, iue, nom, prenom, sexe, date_naissance, lieu_naissance, classe_id,
                        statut_pedagogique, regime_tarifaire, est_edi, parent_nom, parent_telephone,
                        parent_localite, date_inscription, frais_scolarite_du, frais_annexes_json, total_frais_du, statut_actif
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        el["matricule"], el.get("iue", ""), el["nom"], el["prenom"], el["sexe"],
                        el.get("date_naissance", ""), el.get("lieu_naissance", ""), cid,
                        el.get("statut_pedagogique", "Nouveau"), el.get("regime_tarifaire", "Affecté État"),
                        el.get("est_edi", 0), el.get("parent_nom", ""), el.get("parent_telephone", ""),
                        el.get("parent_localite", ""), el.get("date_inscription", ""),
                        el.get("frais_scolarite_du", 0), el.get("frais_annexes_json", "[]"),
                        el.get("total_frais_du", 0), el.get("statut_actif", "Actif"),
                    ),
                )
                nb_autres += 1

    # Recharger les tables de correspondance par clés stables (matricule, nom de classe, code matière)
    cur.execute("SELECT id, nom FROM classes")
    cls_id_by_nom = {r["nom"]: r["id"] for r in cur.fetchall()}
    cur.execute("SELECT id, code FROM matieres")
    mat_id_by_code = {r["code"]: r["id"] for r in cur.fetchall()}
    cur.execute("SELECT id, matricule, nom, prenom, classe_id FROM eleves")
    el_id_by_mat = {}
    el_id_by_name_cls = {}
    for r in cur.fetchall():
        el_id_by_mat[r["matricule"]] = r["id"]
        el_id_by_name_cls[(r["classe_id"], _norm_login_key(f"{r['nom']} {r['prenom']}"))] = r["id"]

    # Si l'auteur est un PROFESSEUR, vérifier ses classes & matières autorisées sur la base centrale !
    prof_allowed_pairs = None
    if author_role == "PROFESSEUR":
        pmat = pkg.get("prof_matricule")
        pident = _norm_login_key(pkg.get("author_identifiant"))
        pnom = _norm_login_key(author_nom)
        cur.execute("SELECT id, matricule, nom_utilisateur, nom_complet FROM enseignants WHERE actif = 1")
        ens_central_id = None
        for er in cur.fetchall():
            # v7.4 : correspondance stricte par matricule (liée cryptographiquement à la clé ENS:<matricule>)
            if (pmat and er["matricule"] == pmat) or (not pmat and (_norm_login_key(er["nom_utilisateur"]) == pident or _norm_login_key(er["nom_complet"]) == pnom)):
                ens_central_id = er["id"]
                break
        if not ens_central_id:
            raise ValueError(f"Le professeur « {author_nom} » n'est pas encore identifié sur ce poste central.")
        prof_allowed_pairs = _get_prof_allowed_pairs(conn, ens_central_id)

    # 2. Fusion des configurations d'évaluation (nb_devoirs / has_compo)
    for cfg in pkg.get("configs_eval", []):
        cid = cls_id_by_nom.get(cfg["classe_nom"])
        mid = mat_id_by_code.get(cfg["matiere_code"])
        trim = int(cfg["trimestre"])
        if not cid or not mid:
            continue
        if prof_allowed_pairs is not None and (cid, mid) not in prof_allowed_pairs:
            continue
        if is_trimester_locked(conn, cid, trim)[0]:
            continue
        cur.execute(
            """INSERT INTO config_eval_trimestre (classe_id, matiere_id, trimestre, nb_devoirs, has_compo)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(classe_id, matiere_id, trimestre) DO UPDATE SET
                 nb_devoirs=excluded.nb_devoirs, has_compo=excluded.has_compo""",
            (cid, mid, trim, int(cfg.get("nb_devoirs", 2)), 1 if cfg.get("has_compo", 1) else 0),
        )

    # 3. Fusion chirurgicale des notes (uniquement matières/salles de cet auteur, trimestres ouverts)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for n in pkg.get("notes", []):
        cid = cls_id_by_nom.get(n["classe_nom"])
        mid = mat_id_by_code.get(n["matiere_code"])
        trim = int(n["trimestre"])
        if not cid or not mid:
            continue
        if prof_allowed_pairs is not None and (cid, mid) not in prof_allowed_pairs:
            continue
        if is_trimester_locked(conn, cid, trim)[0]:
            continue
        eid = el_id_by_mat.get(n.get("eleve_matricule"))
        if not eid:
            eid = el_id_by_name_cls.get((cid, _norm_login_key(f"{n.get('eleve_nom', '')} {n.get('eleve_prenom', '')}")))
        if not eid:
            continue

        _bef_merge = pilot_mod.snapshot_note(conn, eid, mid, trim)
        cur.execute(
            """INSERT INTO notes (eleve_id, classe_id, matiere_id, trimestre, devoir1, devoir2, devoir3, composition, dispense, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(eleve_id, matiere_id, trimestre) DO UPDATE SET
                 classe_id=excluded.classe_id,
                 devoir1=excluded.devoir1,
                 devoir2=excluded.devoir2,
                 devoir3=excluded.devoir3,
                 composition=excluded.composition,
                 dispense=excluded.dispense,
                 updated_at=excluded.updated_at""",
            (
                eid, cid, mid, trim,
                str(n.get("devoir1", "")).strip().upper(),
                str(n.get("devoir2", "")).strip().upper(),
                str(n.get("devoir3", "")).strip().upper(),
                str(n.get("composition", "")).strip().upper(),
                1 if n.get("dispense") else 0,
                n.get("updated_at") or now_s,
            ),
        )
        nb_notes += 1
        touched_rooms.add(f"{n['classe_nom']} ({n['matiere_code']} T{trim})")
        # v7.8 : historique structuré des notes reçues par synchronisation
        pilot_mod.record_row_diff(conn, _bef_merge, pilot_mod.snapshot_note(conn, eid, mid, trim), pilot_mod.NOTE_FIELDS,
                                  user=f"{author_nom} (via {importer_user.get('nom_complet', '')})", domaine="NOTES", eleve_id=eid,
                                  contexte=f"{n['classe_nom']} / {n['matiere_code']} / T{trim}", origine=f"Synchronisation ({canal})")

    # 4. Fusion Vie Scolaire (si Censeur / Directeur)
    if author_role in ("CENSEUR", "DIRECTEUR"):
        for vs in pkg.get("vie_scolaire", []):
            eid = el_id_by_mat.get(vs.get("eleve_matricule"))
            if not eid:
                continue
            cur.execute(
                """INSERT INTO vie_scolaire (eleve_id, trimestre, absences_justifiees_h, absences_non_justifiees_h, retards, conduite_statut, sanctions)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(eleve_id, trimestre) DO UPDATE SET
                     absences_justifiees_h=excluded.absences_justifiees_h,
                     absences_non_justifiees_h=excluded.absences_non_justifiees_h,
                     retards=excluded.retards,
                     conduite_statut=excluded.conduite_statut,
                     sanctions=excluded.sanctions""",
                (
                    eid, int(vs["trimestre"]),
                    int(vs.get("absences_justifiees_h", 0)),
                    int(vs.get("absences_non_justifiees_h", 0)),
                    int(vs.get("retards", 0)),
                    vs.get("conduite_statut", "RAS"),
                    vs.get("sanctions", ""),
                ),
            )
            nb_autres += 1

    # 5. Fusion Caisse & Trésorerie (uniquement si auteur = INTENDANT/DIRECTEUR et importateur = DIRECTEUR)
    if author_role in ("INTENDANT", "DIRECTEUR") and imp_role == "DIRECTEUR":
        for p in pkg.get("paiements", []):
            eid = el_id_by_mat.get(p.get("eleve_matricule"))
            if not eid:
                continue
            cur.execute("SELECT id FROM paiements WHERE numero_recu = ?", (p["numero_recu"],))
            ex_p = cur.fetchone()
            if ex_p:
                # v7.7 : une annulation ne peut jamais être « désannulée » par une synchronisation
                if int(p.get("annule", 0) or 0) == 1:
                    cur.execute(
                        "UPDATE paiements SET annule=1, motif_annulation=? WHERE id=? AND annule=0",
                        (p.get("motif_annulation", ""), ex_p["id"]),
                    )
            else:
                cur.execute(
                    """INSERT INTO paiements (numero_recu, eleve_id, montant, date_paiement, libelle, mode_paiement, reference, annule, motif_annulation, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        p["numero_recu"], eid, int(p["montant"]), p["date_paiement"],
                        p.get("libelle", ""), p.get("mode_paiement", "Espèces"),
                        p.get("reference", ""), int(p.get("annule", 0)),
                        p.get("motif_annulation", ""), p.get("created_at") or now_s,
                    ),
                )
                nb_autres += 1

        for d in pkg.get("depenses", []):
            cur.execute("SELECT id FROM depenses WHERE reference_piece = ?", (d["reference_piece"],))
            if not cur.fetchone():
                cur.execute(
                    """INSERT INTO depenses (reference_piece, date_depense, categorie, designation, beneficiaire, montant, mode_reglement, annule)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        d["reference_piece"], d["date_depense"], d["categorie"],
                        d["designation"], d.get("beneficiaire", ""), int(d["montant"]),
                        d.get("mode_reglement", "Espèces"), int(d.get("annule", 0)),
                    ),
                )
                nb_autres += 1

        for vc in pkg.get("vacations", []):
            cur.execute(
                "UPDATE enseignants SET taux_horaire=?, heures_mois=? WHERE matricule=?",
                (int(vc.get("taux_horaire", 0)), int(vc.get("heures_mois", 0)), vc.get("matricule", "")),
            )

    rooms_str = ", ".join(sorted(touched_rooms)) if touched_rooms else "aucune salle modifiée"
    parts_det = []
    if nb_notes:
        parts_det.append(f"{nb_notes} ligne(s) de notes actualisée(s) [{rooms_str}]")
    if nb_autres:
        parts_det.append(f"{nb_autres} opération(s) administrative(s)/caisse synchronisée(s)")
    if not parts_det:
        parts_det.append("Aucune nouvelle modification à appliquer (déjà à jour)")
    details_txt = " · ".join(parts_det)

    cur.execute(
        """INSERT INTO journal_synchronisations (horodatage, auteur_nom, auteur_role, canal, nb_notes_maj, nb_autres_maj, details, importe_par)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (now_s, author_nom, author_role, canal, nb_notes, nb_autres, details_txt, importer_user["nom_complet"]),
    )
    log_audit(conn, importer_user["nom_complet"], "SYNCHRONISATION", f"Actualisation reçue de {author_nom} ({author_role}) via {canal} : {details_txt}")
    conn.commit()

    return {
        "author_nom": author_nom,
        "author_role": author_role,
        "nb_notes_maj": nb_notes,
        "nb_autres_maj": nb_autres,
        "details": details_txt,
    }


class CEGDiaboHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        try:
            if sys.stdout is not None:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] {fmt % args}", flush=True)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # v7.4 Hardened : utilitaires de sécurité HTTP
    # ------------------------------------------------------------------
    def _client_ip(self):
        return self.client_address[0] if self.client_address else ""

    def _lan_mode_enabled(self):
        try:
            c = get_connection()
            try:
                row = c.execute("SELECT valeur FROM parametres WHERE cle = 'reseau_local_autorise'").fetchone()
                return bool(row and str(row[0]) == "1")
            finally:
                c.close()
        except Exception:
            return False

    def _allowed_origin(self):
        """Origine stricte (urlparse + ipaddress) : jamais de joker `*`, jamais de `10.evil.com`."""
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return ""
        if getattr(self, "_lan_cache", None) is None:
            self._lan_cache = self._lan_mode_enabled()
        return validate_origin_strict(origin, lan_mode_enabled=self._lan_cache)

    def _security_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if not PREVIEW_MODE.get("enabled"):
            # Anti-clickjacking (désactivé uniquement en mode aperçu explicite --preview, servi dans un iframe)
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            self.send_header("Content-Security-Policy", "frame-ancestors 'self'; object-src 'none'; base-uri 'self'")

    def _send_json(self, payload, status=200, head_only=False, extra_headers=None):
        # v7.8 : filet de sécurité — aucun message d'erreur technique en anglais n'atteint l'écran
        if isinstance(payload, dict) and isinstance(payload.get("error"), str):
            payload = {**payload, "error": traduire_message(payload["error"])}
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._security_headers()
        ao = self._allowed_origin()
        if ao:
            self.send_header("Access-Control-Allow-Origin", ao)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")
        if extra_headers:
            for hk, hv in extra_headers.items():
                self.send_header(hk, hv)
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def _send_bytes(self, data, content_type, filename=None, head_only=False):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self._security_headers()
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        ao = self._allowed_origin()
        if ao:
            self.send_header("Access-Control-Allow-Origin", ao)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")
        self.end_headers()
        if not head_only:
            self.wfile.write(data)

    MAX_JSON_BODY = 64 * 1024 * 1024  # 64 Mo (imports Excel / .biolab volumineux)

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        if length > self.MAX_JSON_BODY:
            raise ValueError("Requête trop volumineuse.")
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw else {}

    def _extract_token(self):
        """v7.4 : session uniquement via le cookie HttpOnly `ceg_session` (plus de jeton dans localStorage)."""
        raw_cookie = self.headers.get("Cookie", "")
        if raw_cookie:
            try:
                c = SimpleCookie()
                c.load(raw_cookie)
                if COOKIE_NAME in c:
                    return c[COOKIE_NAME].value
            except Exception:
                return ""
        return ""

    def _get_authenticated_user(self, conn):
        if getattr(self, "_auth_cache_done", False):
            return self._auth_cache
        tok = self._extract_token()
        user = validate_and_touch_session(conn, tok) if tok else None
        self._auth_cache = user
        self._auth_cache_done = True
        return user

    def _require_roles(self, user, allowed_roles):
        if user["role"] not in allowed_roles:
            self._send_json(
                {"ok": False, "error": f"Accès réservé aux profils autorisés ({', '.join(allowed_roles)})."},
                status=403,
            )
            return False
        return True

    def do_OPTIONS(self):
        """Pré-vol CORS strict : uniquement pour une origine validée, jamais `*`."""
        ao = self._allowed_origin()
        self.send_response(204 if ao else 403)
        self._security_headers()
        if ao:
            self.send_header("Access-Control-Allow-Origin", ao)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Access-Control-Allow-Methods", "GET, HEAD, POST, PUT, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Requested-With")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Vary", "Origin")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _serve_static(self, path, head_only=False):
        rel = path.lstrip("/") or "index.html"
        full_path = os.path.normpath(os.path.join(STATIC_DIR, rel))
        if not (full_path == STATIC_DIR or full_path.startswith(STATIC_DIR + os.sep)) or not os.path.isfile(full_path):
            full_path = os.path.join(STATIC_DIR, "index.html")
        ctype, _ = mimetypes.guess_type(full_path)
        if not ctype:
            ctype = "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        with open(full_path, "rb") as f:
            data = f.read()
        self._send_bytes(data, ctype, head_only=head_only)

    def _dispatch(self, method):
        """
        Point d'entrée UNIQUE de toutes les méthodes HTTP (Point Critique 4) :
        réseau -> Origin strict -> anti-CSRF -> session glissante -> changement de mot de passe -> RBAC -> route.
        """
        parsed = urlparse(self.path)
        path = parsed.path
        self._auth_cache_done = False
        self._auth_cache = None
        self._lan_cache = None
        _REQUEST_CTX.client_ip = self._client_ip()

        if not path.startswith("/api/"):
            if method in ("GET", "HEAD"):
                lan_ok = self._lan_mode_enabled()
                from core.permissions import is_client_ip_allowed as _ip_ok
                if not _ip_ok(self._client_ip(), lan_mode_enabled=lan_ok):
                    self._send_json({"ok": False, "error": "Accès réseau distant désactivé (mode local 127.0.0.1)."}, status=403)
                    return
                self._serve_static(path, head_only=(method == "HEAD"))
                return
            self._send_json({"ok": False, "error": "Méthode non autorisée."}, status=405)
            return

        if method == "HEAD":
            self._send_json({"ok": False, "error": "Méthode non autorisée."}, status=405, head_only=True)
            return

        conn = get_connection()
        try:
            ok_gate, _user = enforce_central_api_gate(self, conn, method, path)
            if not ok_gate:
                return
            if method == "GET":
                self._handle_api_get(conn, path, parse_qs(parsed.query))
            elif method == "POST":
                self._handle_api_post(conn, path, self._read_json_body())
            elif method == "PUT":
                self._handle_api_put(conn, path, self._read_json_body())
            elif method == "DELETE":
                self._handle_api_delete(conn, path)
            else:
                self._send_json({"ok": False, "error": "Méthode non autorisée."}, status=405)
        except pp.LockedError as exc:
            try:
                conn.rollback()
            except Exception:
                pass
            self._send_json({"ok": False, "verrouille": True, "error": str(exc)}, status=423)
        except PermissionError as exc:  # v7.7 : période de caisse clôturée, action réservée
            try:
                conn.rollback()
            except Exception:
                pass
            self._send_json({"ok": False, "periode_cloturee": True, "error": traduire_erreur(exc)}, status=403)
        except ValueError as exc:
            try:
                conn.rollback()
            except Exception:
                pass
            self._send_json({"ok": False, "error": traduire_erreur(exc)}, status=400)
        except Exception as exc:
            try:
                conn.rollback()
            except Exception:
                pass
            traceback.print_exc()  # détail technique (anglais) conservé dans la console / le journal
            if isinstance(exc, (KeyError, sqlite3.IntegrityError)):
                self._send_json({"ok": False, "error": traduire_erreur(exc)}, status=400)
            else:
                self._send_json({"ok": False, "error": traduire_erreur(exc)}, status=500)
        finally:
            try:
                conn.close()
            except Exception:
                pass
            self._release_numbering_lock()
            _REQUEST_CTX.client_ip = ""

    def _hold_numbering_lock(self):
        """Verrou de numérotation tenu jusqu'à la fin de la requête (commit compris)."""
        if not getattr(self, "_num_lock_held", False):
            caisse_mod.NUMEROTATION_LOCK.acquire()
            self._num_lock_held = True

    def _release_numbering_lock(self):
        if getattr(self, "_num_lock_held", False):
            self._num_lock_held = False
            try:
                caisse_mod.NUMEROTATION_LOCK.release()
            except RuntimeError:
                pass

    def do_GET(self):
        self._dispatch("GET")

    def do_HEAD(self):
        self._dispatch("HEAD")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    # ---------------- ROUTES GET ----------------
    def _handle_api_get(self, conn, path, qs):
        cur = conn.cursor()
        params = get_params_dict(conn)

        # Route publique : métadonnées de l'établissement uniquement (aucune énumération des comptes — v7.4)
        if path == "/api/auth/public_profiles":
            auth_routes.handle_public_profiles(self, conn, params)
            return

        user = self._get_authenticated_user(conn)
        if not user:
            self._send_json({"ok": False, "auth_required": True, "error": "Veuillez vous connecter."}, status=401)
            return

        # v7.5 « Les Petits Plus » (libellés, verrous, suivi enseignants, actes, à propos…)
        if petits_plus_routes.handle_get(self, conn, path, qs, user):
            return
        # v7.8 « Pilotage » : alertes pédagogiques, progression, journal lisible
        if pilotage_routes.handle_get(self, conn, path, qs, user, compute_class_bulletins):
            return

        if path == "/api/auth/me":
            self._send_json({"ok": True, "user": user})
            return

        if path == "/api/qr_pairing/etat":
            token = (qs.get("token", [""])[0] or "").strip()
            self._send_json({"ok": True, **qrp.etat_token(conn, token, user["id"])})
            return

        if path == "/api/nebula/alertes_securite":
            self._send_json({"ok": True, "alertes": list_active_security_alerts(conn, limit=50)})
            return

        if path == "/api/nebula/backups/telecharger_chiffree":
            fn = os.path.basename((qs.get("filename", [""])[0] or "").strip())
            fp = os.path.join(BACKUP_DIR, fn)
            if not fn.endswith(".biolab_enc") or not os.path.isfile(fp):
                self._send_json({"ok": False, "error": "Sauvegarde chiffrée introuvable."}, status=404)
                return
            with open(fp, "rb") as f_enc:
                self._send_bytes(f_enc.read(), "application/octet-stream", filename=fn)
            return

        if path == "/api/nebula/badges":
            _ensure_sync_table(conn)
            role = user["role"]
            trim_act = int(params.get("trimestre_actif", "1") or 1)
            badges = {"eleves": 0, "notes_attente": 0, "impayes": 0, "sync": 0, "salles_prof": 0}

            if role in ("DIRECTEUR", "CENSEUR"):
                badges["eleves"] = cur.execute("SELECT COUNT(*) FROM eleves WHERE statut_actif='Actif'").fetchone()[0]
                attendu = cur.execute(
                    """SELECT COUNT(*) FROM eleves e
                       JOIN classe_matieres cm ON cm.classe_id = e.classe_id
                       WHERE e.statut_actif='Actif'"""
                ).fetchone()[0]
                saisi = cur.execute(
                    """SELECT COUNT(*) FROM notes n
                       JOIN eleves e ON e.id = n.eleve_id
                       WHERE e.statut_actif='Actif' AND n.trimestre = ?
                         AND (TRIM(n.devoir1) != '' OR TRIM(n.composition) != '' OR n.dispense = 1)""",
                    (trim_act,),
                ).fetchone()[0]
                badges["notes_attente"] = max(0, attendu - saisi)

            if role in ("DIRECTEUR", "INTENDANT"):
                cur.execute(
                    """SELECT COUNT(*) FROM eleves e
                       WHERE e.statut_actif='Actif' AND e.total_frais_du > COALESCE(
                         (SELECT SUM(p.montant) FROM paiements p WHERE p.eleve_id = e.id AND p.annule = 0), 0
                       )"""
                )
                badges["impayes"] = cur.fetchone()[0]

            if role == "PROFESSEUR" and user.get("enseignant_id"):
                eid = int(user["enseignant_id"])
                badges["salles_prof"] = cur.execute("SELECT COUNT(*) FROM classe_matieres WHERE enseignant_id = ?", (eid,)).fetchone()[0]
                att_p = cur.execute(
                    """SELECT COUNT(*) FROM eleves e
                       JOIN classe_matieres cm ON cm.classe_id = e.classe_id
                       WHERE e.statut_actif='Actif' AND cm.enseignant_id = ?""",
                    (eid,),
                ).fetchone()[0]
                sai_p = cur.execute(
                    """SELECT COUNT(*) FROM notes n
                       JOIN classe_matieres cm ON cm.classe_id = n.classe_id AND cm.matiere_id = n.matiere_id
                       JOIN eleves e ON e.id = n.eleve_id
                       WHERE e.statut_actif='Actif' AND cm.enseignant_id = ? AND n.trimestre = ?
                         AND (TRIM(n.devoir1) != '' OR TRIM(n.composition) != '' OR n.dispense = 1)""",
                    (eid, trim_act),
                ).fetchone()[0]
                badges["notes_attente"] = max(0, att_p - sai_p)

            badges["sync"] = cur.execute("SELECT COUNT(*) FROM journal_synchronisations").fetchone()[0]
            self._send_json({"ok": True, "badges": badges})
            return

        if path == "/api/nebula/notifications":
            items = build_nebula_notifications(conn, user)
            self._send_json({"ok": True, "notifications": items})
            return

        if path == "/api/nebula/search":
            q_str = (qs.get("q", [""])[0] or "").strip()
            hits = run_global_omnibox_search(conn, user, q_str)
            self._send_json({"ok": True, "results": hits})
            return

        if path == "/api/nebula/controle_pedagogique":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            cid = int(qs.get("classe_id", ["1"])[0] or 1)
            trim = int(qs.get("trimestre", [params.get("trimestre_actif", "1")])[0] or 1)
            rep = compute_pedagogical_control_report(conn, cid, trim, compute_class_bulletins)
            self._send_json(rep)
            return

        if path == "/api/nebula/sessions":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            tok_cur = self._extract_token()
            self._send_json({
                "ok": True,
                "sessions": list_active_sessions(conn, current_token=tok_cur),
                "reseau_local_autorise": params.get("reseau_local_autorise", "0") == "1",
                "ips_locales": get_local_lan_ips(),
            })
            return

        if path == "/api/nebula/archives":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            _phrase_arch = get_backup_passphrase(conn)
            self._send_json({
                "ok": True,
                "archives": list_readonly_archives(passphrase=_phrase_arch),
                "derniere_sauvegarde": get_latest_backup_info(),
                "chiffrement_auto_actif": is_backup_encryption_active(conn),
            })
            return

        if path == "/api/nebula/archives/consulter":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            fn = (qs.get("filename", [""])[0] or "").strip()
            try:
                data_arch = inspect_archive_readonly(fn, passphrase=get_backup_passphrase(conn))
                self._send_json(data_arch)
            except Exception as e_ar:
                self._send_json({"ok": False, "error": str(e_ar)}, status=400)
            return

        if path == "/api/nebula/eleve_parcours":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            eid = int(qs.get("eleve_id", ["0"])[0] or 0)
            res_p = build_student_school_history(conn, eid, user, compute_class_bulletins)
            self._send_json(res_p, status=200 if res_p.get("ok") else 404)
            return

        if path == "/api/nebula/statistiques_pedagogiques":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            cid = int(qs.get("classe_id", ["1"])[0] or 1)
            trim = int(qs.get("trimestre", [params.get("trimestre_actif", "1")])[0] or 1)
            res_st = compute_pedagogical_statistics(conn, cid, trim, user, compute_class_bulletins)
            self._send_json(res_st, status=200 if res_st.get("ok") else 403)
            return

        if path == "/api/nebula/clotures_financieres":
            if not self._require_roles(user, ("DIRECTEUR", "INTENDANT")):
                return
            d_deb = (qs.get("periode_debut", [datetime.now().strftime("%Y-01-01")])[0] or "").strip()
            d_fin = (qs.get("periode_fin", [datetime.now().strftime("%Y-%m-%d")])[0] or "").strip()
            self._send_json({
                "ok": True,
                "apercu_periode": compute_financial_period_summary(conn, d_deb, d_fin),
                "clotures": list_financial_closures(conn),
            })
            return

        if path == "/api/nebula/documents_archives":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            doc_id = (qs.get("id", [""])[0] or "").strip()
            if doc_id:
                det = get_archived_document_detail(conn, int(doc_id))
                if not det:
                    self._send_json({"ok": False, "error": "Document archivé introuvable."}, status=404)
                else:
                    self._send_json({"ok": True, "document": det})
                return
            q_f = (qs.get("q", [""])[0] or "").strip()
            t_f = (qs.get("type", [""])[0] or "").strip()
            self._send_json({"ok": True, **list_archived_documents(conn, search_q=q_f, type_filter=t_f)})
            return

        if path == "/api/nebula/audit_et_etat":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            q_a = (qs.get("q", [""])[0] or "").strip()
            act_f = (qs.get("action", [""])[0] or "").strip()
            self._send_json({
                "ok": True,
                "audit": query_audit_history(conn, search_q=q_a, action_filter=act_f),
                "etat_technique": build_technical_health_status(conn, local_ips=get_local_lan_ips()),
            })
            return

        if path == "/api/nebula/photos_eleves":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            cid_p = int(qs.get("classe_id", ["0"])[0] or 0)
            eid_p = int(qs.get("eleve_id", ["0"])[0] or 0)
            self._send_json({"ok": True, "photos": get_student_photos_map(conn, classe_id=cid_p, eleve_id=eid_p)})
            return

        if path == "/api/nebula/conseil_palmares":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            cid_c = int(qs.get("classe_id", ["1"])[0] or 1)
            trim_c = int(qs.get("trimestre", [params.get("trimestre_actif", "1")])[0] or 1)
            self._send_json(build_conseil_et_palmares_classe(conn, cid_c, trim_c, compute_class_bulletins))
            return

        if path == "/api/nebula/examens":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            cid_ex = int(qs.get("classe_id", ["4"])[0] or 4)
            trim_ex = int(qs.get("trimestre", [params.get("trimestre_actif", "1")])[0] or 1)
            self._send_json(build_examens_et_orientation(conn, cid_ex, trim_ex, compute_class_bulletins))
            return

        if path == "/api/nebula/vie_scolaire_parents":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "INTENDANT")):
                return
            cid_vp = int(qs.get("classe_id", ["0"])[0] or 0)
            trim_vp = int(qs.get("trimestre", [params.get("trimestre_actif", "1")])[0] or 1)
            self._send_json(list_vie_scolaire_et_campagnes(conn, cid_vp, trim_vp, user, compute_class_bulletins))
            return

        if path == "/api/nebula/diagnostic_mise_en_service":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            self._send_json(build_diagnostic_mise_en_service(conn))
            return

        if path == "/api/export/modele_rentree_complet.xlsx":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            xlsx_bytes = build_modele_rentree_xlsx(conn)
            self._send_bytes(
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                filename="Modele_Rentree_Complet_CEG_Diabo.xlsx",
            )
            return

        if path == "/api/imprimantes/detecter":
            info_p = detect_system_printers()
            self._send_json({"ok": True, **info_p})
            return

        ref_year = get_ref_year(params)

        if path == "/api/bootstrap":
            # Cloisonnement strict : un PROFESSEUR ne voit QUE les classes et matières qu'il tient !
            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    """SELECT DISTINCT c.*, e.nom_complet AS pp_nom,
                              (SELECT COUNT(*) FROM eleves el WHERE el.classe_id = c.id AND el.statut_actif = 'Actif') AS nb_eleves,
                              (SELECT COUNT(*) FROM eleves el WHERE el.classe_id = c.id AND el.statut_actif = 'Actif' AND el.sexe = 'F') AS nb_filles,
                              (SELECT COUNT(*) FROM eleves el WHERE el.classe_id = c.id AND el.statut_actif = 'Actif' AND el.sexe = 'M') AS nb_garcons,
                              1 AS nb_matieres
                       FROM classes c
                       JOIN classe_matieres cm ON cm.classe_id = c.id AND cm.enseignant_id = ?
                       LEFT JOIN enseignants e ON e.id = c.prof_principal_id
                       ORDER BY c.ordre ASC, c.nom ASC""",
                    (ens_id,),
                )
                classes = [dict(r) for r in cur.fetchall()]
                cur.execute(
                    """SELECT DISTINCT m.*
                       FROM matieres m
                       JOIN classe_matieres cm ON cm.matiere_id = m.id AND cm.enseignant_id = ?
                       ORDER BY m.ordre ASC""",
                    (ens_id,),
                )
                matieres = [dict(r) for r in cur.fetchall()]
                self._send_json({
                    "ok": True,
                    "user": user,
                    "parametres": strip_private_params(params),
                    "classes": classes,
                    "matieres": matieres,
                    "enseignants": [],
                    "mode_formation": TRAINING_MODE["enabled"],
                })
                return

            cur.execute(
                """SELECT c.*, e.nom_complet AS pp_nom,
                          (SELECT COUNT(*) FROM eleves el WHERE el.classe_id = c.id AND el.statut_actif = 'Actif') AS nb_eleves,
                          (SELECT COUNT(*) FROM eleves el WHERE el.classe_id = c.id AND el.statut_actif = 'Actif' AND el.sexe = 'F') AS nb_filles,
                          (SELECT COUNT(*) FROM eleves el WHERE el.classe_id = c.id AND el.statut_actif = 'Actif' AND el.sexe = 'M') AS nb_garcons,
                          (SELECT COUNT(*) FROM classe_matieres cm WHERE cm.classe_id = c.id) AS nb_matieres
                   FROM classes c
                   LEFT JOIN enseignants e ON e.id = c.prof_principal_id
                   ORDER BY c.ordre ASC, c.nom ASC"""
            )
            classes = [dict(r) for r in cur.fetchall()]

            matieres = []
            enseignants = []
            if user["role"] in ("DIRECTEUR", "CENSEUR"):
                cur.execute("SELECT * FROM matieres ORDER BY ordre ASC, nom ASC")
                matieres = [dict(r) for r in cur.fetchall()]
                enseignants = get_enriched_enseignants(conn)

            self._send_json({
                "ok": True,
                "user": user,
                "parametres": strip_private_params(params),
                "classes": classes,
                "matieres": matieres,
                "enseignants": enseignants,
                "mode_formation": TRAINING_MODE["enabled"],
            })
            return

        if path == "/api/prof/mon_espace":
            if not self._require_roles(user, ("PROFESSEUR",)):
                return
            ens_id = int(user.get("enseignant_id") or 0)
            cur.execute(
                """SELECT e.*, m1.nom AS matiere_1_nom, m2.nom AS matiere_2_nom
                   FROM enseignants e
                   LEFT JOIN matieres m1 ON m1.id = e.matiere_id_1
                   LEFT JOIN matieres m2 ON m2.id = e.matiere_id_2
                   WHERE e.id = ?""",
                (ens_id,),
            )
            prof_row = cur.fetchone()
            if not prof_row:
                self._send_json({"ok": False, "error": "Fiche professeur introuvable."}, status=404)
                return

            trim_actif = int(params.get("trimestre_actif", "1") or 1)
            cur.execute(
                """SELECT cm.classe_id, c.nom AS classe_nom, c.niveau, c.serie, c.salle,
                          cm.matiere_id, m.nom AS matiere_nom, m.code AS matiere_code,
                          cm.coefficient, cm.volume_horaire,
                          (SELECT COUNT(*) FROM eleves el
                           LEFT JOIN notes n ON n.eleve_id = el.id AND n.matiere_id = cm.matiere_id AND n.trimestre = ?
                           WHERE el.classe_id = c.id AND el.statut_actif = 'Actif' AND COALESCE(n.dispense, 0) = 0) AS nb_participants
                   FROM classe_matieres cm
                   JOIN classes c ON c.id = cm.classe_id
                   JOIN matieres m ON m.id = cm.matiere_id
                   WHERE cm.enseignant_id = ?
                   ORDER BY c.ordre ASC, m.ordre ASC""",
                (trim_actif, ens_id),
            )
            affectations = [dict(r) for r in cur.fetchall()]

            cur.execute(
                """SELECT edt.*, c.nom AS classe_nom, m.nom AS matiere_nom, m.code AS matiere_code
                   FROM emplois_du_temps edt
                   JOIN classes c ON c.id = edt.classe_id
                   JOIN matieres m ON m.id = edt.matiere_id
                   WHERE edt.enseignant_id = ?
                   ORDER BY CASE edt.jour
                       WHEN 'Lundi' THEN 1 WHEN 'Mardi' THEN 2 WHEN 'Mercredi' THEN 3
                       WHEN 'Jeudi' THEN 4 WHEN 'Vendredi' THEN 5 WHEN 'Samedi' THEN 6 ELSE 7 END,
                       edt.ordre_creneau ASC, edt.creneau ASC""",
                (ens_id,),
            )
            edt_rows = [dict(r) for r in cur.fetchall()]
            self._send_json({
                "ok": True,
                "professeur": dict(prof_row),
                "affectations": affectations,
                "emploi_du_temps": edt_rows,
            })
            return

        if path == "/api/enseignants":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            self._send_json({"ok": True, "enseignants": get_enriched_enseignants(conn)})
            return

        if path == "/api/emplois_du_temps":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            ens_q = int(qs.get("enseignant_id", ["0"])[0] or 0)
            if user["role"] == "PROFESSEUR":
                ens_q = int(user.get("enseignant_id") or 0)
            where_sql = "WHERE edt.enseignant_id = ?" if ens_q > 0 else ""
            args = (ens_q,) if ens_q > 0 else ()
            cur.execute(
                f"""SELECT edt.*, e.nom_complet AS enseignant_nom, c.nom AS classe_nom,
                           m.nom AS matiere_nom, m.code AS matiere_code
                    FROM emplois_du_temps edt
                    JOIN enseignants e ON e.id = edt.enseignant_id
                    JOIN classes c ON c.id = edt.classe_id
                    JOIN matieres m ON m.id = edt.matiere_id
                    {where_sql}
                    ORDER BY CASE edt.jour
                        WHEN 'Lundi' THEN 1 WHEN 'Mardi' THEN 2 WHEN 'Mercredi' THEN 3
                        WHEN 'Jeudi' THEN 4 WHEN 'Vendredi' THEN 5 WHEN 'Samedi' THEN 6 ELSE 7 END,
                        edt.ordre_creneau ASC, edt.creneau ASC""",
                args,
            )
            self._send_json({"ok": True, "creneaux": [dict(r) for r in cur.fetchall()]})
            return

        if path == "/api/dashboard":
            # Seul le Directeur (administrateur principal) a accès au tableau de bord général complet
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            today_str = datetime.now().strftime("%Y-%m-%d")
            month_prefix = today_str[:7]

            cur.execute("SELECT COUNT(*) AS total, SUM(CASE WHEN sexe='F' THEN 1 ELSE 0 END) AS filles, SUM(CASE WHEN sexe='M' THEN 1 ELSE 0 END) AS garcons, SUM(CASE WHEN est_edi=1 THEN 1 ELSE 0 END) AS edi, SUM(total_frais_du) AS total_attendu FROM eleves WHERE statut_actif = 'Actif'")
            el_stat = dict(cur.fetchone())

            cur.execute("SELECT COUNT(*) AS nb_classes FROM classes")
            nb_classes = cur.fetchone()["nb_classes"]

            cur.execute("SELECT COUNT(*) AS nb_profs, SUM(CASE WHEN statut LIKE 'Vacataire%' THEN 1 ELSE 0 END) AS nb_vacataires, SUM(taux_horaire * heures_mois) AS masse_vacataires FROM enseignants WHERE actif = 1")
            prof_stat = dict(cur.fetchone())

            cur.execute("SELECT COALESCE(SUM(montant), 0) AS encaisse_total FROM paiements WHERE annule = 0")
            encaisse_total = cur.fetchone()["encaisse_total"]

            cur.execute("SELECT COALESCE(SUM(montant), 0) AS paiements_jour FROM paiements WHERE annule = 0 AND date_paiement = ?", (today_str,))
            paiements_jour = cur.fetchone()["paiements_jour"]

            cur.execute("SELECT COALESCE(SUM(montant), 0) AS revenus_mois FROM paiements WHERE annule = 0 AND substr(date_paiement, 1, 7) = ?", (month_prefix,))
            revenus_mois = cur.fetchone()["revenus_mois"]

            cur.execute("SELECT COALESCE(SUM(montant), 0) AS depenses_total FROM depenses WHERE annule = 0")
            depenses_total = cur.fetchone()["depenses_total"]

            cur.execute(
                """SELECT substr(date_paiement, 1, 7) AS mois, SUM(montant) AS total
                   FROM paiements WHERE annule = 0
                   GROUP BY substr(date_paiement, 1, 7)
                   ORDER BY mois ASC"""
            )
            courbe_mois = [dict(r) for r in cur.fetchall()]

            cur.execute(
                """SELECT mode_paiement, SUM(montant) AS total, COUNT(*) AS nb
                   FROM paiements WHERE annule = 0
                   GROUP BY mode_paiement ORDER BY total DESC"""
            )
            repartition_modes = [dict(r) for r in cur.fetchall()]

            cur.execute(
                """SELECT c.id, c.nom, c.cycle, c.serie, c.salle,
                          COUNT(e.id) AS inscrits,
                          SUM(CASE WHEN e.sexe = 'F' THEN 1 ELSE 0 END) AS filles,
                          SUM(CASE WHEN e.sexe = 'M' THEN 1 ELSE 0 END) AS garcons,
                          COALESCE(SUM(e.total_frais_du), 0) AS attendu,
                          COALESCE((SELECT SUM(p.montant) FROM paiements p JOIN eleves e2 ON e2.id = p.eleve_id WHERE e2.classe_id = c.id AND e2.statut_actif='Actif' AND p.annule = 0), 0) AS paye
                   FROM classes c
                   LEFT JOIN eleves e ON e.classe_id = c.id AND e.statut_actif = 'Actif'
                   GROUP BY c.id
                   ORDER BY c.ordre ASC"""
            )
            bilan_classes = [dict(r) for r in cur.fetchall()]

            cur.execute(
                """SELECT p.*, e.nom, e.prenom, e.matricule, c.nom AS classe_nom
                   FROM paiements p
                   JOIN eleves e ON e.id = p.eleve_id
                   JOIN classes c ON c.id = e.classe_id
                   WHERE p.annule = 0
                   ORDER BY p.id DESC LIMIT 6"""
            )
            derniers_paiements = [dict(r) for r in cur.fetchall()]

            total_attendu = int(el_stat["total_attendu"] or 0)
            taux_recouv = round_school(100.0 * encaisse_total / total_attendu) if total_attendu > 0 else 0.0

            self._send_json({
                "ok": True,
                "kpis": {
                    "total_eleves": int(el_stat["total"] or 0),
                    "filles": int(el_stat["filles"] or 0),
                    "garcons": int(el_stat["garcons"] or 0),
                    "edi": int(el_stat["edi"] or 0),
                    "nb_classes": nb_classes,
                    "nb_profs": int(prof_stat["nb_profs"] or 0),
                    "nb_vacataires": int(prof_stat["nb_vacataires"] or 0),
                    "masse_vacataires": int(prof_stat["masse_vacataires"] or 0),
                    "paiements_jour": int(paiements_jour),
                    "revenus_mois": int(revenus_mois),
                    "encaisse_total": int(encaisse_total),
                    "total_attendu": total_attendu,
                    "reste_a_recouvrer": max(0, total_attendu - int(encaisse_total)),
                    "taux_recouvrement": taux_recouv,
                    "depenses_total": int(depenses_total),
                    "solde_caisse": int(encaisse_total) - int(depenses_total),
                },
                "courbe_mois": courbe_mois,
                "repartition_modes": repartition_modes,
                "bilan_classes": bilan_classes,
                "derniers_paiements": derniers_paiements,
                "derniere_sauvegarde": get_latest_backup_info(),
            })
            return

        if path == "/api/eleves":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "INTENDANT")):
                return
            cur.execute(
                """SELECT e.*, c.nom AS classe_nom, c.cycle, c.serie,
                          COALESCE((SELECT SUM(p.montant) FROM paiements p WHERE p.eleve_id = e.id AND p.annule = 0), 0) AS total_paye
                   FROM eleves e
                   JOIN classes c ON c.id = e.classe_id
                   ORDER BY e.statut_actif ASC, c.ordre ASC, e.nom COLLATE NOCASE ASC, e.prenom COLLATE NOCASE ASC"""
            )
            rows = []
            for r in cur.fetchall():
                d = dict(r)
                d["date_naissance_fr"] = format_date_naissance_fr(d.get("date_naissance"))
                d["reste_a_payer"] = max(0, int(d["total_frais_du"]) - int(d["total_paye"]))
                d["a_jour"] = d["reste_a_payer"] <= 0
                try:
                    d["frais_annexes"] = json.loads(d.get("frais_annexes_json") or "[]")
                except Exception:
                    d["frais_annexes"] = []
                rows.append(d)
            self._send_json({"ok": True, "eleves": rows})
            return

        if path == "/api/fiche_classe":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            cid = int(qs.get("classe_id", ["0"])[0])
            mid = int(qs.get("matiere_id", ["0"])[0])
            trim = int(qs.get("trimestre", ["1"])[0])

            # Si PROFESSEUR : accès autorisé UNIQUEMENT à ses propres classes et matières !
            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    "SELECT 1 FROM classe_matieres WHERE classe_id = ? AND matiere_id = ? AND enseignant_id = ?",
                    (cid, mid, ens_id),
                )
                if not cur.fetchone():
                    self._send_json({"ok": False, "error": "Accès refusé : cette classe ou matière ne vous est pas attribuée."}, status=403)
                    return

            cur.execute(
                """SELECT c.*, ens.nom_complet AS pp_nom
                   FROM classes c LEFT JOIN enseignants ens ON ens.id = c.prof_principal_id
                   WHERE c.id = ?""",
                (cid,),
            )
            cl = cur.fetchone()
            if not cl:
                self._send_json({"ok": False, "error": "Classe introuvable"}, status=404)
                return

            matiere_info = None
            notes_map = {}
            if mid > 0:
                cur.execute(
                    """SELECT m.nom AS matiere_nom, m.code, cm.coefficient, ens.nom_complet AS prof_nom
                       FROM classe_matieres cm
                       JOIN matieres m ON m.id = cm.matiere_id
                       LEFT JOIN enseignants ens ON ens.id = cm.enseignant_id
                       WHERE cm.classe_id = ? AND cm.matiere_id = ?""",
                    (cid, mid),
                )
                mr = cur.fetchone()
                if mr:
                    matiere_info = dict(mr)
                cur.execute(
                    "SELECT * FROM notes WHERE classe_id = ? AND matiere_id = ? AND trimestre = ?",
                    (cid, mid, trim),
                )
                notes_map = {r["eleve_id"]: dict(r) for r in cur.fetchall()}

            cur.execute(
                "SELECT * FROM eleves WHERE classe_id = ? AND statut_actif = 'Actif' ORDER BY nom COLLATE NOCASE ASC, prenom COLLATE NOCASE ASC",
                (cid,),
            )
            eleves_out = []
            for r in cur.fetchall():
                nr = notes_map.get(r["id"], {})
                # Le professeur ne voit que les élèves qui participent à sa matière (non dispensés)
                if user["role"] == "PROFESSEUR" and int(nr.get("dispense", 0) or 0) == 1:
                    continue
                eleves_out.append({
                    "eleve_id": r["id"],
                    "matricule": r["matricule"],
                    "nom": r["nom"],
                    "prenom": r["prenom"],
                    "nom_prenoms": f"{r['nom']} {r['prenom']}",
                    "sexe": r["sexe"],
                    "date_naissance": r["date_naissance"],
                    "date_naissance_fr": format_date_naissance_fr(r["date_naissance"]),
                    "note1": nr.get("devoir1", "") if mid > 0 else "",
                    "note2": nr.get("devoir2", "") if mid > 0 else "",
                    "note3": nr.get("devoir3", "") if mid > 0 else "",
                    "compo": nr.get("composition", "") if mid > 0 else "",
                })

            self._send_json({
                "ok": True,
                "classe": dict(cl),
                "trimestre": trim,
                "matiere": matiere_info,
                "eleves": eleves_out,
            })
            return

        if path == "/api/cahier_textes":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            cid = int(qs.get("classe_id", ["0"])[0])
            mid = int(qs.get("matiere_id", ["0"])[0])
            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    "SELECT 1 FROM classe_matieres WHERE classe_id = ? AND matiere_id = ? AND enseignant_id = ?",
                    (cid, mid, ens_id),
                )
                if not cur.fetchone():
                    self._send_json({"ok": False, "error": "Accès refusé : cette classe ou matière ne vous est pas attribuée."}, status=403)
                    return
            self._send_json({
                "ok": True,
                "programme": ct.list_programme(conn, cid, mid),
                "seances": ct.list_seances(conn, cid, mid),
                "progression": ct.compute_progression(conn, cid, mid),
            })
            return

        if path == "/api/rattrapage":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            cid = int(qs.get("classe_id", ["0"])[0])
            mid = int(qs.get("matiere_id", ["0"])[0])
            trim = int(qs.get("trimestre", ["1"])[0])
            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    "SELECT 1 FROM classe_matieres WHERE classe_id = ? AND matiere_id = ? AND enseignant_id = ?",
                    (cid, mid, ens_id),
                )
                if not cur.fetchone():
                    self._send_json({"ok": False, "error": "Accès refusé : cette classe ou matière ne vous est pas attribuée."}, status=403)
                    return
            self._send_json({
                "ok": True,
                "programme": ct.list_programme(conn, cid, mid),
                "candidats": rtg.list_candidats_rattrapage(conn, cid, mid, trim),
                "rattrapages": rtg.list_rattrapages(conn, cid, mid),
            })
            return

        if path.startswith("/api/rattrapage/") and path.split("/")[-1].isdigit():
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            rid = int(path.split("/")[-1])
            detail = rtg.get_rattrapage_detail(conn, rid)
            if not detail:
                self._send_json({"ok": False, "error": "Rattrapage introuvable."}, status=404)
                return
            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    "SELECT 1 FROM classe_matieres WHERE classe_id = ? AND matiere_id = ? AND enseignant_id = ?",
                    (detail["classe_id"], detail["matiere_id"], ens_id),
                )
                if not cur.fetchone():
                    self._send_json({"ok": False, "error": "Accès refusé : cette classe ou matière ne vous est pas attribuée."}, status=403)
                    return
            self._send_json({"ok": True, "rattrapage": detail})
            return

        if path.startswith("/api/classes/") and path.endswith("/matieres"):
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            cid = int(path.split("/")[3])
            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    """SELECT cm.*, m.code, m.nom AS matiere_nom, m.categorie,
                              e.nom_complet AS enseignant_nom
                       FROM classe_matieres cm
                       JOIN matieres m ON m.id = cm.matiere_id
                       LEFT JOIN enseignants e ON e.id = cm.enseignant_id
                       WHERE cm.classe_id = ? AND cm.enseignant_id = ?
                       ORDER BY m.ordre ASC, m.nom ASC""",
                    (cid, ens_id),
                )
            else:
                cur.execute(
                    """SELECT cm.*, m.code, m.nom AS matiere_nom, m.categorie,
                              e.nom_complet AS enseignant_nom
                       FROM classe_matieres cm
                       JOIN matieres m ON m.id = cm.matiere_id
                       LEFT JOIN enseignants e ON e.id = cm.enseignant_id
                       WHERE cm.classe_id = ?
                       ORDER BY m.ordre ASC, m.nom ASC""",
                    (cid,),
                )
            self._send_json({"ok": True, "matieres_classe": [dict(r) for r in cur.fetchall()]})
            return

        if path == "/api/notes_grille":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            cid = int(qs.get("classe_id", ["0"])[0])
            mid = int(qs.get("matiere_id", ["0"])[0])
            trim = int(qs.get("trimestre", ["1"])[0])

            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    "SELECT 1 FROM classe_matieres WHERE classe_id = ? AND matiere_id = ? AND enseignant_id = ?",
                    (cid, mid, ens_id),
                )
                if not cur.fetchone():
                    self._send_json({"ok": False, "error": "Accès refusé : cette salle ou matière ne fait pas partie de vos classes attribuées."}, status=403)
                    return

            cur.execute(
                "SELECT nb_devoirs, has_compo, verrouille FROM config_eval_trimestre WHERE classe_id = ? AND matiere_id = ? AND trimestre = ?",
                (cid, mid, trim),
            )
            cfg = cur.fetchone()
            cfg_dict = dict(cfg) if cfg else {"nb_devoirs": 2, "has_compo": 1, "verrouille": 0}
            t_locked, locked_by, locked_at = is_trimester_locked(conn, cid, trim)

            cur.execute(
                "SELECT coefficient FROM classe_matieres WHERE classe_id = ? AND matiere_id = ?",
                (cid, mid),
            )
            cm_row = cur.fetchone()
            coef = int(cm_row["coefficient"]) if cm_row else 2

            cur.execute(
                "SELECT * FROM eleves WHERE classe_id = ? AND statut_actif = 'Actif' ORDER BY nom COLLATE NOCASE ASC, prenom COLLATE NOCASE ASC",
                (cid,),
            )
            eleves = [dict(r) for r in cur.fetchall()]

            cur.execute(
                "SELECT * FROM notes WHERE classe_id = ? AND matiere_id = ? AND trimestre = ?",
                (cid, mid, trim),
            )
            notes_map = {r["eleve_id"]: dict(r) for r in cur.fetchall()}

            lignes = []
            for el in eleves:
                nr = notes_map.get(el["id"], {})
                # Le professeur ne voit que les élèves qui participent à sa matière (non dispensés)
                if user["role"] == "PROFESSEUR" and int(nr.get("dispense", 0) or 0) == 1:
                    continue
                calc = compute_diabo_subject_grade(
                    nr.get("devoir1", ""),
                    nr.get("devoir2", ""),
                    nr.get("devoir3", ""),
                    nr.get("composition", ""),
                    nb_devoirs=cfg_dict["nb_devoirs"],
                    has_compo=cfg_dict["has_compo"],
                    is_dispense=nr.get("dispense", 0),
                )
                moy_t = calc["moy_trim"]
                lignes.append({
                    "eleve_id": el["id"],
                    "matricule": el["matricule"],
                    "nom": el["nom"],
                    "prenom": el["prenom"],
                    "date_naissance": el.get("date_naissance", ""),
                    "date_naissance_fr": format_date_naissance_fr(el.get("date_naissance")),
                    "sexe": el["sexe"],
                    "devoir1": nr.get("devoir1", ""),
                    "devoir2": nr.get("devoir2", ""),
                    "devoir3": nr.get("devoir3", ""),
                    "composition": nr.get("composition", ""),
                    "dispense": int(nr.get("dispense", 0) or 0),
                    "appreciation_perso": nr.get("appreciation_perso", ""),
                    "moy_devoirs": calc["moy_devoirs"],
                    "moyenne": moy_t,
                    "coefficient": coef,
                    "points": round_school(moy_t * coef) if moy_t is not None else None,
                    "status": calc["status"],
                    "detail_calcul": calc["detail"],
                    "appreciation_auto": appreciation_for_grade(moy_t),
                })

            self._send_json({
                "ok": True,
                "config": cfg_dict,
                "trimestre_verrouille": t_locked,
                "verrouille_par": locked_by,
                "verrouille_le": locked_at,
                "coefficient": coef,
                "lignes": lignes,
            })
            return

        if path == "/api/bulletins":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            cid = int(qs.get("classe_id", ["0"])[0])
            trim = int(qs.get("trimestre", ["1"])[0])
            res = compute_class_bulletins(conn, cid, trim)
            if not res:
                self._send_json({"ok": False, "error": "Classe introuvable"}, status=404)
                return
            self._send_json({"ok": True, **res})
            return

        if path == "/api/bulletins_etablissement":
            # Regroupe en lecture seule les bulletins déjà calculés par compute_class_bulletins
            # (même fonction, mêmes règles que l'impression par classe) pour tout l'établissement.
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            trim = int(qs.get("trimestre", ["1"])[0])
            cur.execute("SELECT id FROM classes ORDER BY ordre ASC")
            classes_out = []
            total_eleves = 0
            for row in cur.fetchall():
                res_cl = compute_class_bulletins(conn, row["id"], trim)
                if not res_cl or not res_cl.get("bulletins"):
                    continue
                classes_out.append(res_cl)
                total_eleves += len(res_cl["bulletins"])
            self._send_json({
                "ok": True,
                "trimestre": trim,
                "classes": classes_out,
                "total_classes": len(classes_out),
                "total_eleves": total_eleves,
            })
            return

        if path == "/api/vie_scolaire":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            cid = int(qs.get("classe_id", ["0"])[0])
            trim = int(qs.get("trimestre", ["1"])[0])
            t_locked, locked_by, _ = is_trimester_locked(conn, cid, trim)
            cur.execute(
                """SELECT e.id AS eleve_id, e.matricule, e.nom, e.prenom, e.sexe,
                          COALESCE(vs.absences_justifiees_h, 0) AS absences_justifiees_h,
                          COALESCE(vs.absences_non_justifiees_h, 0) AS absences_non_justifiees_h,
                          COALESCE(vs.retards, 0) AS retards,
                          COALESCE(vs.conduite_statut, 'RAS') AS conduite_statut,
                          COALESCE(vs.sanctions, '') AS sanctions
                   FROM eleves e
                   LEFT JOIN vie_scolaire vs ON vs.eleve_id = e.id AND vs.trimestre = ?
                   WHERE e.classe_id = ? AND e.statut_actif = 'Actif'
                   ORDER BY e.nom COLLATE NOCASE ASC, e.prenom COLLATE NOCASE ASC""",
                (trim, cid),
            )
            rows = []
            for r in cur.fetchall():
                d = dict(r)
                d["conduite_bulletin"] = compute_conduite_label(d)
                rows.append(d)
            self._send_json({"ok": True, "trimestre_verrouille": t_locked, "verrouille_par": locked_by, "lignes": rows})
            return

        if path == "/api/vie_scolaire/sanctions":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            cid = int(qs.get("classe_id", ["0"])[0])
            trim = int(qs.get("trimestre", ["1"])[0])
            sanctions = vsp.list_sanctions(conn, cid, trim)
            heures_par_jour = int(get_params_dict(conn).get("heures_par_jour_absence", 8) or 8)
            self._send_json({
                "ok": True,
                "sanctions": sanctions,
                "bareme": [{"type": k, "label": vsp.SANCTION_LABELS[k], "points": v} for k, v in vsp.SANCTION_BAREME.items()],
                "heures_par_jour_absence": heures_par_jour,
            })
            return

        if path == "/api/vie_scolaire/alertes_abandon":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            heures_par_jour = int(get_params_dict(conn).get("heures_par_jour_absence", 8) or 8)
            alertes = vsp.list_alertes_abandon(conn, heures_par_jour)
            self._send_json({"ok": True, "alertes": alertes, "seuil_jours": vsp.ABANDON_SEUIL_JOURS})
            return

        if path == "/api/vie_scolaire/besoins_particuliers":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            cid = int(qs.get("classe_id", ["0"])[0])
            self._send_json({
                "ok": True,
                "stats": vsp.stats_besoins_particuliers(conn),
                "eleves": vsp.list_eleves_besoins_particuliers(conn),
                "eleves_classe": vsp.list_eleves_classe_pour_edition(conn, cid) if cid else [],
                "types_handicap": list(vsp.HANDICAP_TYPES),
                "types_orphelin": [{"id": t, "label": vsp.ORPHELIN_LABELS[t]} for t in vsp.ORPHELIN_TYPES],
            })
            return

        if path == "/api/caisse":
            if not self._require_roles(user, ("DIRECTEUR", "INTENDANT")):
                return
            cur.execute(
                """SELECT p.*, e.nom, e.prenom, e.matricule, e.total_frais_du, c.nom AS classe_nom,
                          COALESCE((SELECT SUM(p2.montant) FROM paiements p2 WHERE p2.eleve_id = e.id AND p2.annule = 0), 0) AS cumul_paye_eleve
                   FROM paiements p
                   JOIN eleves e ON e.id = p.eleve_id
                   JOIN classes c ON c.id = e.classe_id
                   ORDER BY p.id DESC"""
            )
            paiements = []
            for r in cur.fetchall():
                d = dict(r)
                d["reste_actuel"] = max(0, int(d["total_frais_du"]) - int(d["cumul_paye_eleve"]))
                paiements.append(d)

            cur.execute("SELECT * FROM depenses ORDER BY id DESC")
            depenses = [dict(r) for r in cur.fetchall()]

            cur.execute("SELECT id, matricule, nom_complet, specialite, statut, taux_horaire, heures_mois FROM enseignants WHERE actif = 1 AND statut LIKE 'Vacataire%' ORDER BY nom_complet ASC")
            vacataires = [dict(r) for r in cur.fetchall()]

            cur.execute("SELECT * FROM journal_audit ORDER BY id DESC LIMIT 120")
            audit = [dict(r) for r in cur.fetchall()]

            self._send_json({"ok": True, "paiements": paiements, "depenses": depenses, "vacataires": vacataires, "audit": audit})
            return

        if path == "/api/rapports/dpeps":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            cur.execute(
                """SELECT c.id, c.nom, c.cycle, c.niveau, c.serie,
                          COUNT(e.id) AS total,
                          SUM(CASE WHEN e.sexe = 'F' THEN 1 ELSE 0 END) AS filles,
                          SUM(CASE WHEN e.sexe = 'M' THEN 1 ELSE 0 END) AS garcons,
                          SUM(CASE WHEN e.statut_pedagogique = 'Redoublant' THEN 1 ELSE 0 END) AS redoublants,
                          SUM(CASE WHEN e.regime_tarifaire = 'Affecté État' THEN 1 ELSE 0 END) AS affectes,
                          SUM(CASE WHEN e.regime_tarifaire != 'Affecté État' THEN 1 ELSE 0 END) AS recrutes,
                          SUM(CASE WHEN e.est_edi = 1 THEN 1 ELSE 0 END) AS edi
                   FROM classes c
                   LEFT JOIN eleves e ON e.classe_id = c.id AND e.statut_actif = 'Actif'
                   GROUP BY c.id
                   ORDER BY c.ordre ASC"""
            )
            rows = [dict(r) for r in cur.fetchall()]
            self._send_json({"ok": True, "statistiques_classes": rows, "parametres": strip_private_params(params)})
            return

        if path == "/api/utilisateurs":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            cur.execute("SELECT id, identifiant, nom_complet, role, actif, created_at FROM utilisateurs ORDER BY id ASC")
            self._send_json({"ok": True, "utilisateurs": [dict(r) for r in cur.fetchall()]})
            return

        if path == "/api/backups":
            os.makedirs(BACKUP_DIR, exist_ok=True)
            files = []
            for fn in sorted(os.listdir(BACKUP_DIR), reverse=True):
                if fn.endswith((".db", ".biolab_enc")):
                    fp = os.path.join(BACKUP_DIR, fn)
                    st = os.stat(fp)
                    files.append({
                        "filename": fn,
                        "size_kb": round(st.st_size / 1024, 1),
                        "modified": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                        "encrypted": fn.endswith(".biolab_enc"),
                    })
            self._send_json({"ok": True, "backups": files[:20]})
            return

        if path == "/api/cloture_annee/simulation":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            sim = compute_promotion_simulation(conn)
            self._send_json({"ok": True, **sim})
            return

        if path == "/api/export/eleves.xlsx":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "INTENDANT")):
                return
            xlsx_bytes = generate_excel_eleves(conn)
            self._send_bytes(
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                filename="Eleves_CEG_Diabo.xlsx",
            )
            return

        if path == "/api/export/modele_import_eleves.xlsx":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            xlsx_bytes = generate_modele_import_excel(conn)
            self._send_bytes(
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                filename="Modele_Import_Eleves_CEG_Diabo.xlsx",
            )
            return

        if path == "/api/backup/ceg_diabo.db":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            db_bytes = create_consistent_db_backup_bytes(conn)
            stamp = datetime.now().strftime("%Y%m%d_%H%M")
            self._send_bytes(db_bytes, "application/octet-stream", filename=f"Sauvegarde_CEG_Diabo_{stamp}.db")
            return

        if path == "/api/sync/infos":
            _ensure_sync_table(conn)
            cur.execute("SELECT * FROM journal_synchronisations ORDER BY id DESC LIMIT 40")
            historique = [dict(r) for r in cur.fetchall()]
            lan_ips = get_local_lan_ips()
            srv_port = self.server.server_address[1]
            self._send_json({
                "ok": True,
                "lan_ips": lan_ips,
                "port": srv_port,
                "urls_reseau": [f"http://{ip}:{srv_port}" for ip in lan_ips],
                "historique": historique,
            })
            return

        if path == "/api/sync/export_travail":
            trim_f = qs.get("trimestre", [None])[0]
            pkg = build_work_package(conn, user, trimestre_filter=trim_f)
            safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", _norm_login_key(user["nom_complet"])).strip("_") or "collegue"
            stamp = datetime.now().strftime("%Y%m%d_%H%M")
            fname = f"Travail_{safe_name}_{stamp}.biolab"
            raw_bytes = json.dumps(pkg, ensure_ascii=False, indent=2).encode("utf-8")
            self._send_bytes(raw_bytes, "application/octet-stream", filename=fname)
            return

        if path == "/api/sync/export_pack_ecole":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            ens_q = (qs.get("enseignant_id", [""])[0] or "").strip()
            if not ens_q.isdigit():
                self._send_json({"ok": False, "error": "Choisissez le professeur destinataire : chaque Pack École contient une clé personnelle propre à un seul enseignant."}, status=400)
                return
            pkg = build_school_reference_pack(conn, user, target_enseignant_id=int(ens_q))
            stamp = datetime.now().strftime("%Y%m%d_%H%M")
            safe_mat = "".join(ch for ch in str(pkg.get("target_matricule", "")) if ch.isalnum() or ch in "-_")
            fname = f"Pack_Ecole_CEG_Diabo_{safe_mat}_{stamp}.biolab"
            log_audit(conn, user["nom_complet"], "EXPORT_PACK_ECOLE", f"Pack École personnel généré pour {safe_mat}")
            conn.commit()
            raw_bytes = json.dumps(pkg, ensure_ascii=False, indent=2).encode("utf-8")
            self._send_bytes(raw_bytes, "application/octet-stream", filename=fname)
            return

        self._send_json({"ok": False, "error": f"Route inconnue : {path}"}, status=404)

    # ---------------- ROUTES POST ----------------
    def _handle_api_post(self, conn, path, body):
        cur = conn.cursor()

        # Connexion publique (anti-bruteforce 5 échecs / 5 min, cookie HttpOnly strict — v7.4)
        if path == "/api/auth/login":
            auth_routes.handle_login(self, conn, body, _norm_login_key)
            return

        if path == "/api/auth/first_run_setup":
            auth_routes.handle_first_run_setup(self, conn, body)
            return

        if path == "/api/auth/activer_compte_local":
            auth_routes.handle_activate_local_account(self, conn, body, _norm_login_key)
            return

        if path == "/api/qr_pairing/valider":
            token = str(body.get("token", "")).strip()
            client_ip = self._client_ip()
            if not token:
                self._send_json({"ok": False, "error": "QR invalide."}, status=400)
                return
            allowed_rl, lock_msg = check_login_rate_limit(conn, client_ip, "QR_PAIRING")
            if not allowed_rl:
                self._send_json({"ok": False, "error": lock_msg}, status=429)
                return
            user_id, err = qrp.valider_token(conn, token, client_ip)
            if err:
                record_login_attempt(conn, client_ip, "QR_PAIRING", success=False)
                conn.commit()
                self._send_json({"ok": False, "error": err}, status=401)
                return
            record_login_attempt(conn, client_ip, "QR_PAIRING", success=True)
            urow = cur.execute(
                "SELECT id, identifiant, nom_complet, role, enseignant_id, must_change_password, actif FROM utilisateurs WHERE id = ?",
                (user_id,),
            ).fetchone()
            if not urow or not urow["actif"]:
                conn.commit()
                self._send_json({"ok": False, "error": "Compte introuvable ou désactivé."}, status=401)
                return
            role_norm = "CENSEUR" if urow["role"] == "SCOLARITE" else urow["role"]
            landing_map = {"DIRECTEUR": "dashboard", "CENSEUR": "eleves", "INTENDANT": "caisse", "PROFESSEUR": "espace_prof"}
            tok = create_user_session(conn, urow["id"], client_ip=client_ip)
            log_audit(conn, urow["nom_complet"], "CONNEXION_QR", "Connexion par appairage QR depuis un téléphone")
            conn.commit()
            self._send_json(
                {
                    "ok": True,
                    "landing_page": landing_map.get(role_norm, "dashboard"),
                    "must_change_password": bool(urow["must_change_password"]),
                    "user": {
                        "id": urow["id"], "identifiant": urow["identifiant"], "nom_complet": urow["nom_complet"],
                        "role": role_norm, "enseignant_id": urow["enseignant_id"],
                        "must_change_password": bool(urow["must_change_password"]),
                    },
                },
                extra_headers={"Set-Cookie": build_secure_session_cookie(tok)},
            )
            return

        if path == "/api/auth/logout":
            auth_routes.handle_logout(self, conn, self._extract_token(), revoke_all_devices=False)
            return

        if path == "/api/auth/logout_all":
            auth_routes.handle_logout(self, conn, self._extract_token(), revoke_all_devices=True)
            return

        # Import d'un Pack École directement depuis l'écran de connexion d'un PC à domicile
        if path == "/api/sync/importer_pack_ecole_public":
            pkg = body.get("package")
            if isinstance(pkg, str):
                pkg = json.loads(pkg)
            try:
                res = apply_school_reference_pack(conn, pkg, actor_name="Écran de connexion (Domicile)")
                self._send_json({"ok": True, **res})
            except Exception as e_sync:
                self._send_json({"ok": False, "error": str(e_sync)}, status=400)
            return

        # Réception directe sur le Poste Central (Wi-Fi local / Réseau) d'un travail envoyé par un collègue
        if path == "/api/sync/recevoir_reseau":
            ident_raw = str(body.get("identifiant", "")).strip()
            pwd = str(body.get("password", "")).strip()
            mode = str(body.get("mode", "standard")).strip()
            pkg = body.get("package")
            if isinstance(pkg, str):
                pkg = json.loads(pkg)

            c_ip = self._client_ip()
            allowed_rl, lock_msg = check_login_rate_limit(conn, c_ip, ident_raw or "reseau")
            if not allowed_rl:
                self._send_json({"ok": False, "locked": True, "error": lock_msg}, status=429)
                return
            remote_user, err_auth = _authenticate_credentials_raw(conn, mode, ident_raw, pwd)
            if not remote_user:
                record_login_attempt(conn, c_ip, ident_raw or "reseau", success=False)
                log_audit(conn, ident_raw or "Inconnu", "ECHEC_SYNCHRO_RESEAU", "Identifiants refusés sur le canal Wi-Fi")
                conn.commit()
                self._send_json({"ok": False, "error": err_auth}, status=401)
                return
            record_login_attempt(conn, c_ip, ident_raw or "reseau", success=True)

            try:
                # Le poste central enregistre la fusion au nom de l'utilisateur authentifié (canal Wi-Fi / Réseau)
                pseudo_importer = {
                    "nom_complet": f"Synchro Réseau ({remote_user['nom_complet']})",
                    "role": "DIRECTEUR" if remote_user["role"] == "INTENDANT" else "CENSEUR",
                }
                merge_res = merge_work_package(conn, pkg, pseudo_importer, canal="Wi-Fi / Réseau Local")
                fresh_ref = None
                if remote_user["role"] == "PROFESSEUR" and remote_user.get("enseignant_id"):
                    fresh_ref = build_school_reference_pack(
                        conn,
                        {"nom_complet": "Serveur Central CEG de Diabo", "role": "DIRECTEUR"},
                        target_enseignant_id=int(remote_user["enseignant_id"]),
                    )
                self._send_json({
                    "ok": True,
                    "merge": merge_res,
                    "pack_ecole_frais": fresh_ref,
                })
            except Exception as e_net:
                self._send_json({"ok": False, "error": str(e_net)}, status=400)
            return

        # Toutes les autres routes POST exigent une session active
        user = self._get_authenticated_user(conn)
        if not user:
            self._send_json({"ok": False, "auth_required": True, "error": "Session expirée. Veuillez vous reconnecter."}, status=401)
            return

        actor = user["nom_complet"]

        # v7.5 « Les Petits Plus »
        if petits_plus_routes.handle_post(self, conn, path, body, user, log_audit):
            return
        if pilotage_routes.handle_post(self, conn, path, body, user, log_audit):
            return

        if path == "/api/auth/change_password":
            auth_routes.handle_change_own_password(self, conn, user, body, self._extract_token())
            return

        if path == "/api/qr_pairing/generer":
            token, validite = qrp.generer_token(conn, user["id"])
            conn.commit()
            self._send_json({"ok": True, "token": token, "validite_secondes": validite})
            return

        if path == "/api/nebula/alertes_securite/acquitter":
            aid = body.get("id")
            if aid == "ALL":
                cur.execute("UPDATE alertes_securite SET acquittee = 1 WHERE acquittee = 0")
            else:
                cur.execute("UPDATE alertes_securite SET acquittee = 1 WHERE id = ?", (int(aid or 0),))
            log_audit(conn, actor, "ACQUITTEMENT_ALERTE", f"Alerte(s) de sécurité acquittée(s) : {aid}")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/nebula/backups/chiffrer_usb":
            phrase = str(body.get("passphrase", ""))
            if len(phrase.strip()) < 8:
                self._send_json({"ok": False, "error": "La phrase secrète doit contenir au moins 8 caractères."}, status=400)
                return
            fname_enc, enc_bytes = create_encrypted_backup_snapshot(conn, phrase, label="USB_Chiffree")
            log_audit(conn, actor, "SAUVEGARDE_CHIFFREE", f"Sauvegarde chiffrée authentifiée créée : {fname_enc} ({round(len(enc_bytes)/1024,1)} Ko)")
            conn.commit()
            self._send_json({"ok": True, "filename": fname_enc, "size_kb": round(len(enc_bytes) / 1024, 1)})
            return

        if path == "/api/imprimantes/rechercher":
            q = str(body.get("query", "")).strip()
            res_p = search_printers_fallback(q)
            self._send_json({"ok": True, **res_p})
            return

        if path == "/api/imprimantes/ouvrir_os":
            from core.permissions import is_loopback_ip as _is_lo
            if not _is_lo(self._client_ip()):  # v7.7 : n'ouvre les réglages que sur le poste lui-même
                self._send_json({"ok": False, "opened": False, "message": "Ouverture des paramètres Windows réservée au poste local."}, status=403)
                return
            if os.name == "nt":
                try:
                    os.startfile("ms-settings:printers")
                    self._send_json({"ok": True, "opened": True})
                    return
                except Exception as e:
                    self._send_json({"ok": False, "error": str(e)}, status=500)
                    return
            self._send_json({"ok": False, "opened": False, "message": "Ouverture des paramètres Windows disponible uniquement sur un poste Windows local."})
            return

        if path == "/api/utilisateurs":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            ident = str(body.get("identifiant", "")).strip()
            nom_c = str(body.get("nom_complet", "")).strip()
            role = body.get("role", "CENSEUR")
            pwd = str(body.get("password", "")).strip()
            if not ident or not nom_c or len(pwd) < MIN_PASSWORD_LENGTH:
                self._send_json({"ok": False, "error": f"Nom d'utilisateur, nom complet et mot de passe provisoire (min. {MIN_PASSWORD_LENGTH} caractères) requis."}, status=400)
                return
            if role not in ("DIRECTEUR", "CENSEUR", "INTENDANT"):
                role = "CENSEUR"
            cur.execute(
                """INSERT INTO utilisateurs (identifiant, nom_complet, role, password_hash, actif, created_at, must_change_password)
                   VALUES (?, ?, ?, ?, 1, ?, 1)""",
                (ident, nom_c, role, hash_password(pwd), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            )
            log_audit(conn, actor, "CREATION_UTILISATEUR", f"Création du compte '{ident}' ({nom_c} — {role})")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/eleves":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            nom = str(body.get("nom", "")).strip().upper()
            prenom = str(body.get("prenom", "")).strip()
            if not nom or not prenom:
                self._send_json({"ok": False, "error": "Le nom et le prénom sont obligatoires."}, status=400)
                return

            classe_id = int(body["classe_id"])
            if not cur.execute("SELECT 1 FROM classes WHERE id = ?", (classe_id,)).fetchone():
                raise ValueError("Classe introuvable.")
            annee_debut = get_params_dict(conn).get("annee_scolaire", "2026-2027")[:4]
            today_chk = str(body.get("date_inscription") or "").strip()
            if today_chk:
                caisse_mod.parse_date_iso(today_chk, "La date d'inscription")
            if str(body.get("date_naissance") or "").strip():
                caisse_mod.parse_date_iso(body.get("date_naissance"), "La date de naissance", futur_max_jours=0)
            self._hold_numbering_lock()  # v7.7 : matricule + reçu initial calculés et validés sous verrou
            matricule = str(body.get("matricule") or "").strip()
            if matricule and cur.execute("SELECT 1 FROM eleves WHERE matricule = ?", (matricule,)).fetchone():
                raise ValueError(f"Le matricule « {matricule} » est déjà attribué à un autre élève.")
            if not matricule:
                matricule = caisse_mod.next_matricule(conn, annee_debut)

            frais_scol = int(body.get("frais_scolarite_du", 0) or 0)
            frais_annexes = body.get("frais_annexes", [])
            sum_annexes = sum(int(x.get("montant", 0) or 0) for x in frais_annexes)
            total_du = frais_scol + sum_annexes
            today_str = body.get("date_inscription") or datetime.now().strftime("%Y-%m-%d")

            type_handicap = str(body.get("type_handicap") or "Aucun").strip()
            if type_handicap not in vsp.HANDICAP_TYPES:
                type_handicap = "Aucun"
            situation_orpheline = str(body.get("situation_orpheline") or "Aucun").strip()
            if situation_orpheline not in vsp.ORPHELIN_TYPES:
                situation_orpheline = "Aucun"

            cur.execute(
                """INSERT INTO eleves (
                    matricule, iue, nom, prenom, sexe, date_naissance, lieu_naissance, classe_id,
                    statut_pedagogique, regime_tarifaire, est_edi, parent_nom, parent_telephone,
                    parent_localite, date_inscription, frais_scolarite_du, frais_annexes_json, total_frais_du,
                    type_handicap, situation_orpheline
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    matricule,
                    str(body.get("iue", "")).strip(),
                    nom,
                    prenom,
                    body.get("sexe", "M"),
                    body.get("date_naissance", ""),
                    body.get("lieu_naissance", "Diabo"),
                    classe_id,
                    body.get("statut_pedagogique", "Nouveau"),
                    body.get("regime_tarifaire", "Affecté État"),
                    1 if body.get("est_edi") else 0,
                    body.get("parent_nom", ""),
                    body.get("parent_telephone", ""),
                    body.get("parent_localite", "Diabo"),
                    today_str,
                    frais_scol,
                    json.dumps(frais_annexes, ensure_ascii=False),
                    total_du,
                    type_handicap,
                    situation_orpheline,
                ),
            )
            eleve_id = cur.lastrowid
            if str(body.get("etablissement_origine") or "").strip():
                pp.save_student_complements(conn, eleve_id, {"etablissement_origine": body.get("etablissement_origine")})

            recu_cree = None
            montant_initial = int(body.get("montant_paye_initial", 0) or 0)
            if montant_initial > 0 and user["role"] in ("DIRECTEUR", "INTENDANT"):
                pay0 = caisse_mod.enregistrer_paiement(
                    conn,
                    {"montant": montant_initial, "date_paiement": today_str,
                     "libelle": body.get("libelle_paiement") or "Versement à l'inscription (Scolarité / APE)",
                     "mode_paiement": body.get("mode_paiement", "Espèces"), "reference": body.get("reference_paiement", "")},
                    user, annee_debut, eleve_id=eleve_id,
                )
                recu_cree = pay0["numero_recu"]

            log_audit(conn, actor, "INSCRIPTION_ELEVE", f"Inscription de {nom} {prenom} ({matricule}) — Total dû: {total_du} FCFA")
            conn.commit()
            self._send_json({"ok": True, "eleve_id": eleve_id, "matricule": matricule, "numero_recu": recu_cree})
            return

        if path == "/api/import/eleves_xlsx":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            b64 = body.get("content_b64", "")
            filename = body.get("filename", "import.xlsx")
            default_cid = body.get("default_classe_id")
            if not b64:
                self._send_json({"ok": False, "error": "Aucun fichier transmis."}, status=400)
                return
            raw_bytes = base64.b64decode(b64)
            self._hold_numbering_lock()  # v7.7 : matricules attribués sous verrou
            res = import_eleves_from_spreadsheet(conn, filename, raw_bytes, default_cid, actor)
            self._send_json({"ok": True, **res})
            return

        if path == "/api/import/eleves_xlsx_apercu":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            b64 = body.get("content_b64", "")
            filename = body.get("filename", "import.xlsx")
            default_cid = body.get("default_classe_id")
            if not b64:
                self._send_json({"ok": False, "error": "Aucun fichier transmis."}, status=400)
                return
            raw_bytes = base64.b64decode(b64)
            # Aperçu en lecture seule : aucune ligne n'est écrite, aucun verrou de numérotation requis.
            res = import_eleves_from_spreadsheet(conn, filename, raw_bytes, default_cid, actor, dry_run=True)
            self._send_json({"ok": True, **res})
            return

        if path.startswith("/api/eleves/") and path.endswith("/statut"):
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            eid = int(path.split("/")[3])
            nouveau_statut = body.get("statut_actif", "Actif")
            motif = body.get("motif_sortie", "")
            cur.execute("UPDATE eleves SET statut_actif = ?, motif_sortie = ? WHERE id = ?", (nouveau_statut, motif, eid))
            log_audit(conn, actor, "CHANGEMENT_STATUT_ELEVE", f"Élève #{eid} passé en statut '{nouveau_statut}' ({motif})")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/classes":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            pp.require_editable(conn, "classes_noms")
            nom = str(body.get("nom", "")).strip()
            niveau = body.get("niveau", "6ème")
            cycle = body.get("cycle", "Post-Primaire (1er Cycle)")
            serie = body.get("serie", "Général")
            salle = body.get("salle", "")
            eff_max = int(body.get("effectif_max", 70) or 70)
            frais_scol = int(body.get("frais_scolarite", 8000) or 8000)
            frais_ape = int(body.get("frais_ape", 5000) or 5000)
            pp_id = int(body["prof_principal_id"]) if body.get("prof_principal_id") else None
            cur.execute("SELECT COALESCE(MAX(ordre), 0) + 1 AS nxt FROM classes")
            ordre = cur.fetchone()["nxt"]
            cur.execute(
                """INSERT INTO classes (nom, niveau, cycle, serie, salle, effectif_max, frais_scolarite, frais_ape, prof_principal_id, ordre)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (nom, niveau, cycle, serie, salle, eff_max, frais_scol, frais_ape, pp_id, ordre),
            )
            cid = cur.lastrowid
            log_audit(conn, actor, "CREATION_CLASSE", f"Création de la classe {nom} ({serie})")
            conn.commit()
            self._send_json({"ok": True, "classe_id": cid})
            return

        if path.startswith("/api/classes/") and path.endswith("/matieres"):
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            cid = int(path.split("/")[3])
            mid = int(body["matiere_id"])
            coef = int(body.get("coefficient", 2) or 2)
            ens_id = int(body["enseignant_id"]) if body.get("enseignant_id") else None
            vh = int(body.get("volume_horaire", 3) or 3)
            # v7.5 : coefficients validés = verrouillés dans les écrans courants
            cm_ex = cur.execute("SELECT coefficient FROM classe_matieres WHERE classe_id = ? AND matiere_id = ?", (cid, mid)).fetchone()
            if not cm_ex or int(cm_ex["coefficient"]) != coef:
                pp.require_editable(conn, "coefficients")
            cur.execute(
                """INSERT INTO classe_matieres (classe_id, matiere_id, coefficient, enseignant_id, volume_horaire)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(classe_id, matiere_id) DO UPDATE SET
                       coefficient = excluded.coefficient,
                       enseignant_id = excluded.enseignant_id,
                       volume_horaire = excluded.volume_horaire""",
                (cid, mid, coef, ens_id, vh),
            )
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/enseignants":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            nom_complet = str(body.get("nom_complet", "")).strip()
            if not nom_complet:
                self._send_json({"ok": False, "error": "Le nom du professeur est obligatoire."}, status=400)
                return
            nom_user = str(body.get("nom_utilisateur") or nom_complet).strip()
            pwd_prof = str(body.get("mot_de_passe_prof", "")).strip()
            if pwd_prof and len(pwd_prof) < 4:
                self._send_json({"ok": False, "error": "Le mot de passe / code du professeur doit comporter au moins 4 caractères."}, status=400)
                return

            m1_id = int(body["matiere_id_1"]) if body.get("matiere_id_1") else None
            m2_id = int(body["matiere_id_2"]) if body.get("matiere_id_2") else None
            if m1_id and m2_id and m1_id == m2_id:
                m2_id = None

            # Construire le libellé de spécialité à partir des 1 ou 2 matières choisies
            spec_parts = []
            for mid_x in (m1_id, m2_id):
                if mid_x:
                    cur.execute("SELECT nom FROM matieres WHERE id = ?", (mid_x,))
                    mr = cur.fetchone()
                    if mr:
                        spec_parts.append(mr["nom"])
            specialite_txt = " & ".join(spec_parts) if spec_parts else str(body.get("specialite", "")).strip()

            cur.execute("SELECT COUNT(*) AS c FROM enseignants")
            seq = cur.fetchone()["c"] + 1
            mat = body.get("matricule") or f"ENS-{seq:03d}"
            cur.execute(
                """INSERT INTO enseignants
                   (matricule, nom_complet, nom_utilisateur, sexe, telephone, specialite, matiere_id_1, matiere_id_2, statut, taux_horaire, heures_mois, actif)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (
                    mat,
                    nom_complet,
                    nom_user,
                    body.get("sexe", "M"),
                    body.get("telephone", ""),
                    specialite_txt,
                    m1_id,
                    m2_id,
                    body.get("statut", "Fonctionnaire État"),
                    int(body.get("taux_horaire", 0) or 0),
                    int(body.get("heures_mois", 0) or 0),
                ),
            )
            ens_id = cur.lastrowid

            # Créer automatiquement le compte personnel PROFESSEUR en son nom
            # v7.4 : mot de passe provisoire robuste (>= 8 car.) aléatoire si non fourni, changement obligatoire à la 1re connexion
            if pwd_prof and len(pwd_prof) < MIN_PASSWORD_LENGTH:
                self._send_json({"ok": False, "error": f"Le mot de passe provisoire du professeur doit comporter au moins {MIN_PASSWORD_LENGTH} caractères."}, status=400)
                conn.rollback()
                return
            pwd_to_set = pwd_prof or ("Prof-" + secrets.token_hex(3).upper())
            cur.execute(
                """INSERT INTO utilisateurs (identifiant, nom_complet, role, password_hash, enseignant_id, actif, created_at, must_change_password)
                   VALUES (?, ?, 'PROFESSEUR', ?, ?, 1, ?, 1)""",
                (nom_user, nom_complet, hash_password(pwd_to_set), ens_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            )
            log_audit(conn, actor, "IDENTIFICATION_PROF", f"Enregistrement du professeur {nom_complet} (identifiant: {nom_user})")
            # v7.5 : attribution des classes dès l'identification (modifiable ensuite à tout moment)
            res_aff = {"nb_affectations": 0}
            if body.get("affectations"):
                res_aff = pp.apply_teacher_assignments(conn, ens_id, body.get("affectations"), actor)
                log_audit(conn, actor, "REPARTITION_CLASSES_PROF", f"Classes attribuées à {nom_complet} dès son identification ({res_aff['nb_affectations']})")
            conn.commit()
            self._send_json({"ok": True, "enseignant_id": ens_id, "identifiant": nom_user, "mot_de_passe_provisoire": pwd_to_set if not pwd_prof else "",
                             "nb_affectations": res_aff["nb_affectations"]})
            return

        if path.startswith("/api/enseignants/") and path.endswith("/mot_de_passe"):
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            ens_id = int(path.split("/")[3])
            nom_user = str(body.get("nom_utilisateur", "")).strip()
            new_pwd = str(body.get("password", "")).strip()
            if len(new_pwd) < MIN_PASSWORD_LENGTH:
                self._send_json({"ok": False, "error": f"Le mot de passe provisoire du professeur doit comporter au moins {MIN_PASSWORD_LENGTH} caractères."}, status=400)
                return
            cur.execute("SELECT nom_complet, nom_utilisateur FROM enseignants WHERE id = ?", (ens_id,))
            er = cur.fetchone()
            if not er:
                self._send_json({"ok": False, "error": "Professeur introuvable."}, status=404)
                return
            final_ident = nom_user or er["nom_utilisateur"] or er["nom_complet"]
            cur.execute("UPDATE enseignants SET nom_utilisateur = ? WHERE id = ?", (final_ident, ens_id))
            cur.execute("SELECT id FROM utilisateurs WHERE enseignant_id = ?", (ens_id,))
            ur = cur.fetchone()
            if ur:
                cur.execute(
                    "UPDATE utilisateurs SET identifiant = ?, nom_complet = ?, password_hash = ?, actif = 1, must_change_password = 1 WHERE id = ?",
                    (final_ident, er["nom_complet"], hash_password(new_pwd), ur["id"]),
                )
                cur.execute("DELETE FROM sessions WHERE user_id = ?", (ur["id"],))
            else:
                cur.execute(
                    """INSERT INTO utilisateurs (identifiant, nom_complet, role, password_hash, enseignant_id, actif, created_at, must_change_password)
                       VALUES (?, ?, 'PROFESSEUR', ?, ?, 1, ?, 1)""",
                    (final_ident, er["nom_complet"], hash_password(new_pwd), ens_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                )
            log_audit(conn, actor, "ATTRIBUTION_CODE_PROF", f"Attribution de mot de passe au professeur {er['nom_complet']} ({final_ident})")
            conn.commit()
            self._send_json({"ok": True, "identifiant": final_ident})
            return

        if path.startswith("/api/enseignants/") and path.endswith("/affectations"):
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            ens_id = int(path.split("/")[3])
            affectations = body.get("affectations", [])
            # v7.5 : réaffectation possible à tout moment (remaniement en cours d'année) + historique des ajouts/retraits
            res_aff = pp.apply_teacher_assignments(conn, ens_id, affectations, actor)
            log_audit(conn, actor, "REPARTITION_CLASSES_PROF",
                      f"Mise à jour des classes tenues par le prof #{ens_id} ({res_aff['nb_affectations']} classe(s)/matière(s), "
                      f"{res_aff['total_vh']}h/sem, +{res_aff['ajouts']} / -{res_aff['retraits']})")
            conn.commit()
            self._send_json({"ok": True, **res_aff})
            return

        if path == "/api/emplois_du_temps":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            ens_id = int(body["enseignant_id"])
            cid = int(body["classe_id"])
            mid = int(body["matiere_id"])
            jour = str(body.get("jour", "Lundi")).strip()
            creneau = str(body.get("creneau", "07h00 - 08h00")).strip()
            ordre_c = int(body.get("ordre_creneau", 1) or 1)
            salle = str(body.get("salle", "")).strip()
            if not salle:
                cur.execute("SELECT salle FROM classes WHERE id = ?", (cid,))
                cr = cur.fetchone()
                salle = cr["salle"] if cr else ""

            # Vérifier conflit : le même professeur, la même classe, ou la même salle déjà occupée
            # v7.5 : détection des chevauchements horaires réels (créneaux simples ou doubles)
            # v7.9 : la salle est désormais vérifiée (ex. salle informatique partagée entre classes)
            conflit = pp.find_edt_conflict(conn, jour, creneau, ens_id, cid, salle=salle)
            if conflit:
                if conflit["type_conflit"] == "salle":
                    msg = (f"Salle « {salle} » déjà occupée le {jour} ({creneau}) par "
                           f"{conflit['nom_complet']} ({conflit['classe_nom']}).")
                else:
                    msg = f"Conflit d'horaire détecté le {jour} ({creneau}) : {conflit['nom_complet']} en {conflit['classe_nom']}."
                self._send_json({"ok": False, "error": msg}, status=400)
                return

            cur.execute(
                """INSERT INTO emplois_du_temps (enseignant_id, classe_id, matiere_id, jour, creneau, ordre_creneau, salle)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (ens_id, cid, mid, jour, creneau, ordre_c, salle),
            )
            log_audit(conn, actor, "EMPLOI_DU_TEMPS", f"Ajout créneau EDT Prof #{ens_id} ({jour} {creneau})")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/trimestre_verrou":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            trim = int(body["trimestre"])
            verrou = 1 if body.get("verrouille") else 0
            now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
            cid_raw = body.get("classe_id")
            if cid_raw == "ALL":
                cur.execute("SELECT id FROM classes")
                cids = [r["id"] for r in cur.fetchall()]
            else:
                cids = [int(cid_raw)]

            for c_i in cids:
                cur.execute(
                    """INSERT INTO trimestres_verrouilles (classe_id, trimestre, verrouille, verrouille_par, verrouille_le)
                       VALUES (?, ?, ?, ?, ?)
                       ON CONFLICT(classe_id, trimestre) DO UPDATE SET
                           verrouille = excluded.verrouille,
                           verrouille_par = excluded.verrouille_par,
                           verrouille_le = excluded.verrouille_le""",
                    (c_i, trim, verrou, actor if verrou else f"Déverrouillé par {actor}", now_s),
                )
            etat_str = "Verrouillage" if verrou else "Déverrouillage"
            log_audit(conn, actor, "VERROU_TRIMESTRE", f"{etat_str} du Trimestre {trim} (Classe: {cid_raw})")
            if not verrou:
                record_security_alert(
                    conn, "DEVERROUILLAGE",
                    f"Trimestre {trim} déverrouillé (classe {cid_raw}) par {actor} : toute modification ultérieure de notes est tracée.",
                    ip_source=self._client_ip(), utilisateur=actor, niveau="ATTENTION",
                )
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/notes_grille":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            cid = int(body["classe_id"])
            mid = int(body["matiere_id"])
            trim = int(body["trimestre"])

            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    "SELECT 1 FROM classe_matieres WHERE classe_id = ? AND matiere_id = ? AND enseignant_id = ?",
                    (cid, mid, ens_id),
                )
                if not cur.fetchone():
                    self._send_json({"ok": False, "error": "Accès refusé : vous ne pouvez saisir des notes que dans vos propres classes et matières."}, status=403)
                    return

            locked, locked_by, _ = is_trimester_locked(conn, cid, trim)
            if locked:
                self._send_json(
                    {"ok": False, "error": f"Ce trimestre est verrouillé par {locked_by or 'la Direction'}. Déverrouillez-le d'abord pour modifier une note."},
                    status=403,
                )
                return

            nb_devoirs = int(body.get("nb_devoirs", 2))
            has_compo = 1 if body.get("has_compo", True) else 0

            cur.execute(
                """INSERT INTO config_eval_trimestre (classe_id, matiere_id, trimestre, nb_devoirs, has_compo, verrouille)
                   VALUES (?, ?, ?, ?, ?, 0)
                   ON CONFLICT(classe_id, matiere_id, trimestre) DO UPDATE SET
                       nb_devoirs = excluded.nb_devoirs,
                       has_compo = excluded.has_compo""",
                (cid, mid, trim, nb_devoirs, has_compo),
            )

            now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
            # v7.4 : capture des valeurs AVANT modification pour l'audit différentiel (ancienne -> nouvelle note)
            _fields_n = ("devoir1", "devoir2", "devoir3", "composition", "dispense")
            cur.execute(
                "SELECT eleve_id, devoir1, devoir2, devoir3, composition, dispense FROM notes WHERE classe_id = ? AND matiere_id = ? AND trimestre = ?",
                (cid, mid, trim),
            )
            _before_notes = {r["eleve_id"]: dict(r) for r in cur.fetchall()}
            cur.execute("SELECT id, matricule, nom, prenom FROM eleves WHERE classe_id = ?", (cid,))
            _el_lbl = {r["id"]: f"{r['nom']} {r['prenom']} ({r['matricule']})" for r in cur.fetchall()}
            for item in body.get("lignes", []):
                eid_it = int(item["eleve_id"])
                if eid_it not in _el_lbl:
                    # v7.4 : refus d'écrire une note pour un élève n'appartenant pas à cette classe
                    continue
                if user["role"] == "PROFESSEUR":
                    # Préserver le statut dispense existant (un prof ne modifie que les élèves participants)
                    cur.execute("SELECT dispense FROM notes WHERE eleve_id = ? AND matiere_id = ? AND trimestre = ?", (eid_it, mid, trim))
                    ex_n = cur.fetchone()
                    if ex_n and int(ex_n["dispense"] or 0) == 1:
                        continue
                    disp_val = 0
                else:
                    disp_val = 1 if item.get("dispense") else 0

                cur.execute(
                    """INSERT INTO notes (eleve_id, classe_id, matiere_id, trimestre, devoir1, devoir2, devoir3, composition, dispense, appreciation_perso, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(eleve_id, matiere_id, trimestre) DO UPDATE SET
                           devoir1 = excluded.devoir1,
                           devoir2 = excluded.devoir2,
                           devoir3 = excluded.devoir3,
                           composition = excluded.composition,
                           dispense = excluded.dispense,
                           appreciation_perso = excluded.appreciation_perso,
                           updated_at = excluded.updated_at""",
                    (
                        eid_it,
                        cid,
                        mid,
                        trim,
                        str(item.get("devoir1", "")).strip().upper(),
                        str(item.get("devoir2", "")).strip().upper(),
                        str(item.get("devoir3", "")).strip().upper(),
                        str(item.get("composition", "")).strip().upper(),
                        disp_val,
                        str(item.get("appreciation_perso", "")).strip(),
                        now_s,
                    ),
                )
            cur.execute(
                "SELECT eleve_id, devoir1, devoir2, devoir3, composition, dispense FROM notes WHERE classe_id = ? AND matiere_id = ? AND trimestre = ?",
                (cid, mid, trim),
            )
            _diffs = []
            _modified_existing = 0
            cur.execute("SELECT nom FROM classes WHERE id = ?", (cid,))
            _cn0 = (cur.fetchone() or {"nom": f"#{cid}"})["nom"]
            cur.execute("SELECT nom FROM matieres WHERE id = ?", (mid,))
            _mn0 = (cur.fetchone() or {"nom": f"#{mid}"})["nom"]
            _after_rows = cur.execute(
                "SELECT eleve_id, devoir1, devoir2, devoir3, composition, dispense FROM notes WHERE classe_id = ? AND matiere_id = ? AND trimestre = ?",
                (cid, mid, trim),
            ).fetchall()
            for r_after in _after_rows:
                # v7.8 : historique structuré (qui, quoi, quand, avant -> après), filtrable par élève
                pilot_mod.record_row_diff(
                    conn, _before_notes.get(r_after["eleve_id"]), dict(r_after), _fields_n,
                    user=user, domaine="NOTES", eleve_id=r_after["eleve_id"],
                    eleve_libelle=_el_lbl.get(r_after["eleve_id"], ""), contexte=f"{_cn0} / {_mn0} / T{trim}",
                    origine="Saisie", ip=self._client_ip(),
                )
            for r_after in _after_rows:
                bef = _before_notes.get(r_after["eleve_id"], {})
                for fld in _fields_n:
                    v_old = str(bef.get(fld, "") if bef.get(fld) is not None else "").strip()
                    v_new = str(r_after[fld] if r_after[fld] is not None else "").strip()
                    if fld == "dispense":
                        v_old = v_old or "0"
                        v_new = v_new or "0"
                    if v_old != v_new:
                        _diffs.append(f"{_el_lbl.get(r_after['eleve_id'], r_after['eleve_id'])} · {fld}: « {v_old or '∅'} » → « {v_new or '∅'} »")
                        if v_old not in ("", "0"):
                            _modified_existing += 1
            cur.execute("SELECT nom FROM classes WHERE id = ?", (cid,))
            _cn = (cur.fetchone() or {"nom": f"#{cid}"})["nom"]
            cur.execute("SELECT nom FROM matieres WHERE id = ?", (mid,))
            _mn = (cur.fetchone() or {"nom": f"#{mid}"})["nom"]
            _detail_diff = "; ".join(_diffs[:60]) + (f" … (+{len(_diffs) - 60})" if len(_diffs) > 60 else "")
            log_audit(
                conn, actor, "SAISIE_NOTES",
                f"Grille {_cn} / {_mn} / T{trim} : {len(_diffs)} changement(s). {_detail_diff}" if _diffs else f"Grille {_cn} / {_mn} / T{trim} : aucun changement",
            )
            # Alerte Directeur : modification de notes existantes après un déverrouillage de trimestre
            cur.execute("SELECT verrouille, verrouille_par FROM trimestres_verrouilles WHERE classe_id = ? AND trimestre = ?", (cid, trim))
            _lk = cur.fetchone()
            if _modified_existing and _lk and not int(_lk["verrouille"] or 0) and str(_lk["verrouille_par"] or "").startswith("Déverrouillé"):
                record_security_alert(
                    conn, "NOTES_APRES_DEVERROUILLAGE",
                    f"{_modified_existing} note(s) existante(s) modifiée(s) par {actor} en {_cn} / {_mn} / T{trim} après déverrouillage.",
                    ip_source=self._client_ip(), utilisateur=actor,
                )
            conn.commit()
            self._send_json({"ok": True, "nb_changements": len(_diffs)})
            return

        if path == "/api/vie_scolaire":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            trim = int(body["trimestre"])
            cid_opt = body.get("classe_id")
            if cid_opt:
                locked, locked_by, _ = is_trimester_locked(conn, int(cid_opt), trim)
                if locked:
                    self._send_json(
                        {"ok": False, "error": f"Ce trimestre est verrouillé par {locked_by or 'la Direction'}."},
                        status=403,
                    )
                    return

            _vs_lignes = body.get("lignes", []) or []
            _vs_before = pilot_mod.snapshot_vie_scolaire(conn, [int(x["eleve_id"]) for x in _vs_lignes if x.get("eleve_id")], trim)
            for item in _vs_lignes:
                cur.execute(
                    """INSERT INTO vie_scolaire (eleve_id, trimestre, absences_justifiees_h, absences_non_justifiees_h, retards, conduite_statut, sanctions)
                       VALUES (?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(eleve_id, trimestre) DO UPDATE SET
                           absences_justifiees_h = excluded.absences_justifiees_h,
                           absences_non_justifiees_h = excluded.absences_non_justifiees_h,
                           retards = excluded.retards,
                           conduite_statut = excluded.conduite_statut,
                           sanctions = excluded.sanctions""",
                    (
                        int(item["eleve_id"]),
                        trim,
                        int(item.get("absences_justifiees_h", 0) or 0),
                        int(item.get("absences_non_justifiees_h", 0) or 0),
                        int(item.get("retards", 0) or 0),
                        str(item.get("conduite_statut", "RAS")).strip() or "RAS",
                        str(item.get("sanctions", "")).strip(),
                    ),
                )
            _vs_after = pilot_mod.snapshot_vie_scolaire(conn, list(_vs_before.keys()) + [int(x["eleve_id"]) for x in _vs_lignes if x.get("eleve_id")], trim)
            for _eid_vs, _row_vs in _vs_after.items():
                _bef_vs = _vs_before.get(_eid_vs) or {"absences_justifiees_h": 0, "absences_non_justifiees_h": 0, "retards": 0,
                                                      "conduite_statut": "RAS", "sanctions": ""}
                pilot_mod.record_row_diff(conn, _bef_vs, _row_vs, pilot_mod.VS_FIELDS, user=user, domaine="VIE_SCOLAIRE",
                                          eleve_id=_eid_vs, contexte=f"Trimestre {trim}", ip=self._client_ip())
            log_audit(conn, actor, "MAJ_ASSIDUITE_CONDUITE", f"Mise à jour assiduité & conduite Trimestre {trim}")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/vie_scolaire/sanctions":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            eleve_id = int(body["eleve_id"])
            trim = int(body["trimestre"])
            type_sanction = str(body.get("type_sanction", "")).strip()
            try:
                sid = vsp.add_sanction(
                    conn, eleve_id, trim, type_sanction,
                    body.get("motif", ""), body.get("date_sanction", ""), actor,
                )
            except ValueError as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
                return
            log_audit(conn, actor, "SANCTION_DISCIPLINAIRE",
                      f"{vsp.SANCTION_LABELS.get(type_sanction, type_sanction)} — élève #{eleve_id}, trimestre {trim}")
            conn.commit()
            self._send_json({"ok": True, "id": sid})
            return

        if path == "/api/vie_scolaire/sanctions/annuler":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            vsp.annuler_sanction(conn, int(body["id"]))
            log_audit(conn, actor, "SANCTION_ANNULEE", f"Sanction #{body['id']} annulée")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/vie_scolaire/signaler":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            eleve_id = int(body["eleve_id"])
            heures_par_jour = int(get_params_dict(conn).get("heures_par_jour_absence", 8) or 8)
            vsp.signaler_contact(conn, eleve_id, body.get("motif", ""), actor, heures_par_jour)
            log_audit(conn, actor, "SIGNALEMENT_ASSIDUITE", f"Signalement enregistré pour l'élève #{eleve_id}")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/vie_scolaire/besoins_particuliers":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            eleve_id = int(body["eleve_id"])
            vsp.update_besoins_particuliers(
                conn, eleve_id, body.get("type_handicap", "Aucun"),
                body.get("situation_orpheline", "Aucun"), body.get("est_edi", False),
            )
            log_audit(conn, actor, "MAJ_BESOINS_PARTICULIERS", f"Mise à jour des besoins particuliers — élève #{eleve_id}")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/vie_scolaire/confirmer_abandon":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            eleve_id = int(body["eleve_id"])
            vsp.confirmer_abandon(conn, eleve_id, body.get("motif", ""), actor)
            log_audit(conn, actor, "ABANDON_CONFIRME", f"Statut Abandon confirmé pour l'élève #{eleve_id}")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path in (
            "/api/cahier_textes/chapitre", "/api/cahier_textes/chapitre/supprimer",
            "/api/cahier_textes/seance", "/api/cahier_textes/seance/supprimer",
        ):
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            cid = int(body.get("classe_id", 0) or 0)
            mid = int(body.get("matiere_id", 0) or 0)
            if path == "/api/cahier_textes/chapitre" and body.get("id"):
                row = cur.execute("SELECT classe_id, matiere_id FROM programme_chapitres WHERE id = ?", (int(body["id"]),)).fetchone()
                if row:
                    cid, mid = row["classe_id"], row["matiere_id"]
            elif path == "/api/cahier_textes/chapitre/supprimer":
                row = cur.execute("SELECT classe_id, matiere_id FROM programme_chapitres WHERE id = ?", (int(body.get("id", 0) or 0),)).fetchone()
                if row:
                    cid, mid = row["classe_id"], row["matiere_id"]
            elif path == "/api/cahier_textes/seance/supprimer":
                row = cur.execute("SELECT classe_id, matiere_id FROM cahier_textes_seances WHERE id = ?", (int(body.get("id", 0) or 0),)).fetchone()
                if row:
                    cid, mid = row["classe_id"], row["matiere_id"]
            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    "SELECT 1 FROM classe_matieres WHERE classe_id = ? AND matiere_id = ? AND enseignant_id = ?",
                    (cid, mid, ens_id),
                )
                if not cur.fetchone():
                    self._send_json({"ok": False, "error": "Accès refusé : cette classe ou matière ne vous est pas attribuée."}, status=403)
                    return

            try:
                if path == "/api/cahier_textes/chapitre":
                    if body.get("id"):
                        ct.update_chapitre(conn, int(body["id"]), body.get("titre", ""), body.get("nb_seances_prevues", 1), body.get("trimestre_prevu"))
                    else:
                        ct.add_chapitre(conn, cid, mid, body.get("titre", ""), body.get("nb_seances_prevues", 1), body.get("trimestre_prevu"), actor)
                    log_audit(conn, actor, "CAHIER_TEXTES_CHAPITRE", f"Chapitre « {body.get('titre', '')} » — classe #{cid}, matière #{mid}")
                elif path == "/api/cahier_textes/chapitre/supprimer":
                    ct.supprimer_chapitre(conn, int(body["id"]))
                    log_audit(conn, actor, "CAHIER_TEXTES_CHAPITRE_SUPPRIME", f"Chapitre #{body['id']} supprimé")
                elif path == "/api/cahier_textes/seance":
                    ct.add_seance(
                        conn, cid, mid, user.get("enseignant_id"), body.get("chapitre_id"),
                        body.get("trimestre", 1), body.get("date_seance", ""), body.get("titre_seance", ""),
                        body.get("contenu", ""), body.get("duree_heures", 1), actor,
                    )
                    log_audit(conn, actor, "CAHIER_TEXTES_SEANCE", f"Séance du {body.get('date_seance', '')} — classe #{cid}, matière #{mid}")
                elif path == "/api/cahier_textes/seance/supprimer":
                    ct.supprimer_seance(conn, int(body["id"]))
                    log_audit(conn, actor, "CAHIER_TEXTES_SEANCE_SUPPRIMEE", f"Séance #{body['id']} supprimée")
            except ValueError as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
                return
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/rattrapage":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            cid = int(body.get("classe_id", 0) or 0)
            mid = int(body.get("matiere_id", 0) or 0)
            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    "SELECT 1 FROM classe_matieres WHERE classe_id = ? AND matiere_id = ? AND enseignant_id = ?",
                    (cid, mid, ens_id),
                )
                if not cur.fetchone():
                    self._send_json({"ok": False, "error": "Accès refusé : cette classe ou matière ne vous est pas attribuée."}, status=403)
                    return
            try:
                rid = rtg.create_rattrapage(
                    conn, cid, mid, body.get("chapitre_id"), body.get("trimestre", 1),
                    body.get("date_rattrapage", ""), body.get("objectifs", ""), body.get("eleve_ids", []), actor,
                )
            except ValueError as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
                return
            log_audit(conn, actor, "RATTRAPAGE_CREE", f"Rattrapage créé — classe #{cid}, matière #{mid}")
            conn.commit()
            self._send_json({"ok": True, "id": rid})
            return

        if path == "/api/rattrapage/resultat":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            rid = int(body.get("rattrapage_id", 0) or 0)
            cid, mid = rtg.classe_matiere_of_rattrapage(conn, rid)
            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    "SELECT 1 FROM classe_matieres WHERE classe_id = ? AND matiere_id = ? AND enseignant_id = ?",
                    (cid, mid, ens_id),
                )
                if not cur.fetchone():
                    self._send_json({"ok": False, "error": "Accès refusé : cette classe ou matière ne vous est pas attribuée."}, status=403)
                    return
            rtg.update_resultat_eleve(
                conn, rid, int(body.get("eleve_id", 0) or 0),
                body.get("present", False), body.get("resultat", "Non évalué"), body.get("observation", ""),
            )
            log_audit(conn, actor, "RATTRAPAGE_RESULTAT", f"Résultat de rattrapage #{rid} mis à jour pour l'élève #{body.get('eleve_id')}")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/rattrapage/supprimer":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "PROFESSEUR")):
                return
            rid = int(body.get("id", 0) or 0)
            cid, mid = rtg.classe_matiere_of_rattrapage(conn, rid)
            if user["role"] == "PROFESSEUR":
                ens_id = int(user.get("enseignant_id") or 0)
                cur.execute(
                    "SELECT 1 FROM classe_matieres WHERE classe_id = ? AND matiere_id = ? AND enseignant_id = ?",
                    (cid, mid, ens_id),
                )
                if not cur.fetchone():
                    self._send_json({"ok": False, "error": "Accès refusé : cette classe ou matière ne vous est pas attribuée."}, status=403)
                    return
            rtg.supprimer_rattrapage(conn, rid)
            log_audit(conn, actor, "RATTRAPAGE_SUPPRIME", f"Rattrapage #{rid} supprimé")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/paiements":
            if not self._require_roles(user, ("DIRECTEUR", "INTENDANT")):
                return
            # v7.7 : contrôles (élève, montant, date), numéro = dernier + 1 sous verrou, période clôturée protégée
            annee_debut = get_params_dict(conn).get("annee_scolaire", "2026-2027")[:4]
            with caisse_mod.NUMEROTATION_LOCK:
                pay = caisse_mod.enregistrer_paiement(conn, body, user, annee_debut)
                pp.remember_label(conn, "versement", pay["libelle"])
                log_audit(conn, actor, "ENCAISSEMENT", f"Reçu {pay['numero_recu']} : {pay['montant']} FCFA ({pay['mode']}) — Élève #{pay['eleve_id']}")
                pilot_mod.record_change(conn, user=user, domaine="CAISSE", eleve_id=pay["eleve_id"], contexte=f"Reçu {pay['numero_recu']}",
                                        champ="paiement", avant="", apres=f"{pay['montant']} FCFA ({pay['mode']}) — {pay['libelle']}",
                                        ip=self._client_ip())
                if pay["cloture_ref"]:
                    log_audit(conn, actor, "OPERATION_PERIODE_CLOTUREE",
                              f"Encaissement {pay['numero_recu']} daté du {pay['date']} dans la période clôturée {pay['cloture_ref']} (Directeur)")
                conn.commit()
            self._send_json({"ok": True, "paiement_id": pay["id"], "numero_recu": pay["numero_recu"]})
            return

        if path.startswith("/api/paiements/") and path.endswith("/annuler"):
            if not self._require_roles(user, ("DIRECTEUR", "INTENDANT")):
                return
            with caisse_mod.NUMEROTATION_LOCK:
                ann = caisse_mod.annuler_paiement(conn, path.split("/")[3], body.get("motif", ""), user)
                _ann_el = conn.execute("SELECT eleve_id FROM paiements WHERE id = ?", (ann["id"],)).fetchone()
                pilot_mod.record_change(conn, user=user, domaine="CAISSE", eleve_id=_ann_el[0] if _ann_el else None,
                                        contexte=f"Reçu {ann['numero_recu']}", champ="annulation",
                                        avant=f"{ann['montant']} FCFA valide", apres=f"Annulé — motif : {ann['motif']}",
                                        ip=self._client_ip())
                log_audit(conn, actor, "ANNULATION_RECU",
                          f"Annulation tracée du reçu {ann['numero_recu']} (#{ann['id']}, {ann['montant']} FCFA) — Motif : {ann['motif']}")
                if ann["cloture_ref"]:
                    log_audit(conn, actor, "OPERATION_PERIODE_CLOTUREE",
                              f"Annulation du reçu {ann['numero_recu']} dans la période clôturée {ann['cloture_ref']} (Directeur)")
                conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/depenses":
            if not self._require_roles(user, ("DIRECTEUR", "INTENDANT")):
                return
            annee_debut = get_params_dict(conn).get("annee_scolaire", "2026-2027")[:4]
            with caisse_mod.NUMEROTATION_LOCK:
                dep = caisse_mod.enregistrer_depense(conn, body, user, annee_debut)
                pp.remember_label(conn, "depense", dep["designation"])
                pp.remember_label(conn, "beneficiaire", dep["beneficiaire"])
                log_audit(conn, actor, "DEPENSE", f"Décaissement {dep['reference']} : {dep['montant']} FCFA — {dep['designation']}")
                if dep["cloture_ref"]:
                    log_audit(conn, actor, "OPERATION_PERIODE_CLOTUREE",
                              f"Dépense {dep['reference']} datée du {dep['date']} dans la période clôturée {dep['cloture_ref']} (Directeur)")
                conn.commit()
            self._send_json({"ok": True, "reference_piece": dep["reference"]})
            return

        if path == "/api/backups/creer":
            fname, sz = save_local_backup(conn, label="manuelle")
            log_audit(conn, actor, "SAUVEGARDE_LOCALE", f"Sauvegarde locale créée : {fname} ({round(sz/1024,1)} Ko)")
            conn.commit()
            self._send_json({"ok": True, "filename": fname})
            return

        if path == "/api/cloture_annee/executer":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            nouvelle_annee = str(body.get("nouvelle_annee", "")).strip()
            if not nouvelle_annee:
                curr_yr = get_ref_year(get_params_dict(conn))
                nouvelle_annee = f"{curr_yr + 1}-{curr_yr + 2}"

            # 1) Sauvegarde automatique intégrale avant passage d'année !
            b_fname, _ = save_local_backup(conn, label="avant_cloture_annee")

            # 2) Application des décisions de passage
            sim = compute_promotion_simulation(conn)
            nb_promus, nb_red, nb_dip, nb_exc = 0, 0, 0, 0
            for d in sim["eleves"]:
                eid = d["eleve_id"]
                act = d["action"]
                if act == "PROMOUVOIR":
                    cur.execute("UPDATE eleves SET classe_id = ?, statut_pedagogique = 'Nouveau' WHERE id = ?", (d["cible_classe_id"], eid))
                    nb_promus += 1
                elif act == "REDOUBLER":
                    cur.execute("UPDATE eleves SET statut_pedagogique = 'Redoublant' WHERE id = ?", (eid,))
                    nb_red += 1
                elif act == "DIPLOME":
                    cur.execute("UPDATE eleves SET statut_actif = 'Diplômé', motif_sortie = 'Fin de cycle Terminale' WHERE id = ?", (eid,))
                    nb_dip += 1
                elif act == "EXCLURE":
                    cur.execute("UPDATE eleves SET statut_actif = 'Exclu', motif_sortie = 'Moyenne annuelle < 7/20' WHERE id = ?", (eid,))
                    nb_exc += 1

            # 3) Remise à neuf des évaluations pour la nouvelle année (l'archive complète reste dans data/backups/)
            cur.execute("DELETE FROM notes")
            cur.execute("DELETE FROM vie_scolaire")
            cur.execute("DELETE FROM trimestres_verrouilles")
            cur.execute("UPDATE parametres SET valeur = ? WHERE cle = 'annee_scolaire'", (nouvelle_annee,))
            cur.execute("UPDATE parametres SET valeur = '1' WHERE cle = 'trimestre_actif'")

            log_audit(
                conn,
                actor,
                "PASSAGE_ANNEE_SCOLAIRE",
                f"Bascule vers {nouvelle_annee} (Archive: {b_fname}) — Promus: {nb_promus}, Redoublants: {nb_red}, Diplômés: {nb_dip}, Exclus: {nb_exc}",
            )
            conn.commit()
            self._send_json({
                "ok": True,
                "archive_creee": b_fname,
                "nouvelle_annee": nouvelle_annee,
                "bilan": {"promus": nb_promus, "redoublants": nb_red, "diplomes": nb_dip, "exclus": nb_exc},
            })
            return

        if path == "/api/parametres":
            # Changement de période autorisé à Scolarité/Directeur, mais paramètres institutionnels réservés au Directeur
            allowed_keys_non_dir = {"annee_scolaire", "trimestre_actif"}
            body = {k: v for k, v in (body or {}).items() if k not in NON_IMPORTABLE_PARAM_KEYS or k in ("reseau_local_autorise", "afficher_aide_connexion")}
            if user["role"] != "DIRECTEUR" and any(k not in allowed_keys_non_dir for k in body.keys()):
                self._send_json({"ok": False, "error": "Modification des paramètres réservée au Directeur."}, status=403)
                return
            pp.check_param_changes_allowed(conn, body)  # v7.5 : paramètres critiques validés = verrouillés
            for k, v in body.items():
                if k == "catalogue_frais_annexes_parsed":
                    continue
                val_str = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else str(v)
                cur.execute(
                    "INSERT INTO parametres (cle, valeur) VALUES (?, ?) ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
                    (k, val_str),
                )
            log_audit(conn, actor, "MAJ_PARAMETRES", "Mise à jour des paramètres de l'établissement")
            conn.commit()
            self._send_json({"ok": True, "parametres": strip_private_params(get_params_dict(conn))})
            return

        if path == "/api/sync/fusionner_fichiers":
            packages = body.get("packages") or []
            if not packages and body.get("package"):
                packages = [body["package"]]
            if not packages:
                self._send_json({"ok": False, "error": "Aucun fichier .biolab fourni."}, status=400)
                return

            resultats = []
            try:
                for raw_pkg in packages:
                    pkg = json.loads(raw_pkg) if isinstance(raw_pkg, str) else raw_pkg
                    if pkg.get("pack_type") == "PACK_ECOLE_REFERENCE":
                        r_app = apply_school_reference_pack(conn, pkg, actor_name=actor)
                        resultats.append({
                            "author_nom": pkg.get("author_nom", "Direction"),
                            "author_role": pkg.get("author_role", "DIRECTEUR"),
                            "nb_notes_maj": 0,
                            "nb_autres_maj": r_app["nb_eleves"],
                            "details": r_app["summary"],
                        })
                    else:
                        r_mrg = merge_work_package(conn, pkg, user, canal="Clé USB / Fichier .biolab")
                        resultats.append(r_mrg)
                self._send_json({"ok": True, "resultats": resultats})
            except Exception as e_f:
                self._send_json({"ok": False, "error": str(e_f)}, status=400)
            return

        if path == "/api/sync/pousser_reseau":
            host_raw = str(body.get("central_host", "")).strip()
            pwd = str(body.get("password", "")).strip()
            if not host_raw:
                self._send_json({"ok": False, "error": "Veuillez indiquer l'adresse du poste Directeur/Censeur (ex: 192.168.1.15:8088)."}, status=400)
                return
            if not pwd:
                self._send_json({"ok": False, "error": "Veuillez saisir votre mot de passe ou code personnel pour signer l'envoi."}, status=400)
                return

            if not host_raw.startswith(("http://", "https://")):
                host_raw = "http://" + host_raw
            host_raw = host_raw.rstrip("/")
            if ":" not in host_raw.split("//", 1)[1]:
                host_raw += ":8088"
            # v7.4 : envoi uniquement vers une adresse IP privée du réseau local du collège (anti-SSRF / fuite)
            try:
                import ipaddress as _ipa
                _h = urlparse(host_raw).hostname or ""
                _ipo = _ipa.ip_address(_h)
                if not (_ipo.is_private or _ipo.is_loopback or _ipo.is_link_local):
                    raise ValueError
            except ValueError:
                self._send_json({"ok": False, "error": "Adresse du poste central invalide : saisissez une adresse IP locale (ex : 192.168.1.15:8088)."}, status=400)
                return

            local_pkg = build_work_package(conn, user)
            payload = json.dumps({
                "mode": "code_prof" if user["role"] == "PROFESSEUR" else "standard",
                "identifiant": user["identifiant"],
                "password": pwd,
                "package": local_pkg,
            }, ensure_ascii=False).encode("utf-8")

            req_net = urllib.request.Request(
                host_raw + "/api/sync/recevoir_reseau",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req_net, timeout=12) as resp_net:
                    net_data = json.loads(resp_net.read().decode("utf-8"))
                if not net_data.get("ok"):
                    self._send_json({"ok": False, "error": net_data.get("error", "Échec sur le poste central.")}, status=400)
                    return

                # Appliquer en retour le Pack École frais (nouveaux élèves, EDT, etc.) sans écraser le travail local
                pull_summary = ""
                if net_data.get("pack_ecole_frais"):
                    r_pull = apply_school_reference_pack(conn, net_data["pack_ecole_frais"], actor_name=f"Retour Réseau ({host_raw})")
                    pull_summary = r_pull["summary"]

                self._send_json({
                    "ok": True,
                    "merge": net_data.get("merge"),
                    "pull_summary": pull_summary,
                })
            except urllib.error.HTTPError as he:
                try:
                    err_j = json.loads(he.read().decode("utf-8"))
                    msg = err_j.get("error", str(he))
                except Exception:
                    msg = str(he)
                self._send_json({"ok": False, "error": msg}, status=he.code)
            except Exception as exc_net:
                self._send_json({
                    "ok": False,
                    "error": f"Impossible de joindre le poste central ({host_raw}). Vérifiez que les deux PC sont sur le même Wi-Fi ou utilisez l'export sur Clé USB / WhatsApp (.biolab). Détail : {exc_net}"
                }, status=502)
            return

        if path == "/api/sync/previsualiser_fichiers":
            packages_raw = body.get("packages") or []
            if not packages_raw:
                self._send_json({"ok": False, "error": "Aucun fichier .biolab fourni."}, status=400)
                return
            pkgs = [json.loads(p) if isinstance(p, str) else p for p in packages_raw]
            previews = preview_biolab_packages(
                conn, pkgs, user, (lambda _p: _verify_biolab_pack(conn, _p)), _get_prof_allowed_pairs, is_trimester_locked, _norm_login_key
            )
            self._send_json({"ok": True, "previews": previews})
            return

        if path == "/api/nebula/sessions/revoquer":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            tok_cur = self._extract_token()
            sid = str(body.get("session_id", "")).strip()
            others = bool(body.get("revoke_others_only", False))
            nb = revoke_sessions(conn, session_id_prefix=sid, revoke_others_only=others, current_token=tok_cur)
            log_audit(conn, actor, "REVOCATION_SESSION", f"{nb} session(s) révoquée(s).")
            conn.commit()
            self._send_json({"ok": True, "revoked": nb})
            return

        if path == "/api/nebula/backups/verifier":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            fn = os.path.basename(str(body.get("filename", "")).strip())
            fp = os.path.join(BACKUP_DIR, fn) if fn else DB_PATH
            ver = verify_backup_file(fp, passphrase=get_backup_passphrase(conn))
            self._send_json(ver, status=200 if ver.get("ok") else 400)
            return

        if path == "/api/nebula/backups/importer_fichier":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            import base64 as _b64
            orig_name = os.path.basename(str(body.get("filename", "")).strip())
            ext = os.path.splitext(orig_name)[1].lower()
            if ext not in (".db", ".biolab_enc"):
                self._send_json({"ok": False, "error": "Seuls les fichiers .db ou .biolab_enc peuvent être importés."}, status=400)
                return
            try:
                raw_bytes = _b64.b64decode(str(body.get("contenu_base64", "")), validate=True)
            except Exception:
                self._send_json({"ok": False, "error": "Fichier illisible (encodage invalide)."}, status=400)
                return
            if not raw_bytes:
                self._send_json({"ok": False, "error": "Fichier vide."}, status=400)
                return
            safe_base = "".join(ch for ch in os.path.splitext(orig_name)[0] if ch.isalnum() or ch in ("-", "_"))[:40] or "fichier"
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            new_filename = f"Importe_{stamp}_{safe_base}{ext}"
            os.makedirs(BACKUP_DIR, exist_ok=True)
            dest_fp = os.path.join(BACKUP_DIR, new_filename)
            with open(dest_fp, "wb") as f_imp:
                f_imp.write(raw_bytes)
            ver_imp = verify_backup_file(dest_fp, passphrase=get_backup_passphrase(conn))
            if not ver_imp.get("ok"):
                try:
                    os.remove(dest_fp)
                except Exception:
                    pass
                self._send_json({"ok": False, "error": ver_imp.get("error") or "Fichier invalide ou corrompu."}, status=400)
                return
            log_audit(conn, actor, "IMPORT_FICHIER_SAUVEGARDE", f"Fichier importé pour restauration : {new_filename}")
            conn.commit()
            self._send_json({"ok": True, "filename": new_filename, **ver_imp})
            return

        if path == "/api/nebula/backups/restaurer":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            fn = os.path.basename(str(body.get("filename", "")).strip())
            fp = os.path.join(BACKUP_DIR, fn)
            try:
                res_rest = restore_backup_into_live_db(fp, save_local_backup, conn, passphrase=get_backup_passphrase(conn))
                log_audit(conn, actor, "RESTAURATION_BASE", f"Base restaurée depuis {fn} (secours : {res_rest['safety_backup']}).")
                conn.commit()
                self._send_json({"ok": True, **res_rest})
            except Exception as e_rs:
                self._send_json({"ok": False, "error": str(e_rs)}, status=400)
            return

        if path == "/api/nebula/backups/phrase_auto":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            action_pa = str(body.get("action", "")).strip()
            if action_pa == "definir":
                phrase_pa = str(body.get("passphrase", ""))
                try:
                    set_backup_passphrase(conn, phrase_pa)
                except ValueError as e_pa:
                    self._send_json({"ok": False, "error": str(e_pa)}, status=400)
                    return
                log_audit(conn, actor, "CHIFFREMENT_AUTO_SAUVEGARDES",
                          "Phrase de chiffrement automatique des sauvegardes définie ou modifiée. "
                          "Les prochaines sauvegardes automatiques et locales seront chiffrées.")
                conn.commit()
                self._send_json({"ok": True, "configuree": True})
                return
            if action_pa == "desactiver":
                clear_backup_passphrase(conn)
                log_audit(conn, actor, "CHIFFREMENT_AUTO_SAUVEGARDES",
                          "Chiffrement automatique des sauvegardes désactivé : les prochaines seront créées en clair. "
                          "Les sauvegardes déjà chiffrées restent protégées.")
                conn.commit()
                self._send_json({"ok": True, "configuree": False})
                return
            self._send_json({"ok": False, "error": "Action inconnue : attendu 'definir' ou 'desactiver'."}, status=400)
            return

        if path == "/api/nebula/clotures_financieres":
            if not self._require_roles(user, ("DIRECTEUR", "INTENDANT")):
                return
            self._hold_numbering_lock()  # v7.7 : référence du PV attribuée et validée sous verrou
            res_cl = create_financial_closure(conn, body, actor)
            log_audit(
                conn,
                actor,
                "CLOTURE_FINANCIERE",
                f"Arrêté {res_cl['closure']['reference']} ({res_cl['closure']['periode_debut']} → {res_cl['closure']['periode_fin']}) · Solde={res_cl['closure']['solde_physique']} FCFA",
            )
            conn.commit()
            self._send_json({"ok": True, **res_cl})
            return

        if path == "/api/nebula/documents_archives":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            try:
                doc_created = archive_official_document(conn, body, user)
                log_audit(conn, actor, "ARCHIVE_DOCUMENT", f"Document archivé : {doc_created['reference_doc']} — {doc_created['titre']}")
                conn.commit()
                self._send_json({"ok": True, "document": doc_created})
            except Exception as e_dc:
                self._send_json({"ok": False, "error": str(e_dc)}, status=400)
            return

        if path == "/api/nebula/photos_eleves":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            try:
                res_ph = save_or_delete_student_photo(conn, body, actor)
                log_audit(conn, actor, "PHOTO_ELEVE", f"Mise à jour photo élève #{res_ph['eleve_id']}")
                conn.commit()
                self._send_json({"ok": True, **res_ph})
            except Exception as e_ph:
                self._send_json({"ok": False, "error": str(e_ph)}, status=400)
            return

        if path == "/api/nebula/examens":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            try:
                res_ex = save_examens_et_orientation(conn, body, user)
                self._send_json({"ok": True, **res_ex})
            except Exception as e_ex:
                self._send_json({"ok": False, "error": str(e_ex)}, status=400)
            return

        if path == "/api/nebula/vie_scolaire_parents":
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            try:
                bil = create_billet_vie_scolaire(conn, body, user)
                self._send_json({"ok": True, "billet": bil})
            except Exception as e_bv:
                self._send_json({"ok": False, "error": str(e_bv)}, status=400)
            return

        if path == "/api/nebula/basculer_base_vierge_production":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            try:
                res_bv = execute_bascule_base_vierge(conn, body, user)
                self._send_json(res_bv)
            except Exception as e_pr:
                self._send_json({"ok": False, "error": str(e_pr)}, status=400)
            return

        if path == "/api/reset_vierge":
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            caisse_mod.require_effacer_confirmation(body)  # v7.7 : mot EFFACER exigé par le serveur
            b_fname, _ = save_local_backup(conn, label="avant_remise_a_neuf")
            tables_rv = caisse_mod.existing_tables(conn, ("notes", "vie_scolaire", "trimestres_verrouilles", "paiements", "depenses", "historique_modifications", "eleves"))
            try:
                caisse_mod.purge_tables_atomic(conn, tables_rv)
                log_audit(conn, actor, "REINITIALISATION_VIERGE", f"Base vidée pour démarrage en production (sauvegarde préalable : {b_fname}).")
                conn.commit()
            except RuntimeError as exc_rv:
                self._send_json({"ok": False, "error": str(exc_rv), "backup": b_fname}, status=500)
                return
            self._send_json({"ok": True, "backup": b_fname})
            return

        self._send_json({"ok": False, "error": f"Action POST inconnue : {path}"}, status=404)

    # ---------------- ROUTES PUT ----------------
    def _handle_api_put(self, conn, path, body):
        user = self._get_authenticated_user(conn)
        if not user:
            self._send_json({"ok": False, "auth_required": True, "error": "Veuillez vous connecter."}, status=401)
            return
        actor = user["nom_complet"]
        cur = conn.cursor()

        if path.startswith("/api/utilisateurs/"):
            if not self._require_roles(user, ("DIRECTEUR",)):
                return
            uid = int(path.split("/")[3])
            nom_c = str(body.get("nom_complet", "")).strip()
            role = body.get("role", "CENSEUR")
            if role == "SCOLARITE":
                role = "CENSEUR"
            actif = 1 if body.get("actif", True) else 0
            new_pwd = str(body.get("new_password", "")).strip()

            # Empêcher de désactiver le dernier Directeur actif
            if actif == 0 or role != "DIRECTEUR":
                cur.execute("SELECT COUNT(*) AS c FROM utilisateurs WHERE role = 'DIRECTEUR' AND actif = 1 AND id != ?", (uid,))
                if cur.fetchone()["c"] == 0:
                    self._send_json({"ok": False, "error": "Impossible de retirer ou désactiver le seul compte Directeur actif."}, status=400)
                    return

            cur.execute("UPDATE utilisateurs SET nom_complet=?, role=?, actif=? WHERE id=?", (nom_c, role, actif, uid))
            if actif == 0:
                cur.execute("DELETE FROM sessions WHERE user_id = ?", (uid,))
            if new_pwd:
                if len(new_pwd) < MIN_PASSWORD_LENGTH:
                    self._send_json({"ok": False, "error": f"Le nouveau mot de passe provisoire doit comporter au moins {MIN_PASSWORD_LENGTH} caractères."}, status=400)
                    conn.rollback()
                    return
                cur.execute("UPDATE utilisateurs SET password_hash=?, must_change_password=1 WHERE id=?", (hash_password(new_pwd), uid))
                cur.execute("DELETE FROM sessions WHERE user_id = ?", (uid,))
            log_audit(conn, actor, "MAJ_UTILISATEUR", f"Mise à jour du compte #{uid} ({nom_c} — {role})")
            conn.commit()
            self._send_json({"ok": True})
            return

        if path.startswith("/api/enseignants/"):
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR", "INTENDANT")):
                return
            ens_id = int(path.split("/")[3])
            # L'Intendant ne peut mettre à jour que les heures/taux des vacataires pour la paie
            if user["role"] == "INTENDANT":
                cur.execute(
                    "UPDATE enseignants SET taux_horaire=?, heures_mois=? WHERE id=?",
                    (int(body.get("taux_horaire", 0) or 0), int(body.get("heures_mois", 0) or 0), ens_id),
                )
                conn.commit()
                self._send_json({"ok": True})
                return

            m1_id = int(body["matiere_id_1"]) if body.get("matiere_id_1") else None
            m2_id = int(body["matiere_id_2"]) if body.get("matiere_id_2") else None
            if m1_id and m2_id and m1_id == m2_id:
                m2_id = None
            spec_parts = []
            for mid_x in (m1_id, m2_id):
                if mid_x:
                    cur.execute("SELECT nom FROM matieres WHERE id = ?", (mid_x,))
                    mr = cur.fetchone()
                    if mr:
                        spec_parts.append(mr["nom"])
            specialite_txt = " & ".join(spec_parts) if spec_parts else body.get("specialite", "")
            nom_complet = str(body.get("nom_complet", "")).strip()
            nom_user = str(body.get("nom_utilisateur") or nom_complet).strip()

            cur.execute(
                """UPDATE enseignants
                   SET nom_complet=?, nom_utilisateur=?, telephone=?, specialite=?, matiere_id_1=?, matiere_id_2=?, statut=?, taux_horaire=?, heures_mois=?
                   WHERE id=?""",
                (
                    nom_complet,
                    nom_user,
                    body.get("telephone", ""),
                    specialite_txt,
                    m1_id,
                    m2_id,
                    body.get("statut", "Fonctionnaire État"),
                    int(body.get("taux_horaire", 0) or 0),
                    int(body.get("heures_mois", 0) or 0),
                    ens_id,
                ),
            )
            cur.execute("UPDATE utilisateurs SET identifiant=?, nom_complet=? WHERE enseignant_id=?", (nom_user, nom_complet, ens_id))
            conn.commit()
            self._send_json({"ok": True})
            return

        if path.startswith("/api/eleves/"):
            if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
                return
            eid = int(path.split("/")[3])
            _el_before = pilot_mod.snapshot_eleve(conn, eid)
            _orig_before = (conn.execute("SELECT etablissement_origine FROM eleves_complements WHERE eleve_id = ?", (eid,)).fetchone() or [""])[0] if "etablissement_origine" in body else None
            _type_handicap = str(body.get("type_handicap") or "Aucun").strip()
            if _type_handicap not in vsp.HANDICAP_TYPES:
                _type_handicap = "Aucun"
            _situation_orpheline = str(body.get("situation_orpheline") or "Aucun").strip()
            if _situation_orpheline not in vsp.ORPHELIN_TYPES:
                _situation_orpheline = "Aucun"
            cur.execute(
                """UPDATE eleves
                   SET nom=?, prenom=?, sexe=?, date_naissance=?, lieu_naissance=?, classe_id=?,
                       statut_pedagogique=?, regime_tarifaire=?, est_edi=?, parent_nom=?, parent_telephone=?, parent_localite=?,
                       type_handicap=?, situation_orpheline=?
                   WHERE id=?""",
                (
                    str(body.get("nom", "")).strip().upper(),
                    str(body.get("prenom", "")).strip(),
                    body.get("sexe", "M"),
                    body.get("date_naissance", ""),
                    body.get("lieu_naissance", "Diabo"),
                    int(body["classe_id"]),
                    body.get("statut_pedagogique", "Nouveau"),
                    body.get("regime_tarifaire", "Affecté État"),
                    1 if body.get("est_edi") else 0,
                    body.get("parent_nom", ""),
                    body.get("parent_telephone", ""),
                    body.get("parent_localite", "Diabo"),
                    _type_handicap,
                    _situation_orpheline,
                    eid,
                ),
            )
            if "etablissement_origine" in body:
                pp.save_student_complements(conn, eid, {"etablissement_origine": body.get("etablissement_origine")})
            # v7.8 : historique de la fiche élève (avant -> après)
            _el_after = pilot_mod.snapshot_eleve(conn, eid)
            pilot_mod.record_row_diff(conn, _el_before, _el_after, pilot_mod.ELEVE_FIELDS, user=user, domaine="FICHE_ELEVE",
                                      eleve_id=eid, contexte="Modification de la fiche", ip=self._client_ip(),
                                      value_mapper=pilot_mod.class_name_mapper(conn))
            if _orig_before is not None:
                pilot_mod.record_row_diff(conn, {"etablissement_origine": _orig_before},
                                          {"etablissement_origine": str(body.get("etablissement_origine") or "").strip()},
                                          ("etablissement_origine",), user=user, domaine="FICHE_ELEVE", eleve_id=eid,
                                          contexte="Modification de la fiche", ip=self._client_ip())
            conn.commit()
            self._send_json({"ok": True})
            return

        self._send_json({"ok": False, "error": f"Route PUT inconnue : {path}"}, status=404)

    # ---------------- ROUTES DELETE ----------------
    def _handle_api_delete(self, conn, path):
        user = self._get_authenticated_user(conn)
        if not user:
            self._send_json({"ok": False, "auth_required": True, "error": "Veuillez vous connecter."}, status=401)
            return
        if not self._require_roles(user, ("DIRECTEUR", "CENSEUR")):
            return
        cur = conn.cursor()
        if path.startswith("/api/classe_matieres/"):
            cm_id = int(path.split("/")[3])
            pp.require_editable(conn, "coefficients")
            cur.execute("DELETE FROM classe_matieres WHERE id = ?", (cm_id,))
            conn.commit()
            self._send_json({"ok": True})
            return
        if path.startswith("/api/emplois_du_temps/"):
            edt_id = int(path.split("/")[3])
            cur.execute("DELETE FROM emplois_du_temps WHERE id = ?", (edt_id,))
            conn.commit()
            self._send_json({"ok": True})
            return
        self._send_json({"ok": False, "error": f"Route DELETE inconnue : {path}"}, status=404)


class ReuseThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def _setup_windowless_logging():
    """Sous Windows pythonw.exe (mode sans fenêtre noire), redirige stdout/stderr vers data/biolab_server.log."""
    if sys.stdout is None or sys.stderr is None:
        try:
            log_dir = os.path.dirname(DB_PATH)
            os.makedirs(log_dir, exist_ok=True)
            log_fp = open(os.path.join(log_dir, "biolab_server.log"), "a", encoding="utf-8", buffering=1)
            if sys.stdout is None:
                sys.stdout = log_fp
            if sys.stderr is None:
                sys.stderr = log_fp
        except Exception:
            devnull = open(os.devnull, "w", encoding="utf-8")
            if sys.stdout is None:
                sys.stdout = devnull
            if sys.stderr is None:
                sys.stderr = devnull


def _open_windows_cockpit_url(url: str):
    """Ouvre l'interface BIOLAB_VISION dans le navigateur par défaut sous Windows."""
    opened = False
    if hasattr(os, "startfile"):
        try:
            os.startfile(url)  # type: ignore[attr-defined]
            opened = True
        except Exception:
            pass
    if not opened:
        try:
            opened = bool(webbrowser.open(url, new=2))
        except Exception:
            pass
    if not opened and os.name == "nt":
        try:
            subprocess.Popen(
                ["cmd.exe", "/c", "start", "", url],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            pass


def _cli_encrypted_usb_backup(dest_dir: str) -> int:
    """`python server.py --sauvegarde-usb E:\\` : sauvegarde chiffrée authentifiée vers une clé USB (phrase demandée)."""
    import getpass
    if not dest_dir or not os.path.isdir(dest_dir):
        print(f"Dossier de destination introuvable : {dest_dir!r}")
        return 2
    phrase = getpass.getpass("Phrase secrète de chiffrement (8 caractères minimum) : ")
    phrase2 = getpass.getpass("Confirmez la phrase secrète : ")
    if phrase != phrase2:
        print("Les deux phrases ne correspondent pas.")
        return 3
    init_db(seed_demo=False)
    c = get_connection()
    try:
        fname, enc = create_encrypted_backup_snapshot(c, phrase, label="USB_Chiffree")
    except ValueError as ve:
        print(str(ve))
        return 4
    finally:
        c.close()
    target = os.path.join(dest_dir, fname)
    with open(target, "wb") as f:
        f.write(enc)
    print(f"Sauvegarde chiffrée et authentifiée écrite : {target} ({round(len(enc)/1024,1)} Ko)")
    print("Conservez la phrase secrète en lieu sûr : sans elle, la restauration est impossible.")
    return 0


def _cli_restore_encrypted_usb(src_file: str, passphrase: str = None) -> int:
    """
    `python server.py --restaurer-usb E:\\Sauvegarde_USB_Chiffree_xxx.biolab_enc` :
    déchiffre (HMAC vérifié AVANT déchiffrement), contrôle l'intégrité SQLite, puis dépose la base dans
    data/backups/ : le Directeur la restaure ensuite via Paramètres > Sauvegardes > Restaurer (avec archive préalable).
    La base active n'est JAMAIS écrasée directement par cette commande.
    """
    import getpass
    if not src_file or not os.path.isfile(src_file):
        print(f"Fichier chiffré introuvable : {src_file!r}")
        return 2
    phrase = passphrase if passphrase is not None else getpass.getpass("Phrase secrète de la sauvegarde : ")
    try:
        with open(src_file, "rb") as f:
            raw = decrypt_backup_bytes(f.read(), phrase)
    except ValueError as ve:
        print(str(ve))
        return 3
    os.makedirs(BACKUP_DIR, exist_ok=True)
    out_name = f"Restauree_USB_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    out_fp = os.path.join(BACKUP_DIR, out_name)
    with open(out_fp, "wb") as f:
        f.write(raw)
    chk = verify_sqlite_backup_integrity(out_fp)
    if not chk.get("ok"):
        os.remove(out_fp)
        print(f"Base déchiffrée invalide : {chk.get('error')}")
        return 4
    print(f"Sauvegarde déchiffrée et vérifiée : {out_fp}")
    print("Ouvrez BIOLAB_VISION (Directeur) > Paramètres > Sauvegardes, puis cliquez « Restaurer » sur ce fichier.")
    return 0


def _cli_verify_after_update() -> int:
    """
    `python server.py --verifier-maj` : contrôle non interactif exécuté par l'installateur juste
    après avoir copié une nouvelle version par-dessus une installation existante, avant de proposer
    de rouvrir le logiciel. Applique les migrations, puis vérifie l'intégrité de la base active.

    Code de retour 0 = mise à jour saine. Code non nul = échec détecté ; l'installateur restaure
    alors automatiquement la version précédente (dossier complet, code et données) qu'il avait
    sauvegardée avant de copier les nouveaux fichiers. Aucune confirmation interactive n'est
    demandée : ce contrôle doit pouvoir s'exécuter seul depuis un script .bat.
    """
    try:
        init_db(seed_demo=False)
    except Exception as exc:
        print(f"[ÉCHEC] Initialisation de la base impossible après mise à jour : {exc}")
        return 2
    try:
        conn = get_connection()
    except Exception as exc:
        print(f"[ÉCHEC] Base de données illisible après mise à jour : {exc}")
        return 3
    try:
        run_versioned_migrations(conn)
    except Exception as exc:
        print(f"[ÉCHEC] Une migration a échoué après mise à jour : {exc}")
        return 4
    finally:
        try:
            conn.close()
        except Exception:
            pass
    verif = verify_sqlite_backup_integrity(DB_PATH)
    if not verif.get("ok"):
        print(f"[ÉCHEC] Contrôle d'intégrité après mise à jour : {verif.get('error')}")
        return 5
    print(
        f"[OK] Mise à jour vérifiée : base intègre "
        f"({verif.get('nb_eleves')} élève(s), {verif.get('nb_notes')} note(s), année {verif.get('annee_scolaire')})."
    )
    return 0


def _wait_and_open_cockpit(port: int, scheme: str = "http"):
    url = f"{scheme}://127.0.0.1:{port}/?v=nebula_7_8b"
    for _ in range(25):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                break
        except OSError:
            time.sleep(0.15)
    _open_windows_cockpit_url(url)


def _run_periodic_integrity_check():
    """
    Contrôle d'intégrité SQLite sur la base active (lecture seule, sans interrompre le service :
    le mode WAL autorise cette lecture pendant que le logiciel continue de fonctionner normalement).
    En cas d'anomalie, une alerte CRITIQUE est déposée pour le Directeur (bandeau « Alertes »),
    l'invitant à restaurer la dernière sauvegarde saine depuis Paramètres > Sauvegardes.
    """
    verif = verify_sqlite_backup_integrity(DB_PATH)
    if verif.get("ok"):
        return
    try:
        conn_chk = get_connection()
        try:
            record_security_alert(
                conn_chk,
                "INTEGRITE_BASE",
                f"Contrôle périodique d'intégrité en échec : {verif.get('error')}. "
                "Restaurez la dernière sauvegarde saine depuis Paramètres > Sauvegardes.",
                niveau="CRITIQUE",
            )
            conn_chk.commit()
        finally:
            conn_chk.close()
        print(f"[Intégrité] ⚠️ Anomalie détectée : {verif.get('error')}", flush=True)
    except Exception as exc_alert:
        try:
            print(f"[Intégrité] Anomalie détectée mais alerte non enregistrée : {exc_alert}", flush=True)
        except Exception:
            pass


def _auto_backup_loop():
    """
    Sauvegarde quotidienne automatique (sqlite3.backup), 14 copies conservées, vérifiée toutes les 10 min
    (coût négligeable : rien n'est refait si la copie du jour existe), puis copie vers la clé USB
    « BIOLAB_SAUVEGARDES » si elle est branchée (v7.7). Un contrôle d'intégrité de la base active est
    également effectué toutes les 4 heures de fonctionnement (v7.13), indépendamment des sauvegardes.
    """
    from core.backup import copy_daily_backups_to_usb
    INTEGRITY_CHECK_EVERY_ITER = 24  # 24 × 10 min = 4 heures
    iteration = 0
    while True:
        try:
            res_b = ensure_daily_automatic_backup(keep_days=14)
            if res_b.get("created"):
                print(f"[Sauvegarde auto] {res_b['daily_file']} créée ({res_b['pruned']} ancienne(s) supprimée(s))", flush=True)
        except Exception as exc_b:
            try:
                print(f"[Sauvegarde auto] Échec : {exc_b}", flush=True)
            except Exception:
                pass
        try:
            for dst in copy_daily_backups_to_usb(keep=14):
                print(f"[Sauvegarde auto] Copie vers la clé USB : {dst}", flush=True)
        except Exception as exc_u:
            try:
                print(f"[Sauvegarde auto] Copie USB impossible : {exc_u}", flush=True)
            except Exception:
                pass
        if iteration % INTEGRITY_CHECK_EVERY_ITER == 0:
            try:
                _run_periodic_integrity_check()
            except Exception as exc_i:
                try:
                    print(f"[Intégrité] Contrôle périodique impossible : {exc_i}", flush=True)
                except Exception:
                    pass
        iteration += 1
        time.sleep(600)


def _resolve_bind_host(cli_bind):
    """127.0.0.1 par défaut ; 0.0.0.0 uniquement si le Directeur a activé le mode réseau local ou via --bind explicite."""
    if cli_bind:
        return cli_bind
    try:
        c = get_connection()
        try:
            row = c.execute("SELECT valeur FROM parametres WHERE cle = 'reseau_local_autorise'").fetchone()
        finally:
            c.close()
        if row and str(row[0]) == "1":
            return "0.0.0.0"
    except Exception:
        pass
    return "127.0.0.1"


def _parse_cli_options(argv):
    opts = {"port": int(os.environ.get("PORT", "8088")), "bind": "", "tls_cert": "", "tls_key": "", "preview": False, "seed_demo": False, "mode_formation": False}
    for i, arg in enumerate(argv):
        nxt = argv[i + 1] if i + 1 < len(argv) else ""
        if arg == "--port" and nxt:
            opts["port"] = int(nxt)
        elif arg == "--bind" and nxt:
            opts["bind"] = nxt
        elif arg == "--tls-cert" and nxt:
            opts["tls_cert"] = nxt
        elif arg == "--tls-key" and nxt:
            opts["tls_key"] = nxt
        elif arg == "--preview":
            opts["preview"] = True
        elif arg == "--demo":
            opts["seed_demo"] = True
        elif arg == "--formation":
            opts["mode_formation"] = True
    return opts


def _run_startup_health_check(requested_port):
    """
    Contrôles rapides au lancement, en français, sans jamais bloquer le démarrage :
    espace disque disponible, base de données lisible, port demandé déjà occupé ou non.
    """
    messages = []
    try:
        data_dir = os.path.dirname(DB_PATH) or "."
        os.makedirs(data_dir, exist_ok=True)
        usage = shutil.disk_usage(data_dir)
        free_mb = usage.free / (1024 * 1024)
        if free_mb < 200:
            messages.append(f"⚠️  Espace disque faible : {free_mb:.0f} Mo libres seulement. Libérez de la place pour que les sauvegardes puissent continuer.")
        else:
            messages.append(f"✅ Espace disque disponible : {free_mb:.0f} Mo.")
    except Exception as exc:
        messages.append(f"⚠️  Impossible de vérifier l'espace disque : {exc}")

    if os.path.isfile(DB_PATH):
        try:
            test_conn = sqlite3.connect(DB_PATH, timeout=5.0)
            try:
                check = test_conn.execute("PRAGMA quick_check;").fetchone()[0]
            finally:
                test_conn.close()
            if str(check).lower() == "ok":
                messages.append("✅ Base de données locale lisible et cohérente.")
            else:
                messages.append(f"⚠️  La base de données signale un problème ({check}). Si des erreurs apparaissent, restaurez une sauvegarde récente depuis Paramètres > Sauvegardes.")
        except Exception as exc:
            messages.append(f"⚠️  Impossible de lire la base de données ({exc}). Vérifiez qu'aucun autre programme ne l'utilise, ou restaurez une sauvegarde.")
    else:
        messages.append("ℹ️  Aucune base de données existante : elle sera créée au premier lancement.")

    try:
        with socket.create_connection(("127.0.0.1", int(requested_port)), timeout=0.3):
            messages.append(f"ℹ️  Le port {requested_port} est déjà utilisé (probablement par une instance déjà lancée) : un port de repli sera utilisé automatiquement.")
    except OSError:
        messages.append(f"✅ Port {requested_port} disponible.")

    return messages


def run_server(port=8088, bind_host="", tls_cert="", tls_key="", preview=False, seed_demo=False, mode_formation=False):
    os.chdir(BASE_DIR)
    _setup_windowless_logging()
    PREVIEW_MODE["enabled"] = bool(preview)
    TRAINING_MODE["enabled"] = bool(mode_formation)
    scheme = "https" if (tls_cert and tls_key) else "http"

    # v7.6 : fenêtre Windows native (pywebview/WebView2) -> repli Edge --app -> navigateur par défaut.
    import desktop_window as _dw
    display_mode = _dw.resolve_launch_mode(sys.argv, os.environ)
    window_icon = os.path.join(BASE_DIR, "static", "assets", "biolab_nebula.ico")
    window_storage = os.path.join(os.path.dirname(DB_PATH), "fenetre_webview2")

    # Sous Windows, si le serveur tourne déjà en arrière-plan sur ce port, on rouvre simplement l'interface !
    if display_mode != "aucun":
        try:
            import ssl as _ssl_chk
            _ctx_chk = _ssl_chk._create_unverified_context() if scheme == "https" else None
            with urllib.request.urlopen(f"{scheme}://127.0.0.1:{port}/api/auth/public_profiles", timeout=0.8, context=_ctx_chk) as resp:
                if resp.status == 200:
                    _dw.launch_interface(f"{scheme}://127.0.0.1:{port}/?v=nebula_7_8b", mode=display_mode,
                                         storage_dir=window_storage, icon=window_icon, owns_server=False)
                    return
        except Exception:
            pass

    for _msg in _run_startup_health_check(port):
        try:
            print(_msg, flush=True)
        except Exception:
            pass

    init_db(seed_demo=seed_demo)
    _mconn = get_connection()
    try:
        run_versioned_migrations(_mconn)
    finally:
        _mconn.close()

    host = _resolve_bind_host(bind_host)
    bound_port = port
    server = None
    for candidate in (port, port + 1, port + 2, port + 3, 8095):
        try:
            server = ReuseThreadingHTTPServer((host, candidate), CEGDiaboHandler)
            bound_port = candidate
            break
        except OSError:
            continue
    if server is None:
        server = ReuseThreadingHTTPServer((host, 0), CEGDiaboHandler)
        bound_port = server.server_address[1]

    if scheme == "https":
        import ssl
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(certfile=tls_cert, keyfile=tls_key)
        server.socket = ctx.wrap_socket(server.socket, server_side=True)

    threading.Thread(target=_auto_backup_loop, daemon=True).start()

    try:
        print("============================================================", flush=True)
        print("  BIOLAB_VISION 7.8 (NEBULA « Pilotage » : alertes, progression, journal + Correctifs d'audit) — CEG DE DIABO", flush=True)
        print(f"  Écoute : {scheme}://{host}:{bound_port}  (local : {scheme}://127.0.0.1:{bound_port})", flush=True)
        if host == "127.0.0.1":
            print("  Mode sécurisé : accès limité à ce PC (activez le réseau local dans Paramètres > Sécurité).", flush=True)
        print(f"  Base SQLite locale : {DB_PATH}", flush=True)
        if TRAINING_MODE["enabled"]:
            print("  🎓 MODE FORMATION ACTIF — base d'entraînement séparée, aucune donnée réelle utilisée.", flush=True)
        print("============================================================", flush=True)
    except Exception:
        pass

    if display_mode == "aucun":
        server.serve_forever()
        return

    # Serveur en arrière-plan + fenêtre sur le fil principal ; fermer la fenêtre arrête proprement le logiciel.
    backend, outcome = _dw.serve_with_interface(
        server,
        f"{scheme}://127.0.0.1:{bound_port}/?v=nebula_7_8b",
        mode=display_mode,
        lan_mode=(host != "127.0.0.1"),
        storage_dir=window_storage,
        icon=window_icon,
    )
    try:
        print(f"[Fenêtre] Interface : {backend} — fin : {outcome}", flush=True)
    except Exception:
        pass


if __name__ == "__main__":
    try:
        _opts = _parse_cli_options(sys.argv)
        if "--sauvegarde-usb" in sys.argv:
            _k = sys.argv.index("--sauvegarde-usb")
            _dest = sys.argv[_k + 1] if _k + 1 < len(sys.argv) else ""
            sys.exit(_cli_encrypted_usb_backup(_dest))
        if "--restaurer-usb" in sys.argv:
            _k = sys.argv.index("--restaurer-usb")
            _src = sys.argv[_k + 1] if _k + 1 < len(sys.argv) else ""
            sys.exit(_cli_restore_encrypted_usb(_src))
        if "--verifier-maj" in sys.argv:
            sys.exit(_cli_verify_after_update())
        run_server(
            port=_opts["port"],
            bind_host=_opts["bind"],
            tls_cert=_opts["tls_cert"],
            tls_key=_opts["tls_key"],
            preview=_opts["preview"],
            seed_demo=_opts["seed_demo"],
            mode_formation=_opts["mode_formation"],
        )
    except Exception as fatal_exc:
        _setup_windowless_logging()
        tb_txt = traceback.format_exc()
        try:
            print(tb_txt, flush=True)
        except Exception:
            pass
        if os.name == "nt":
            try:
                import ctypes
                ctypes.windll.user32.MessageBoxW(
                    0,
                    f"Erreur au démarrage de BIOLAB_VISION :\n\n{fatal_exc}\n\nDétails enregistrés dans data\\biolab_server.log",
                    "BIOLAB_VISION 7.0 — Diagnostic",
                    0x10,
                )
            except Exception:
                pass
        raise
