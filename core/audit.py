"""
BIOLAB NEBULA 7.0 (v7.4 Hardened) — Core Audit Trail, Security Alerts & System Diagnostics
Inclut l'adresse IP source sur chaque événement, le différentiel Avant → Après sur les notes,
et les alertes critiques au Directeur (déverrouillage / modification post-clôture, échecs répétés).
"""

import os
import platform
import shutil
import sqlite3
import sys
from datetime import datetime

from core.database import BACKUP_DIR, DB_PATH, V6_CANONICAL_TABLES, list_applied_migrations
from core.backup import get_latest_backup_info


def _ensure_security_alerts_table(conn):
    conn.execute(
        """CREATE TABLE IF NOT EXISTS alertes_securite (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            horodatage TEXT NOT NULL,
            niveau TEXT NOT NULL DEFAULT 'CRITIQUE',
            categorie TEXT NOT NULL,
            message TEXT NOT NULL,
            ip_source TEXT DEFAULT '',
            utilisateur TEXT DEFAULT '',
            acquittee INTEGER NOT NULL DEFAULT 0
        )"""
    )


def record_audit_event(conn, actor, action, details="", ip_source=""):
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(journal_audit)").fetchall()}
    if "ip_source" in cols:
        conn.execute(
            "INSERT INTO journal_audit (horodatage, utilisateur, action, details, ip_source) VALUES (?, ?, ?, ?, ?)",
            (now_s, str(actor or "Système"), str(action or "INFO"), str(details or ""), str(ip_source or "")),
        )
    else:
        conn.execute(
            "INSERT INTO journal_audit (horodatage, utilisateur, action, details) VALUES (?, ?, ?, ?)",
            (now_s, str(actor or "Système"), str(action or "INFO"), str(details or "")),
        )


def record_security_alert(conn, categorie, message, ip_source="", utilisateur="", niveau="CRITIQUE"):
    _ensure_security_alerts_table(conn)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """INSERT INTO alertes_securite (horodatage, niveau, categorie, message, ip_source, utilisateur, acquittee)
           VALUES (?, ?, ?, ?, ?, ?, 0)""",
        (now_s, str(niveau), str(categorie), str(message), str(ip_source or ""), str(utilisateur or "")),
    )


def list_active_security_alerts(conn, limit=25):
    _ensure_security_alerts_table(conn)
    rows = conn.execute(
        "SELECT * FROM alertes_securite WHERE acquittee = 0 ORDER BY id DESC LIMIT ?",
        (int(limit),),
    ).fetchall()
    return [dict(r) for r in rows]


def query_audit_history(conn, search_q="", action_filter="", limit=250):
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(journal_audit)").fetchall()}
    ip_col = "COALESCE(ip_source, '')" if "ip_source" in cols else "''"
    sql = f"SELECT id, horodatage, utilisateur, action, details, {ip_col} AS ip_source FROM journal_audit WHERE 1=1"
    args = []
    if action_filter:
        sql += " AND action = ?"
        args.append(action_filter)
    if search_q:
        like = f"%{search_q.strip()}%"
        sql += " AND (utilisateur LIKE ? OR action LIKE ? OR details LIKE ?)"
        args.extend([like, like, like])
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(int(limit))

    rows = [dict(r) for r in conn.execute(sql, tuple(args)).fetchall()]
    distinct_actions = [
        r[0]
        for r in conn.execute("SELECT DISTINCT action FROM journal_audit ORDER BY action ASC").fetchall()
        if r[0]
    ]
    return {"events": rows, "actions": distinct_actions}


def build_technical_health_status(conn, local_ips=None):
    cur = conn.cursor()
    integ = cur.execute("PRAGMA integrity_check;").fetchone()[0]
    quick = cur.execute("PRAGMA quick_check;").fetchone()[0]
    jmode = cur.execute("PRAGMA journal_mode;").fetchone()[0]
    fk_on = cur.execute("PRAGMA foreign_keys;").fetchone()[0]
    sqlite_ver = sqlite3.sqlite_version

    db_size_kb = round(os.path.getsize(DB_PATH) / 1024, 1) if os.path.isfile(DB_PATH) else 0.0
    backups_count = len([f for f in os.listdir(BACKUP_DIR) if f.endswith((".db", ".biolab_enc"))]) if os.path.isdir(BACKUP_DIR) else 0
    derniere_sauvegarde = get_latest_backup_info()
    latest_backup = (
        f"{derniere_sauvegarde['filename']} ({derniere_sauvegarde['modified_at']})"
        if derniere_sauvegarde else "Aucune"
    )

    existing_tables = {
        r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    v6_preserved = all(t in existing_tables for t in V6_CANONICAL_TABLES)

    table_counts = {}
    for tbl in sorted(existing_tables):
        if tbl.startswith("sqlite_"):
            continue
        table_counts[tbl] = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]

    def count_where(table, clause=""):
        if table not in existing_tables:
            return 0
        try:
            return cur.execute(f"SELECT COUNT(*) FROM {table} {clause}").fetchone()[0]
        except sqlite3.Error:
            return table_counts.get(table, 0)

    # Alias conservés pour les écrans NEBULA récents et les anciens consommateurs.
    counts = {
        "eleves_actifs": count_where("eleves", "WHERE statut_actif = 'Actif'"),
        "enseignants": count_where("enseignants"),
        "classes": count_where("classes"),
        "notes": count_where("notes"),
        "paiements": count_where("paiements", "WHERE annule = 0"),
        "clotures_financieres": count_where("clotures_financieres"),
        "archives_documentaires": count_where("archives_documentaires"),
        "synchronisations": count_where("journal_synchronisations") or count_where("synchronisations"),
    }
    try:
        import openpyxl  # noqa: F401
        openpyxl_available = True
    except ImportError:
        openpyxl_available = False

    DISK_LOW_THRESHOLD_MB = 200
    try:
        usage = shutil.disk_usage(os.path.dirname(DB_PATH) or ".")
        disk_free_mb = round(usage.free / (1024 * 1024))
        disk_total_mb = round(usage.total / (1024 * 1024))
        disk_free_pct = round(100.0 * usage.free / usage.total, 1) if usage.total else None
        disk_low = disk_free_mb < DISK_LOW_THRESHOLD_MB
    except Exception:
        disk_free_mb = disk_total_mb = disk_free_pct = None
        disk_low = False

    version = "BIOLAB_VISION 7.4 (BIOLAB NEBULA – Design System 7.0 Hardened)"
    plateforme = f"{platform.system()} {platform.release()}"
    return {
        "version_logiciel": version,
        "software_version": version,
        "python_version": sys.version.split()[0],
        "plateforme": plateforme,
        "os_platform": plateforme,
        "sqlite_version": sqlite_ver,
        "integrity_check": integ,
        "quick_check": quick,
        "journal_mode": jmode.upper(),
        "foreign_keys": bool(fk_on),
        "db_size_kb": db_size_kb,
        "disk_free_mb": disk_free_mb,
        "disk_total_mb": disk_total_mb,
        "disk_free_pct": disk_free_pct,
        "disk_low": disk_low,
        "v6_tables_intact": v6_preserved,
        "v6_17_tables_preserved": v6_preserved,
        "v6_canonical_count": len(V6_CANONICAL_TABLES),
        "tables_total": len(table_counts),
        "migrations": list_applied_migrations(conn),
        "backups_count": backups_count,
        "latest_backup": latest_backup,
        "derniere_sauvegarde": derniere_sauvegarde,
        "table_counts": table_counts,
        "counts": counts,
        "offline_openpyxl_bundled": openpyxl_available,
        "local_ips": list(local_ips or []),
    }
