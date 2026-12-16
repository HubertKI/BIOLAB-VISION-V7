"""
BIOLAB NEBULA 7.0 (v7.4 Hardened) — Core Backup Integrity, 14-Day Auto-Rotation & Authenticated USB Encryption
Garantit l'intégrité SQLite (PRAGMA integrity_check + SHA-256 + test :memory:), la rotation automatique
des 14 derniers jours via sqlite3.backup(), et le chiffrement hors-ligne authentifié (PBKDF2 + SHA256-CTR + HMAC-SHA256).
"""

import hashlib
import hmac
import os
import shutil
import secrets
import sqlite3
import tempfile
from datetime import datetime, timedelta

from core.database import BACKUP_DIR, DB_PATH, open_readonly_db

ENC_MAGIC = b"BIOLAB_ENC_V1\n"


def compute_file_sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sqlite_backup_integrity(filepath):
    if not filepath or not os.path.isfile(filepath):
        return {"ok": False, "error": "Fichier de sauvegarde introuvable."}
    size_b = os.path.getsize(filepath)
    if size_b < 4096:
        return {"ok": False, "error": "Fichier trop petit ou vide."}

    try:
        sha = compute_file_sha256(filepath)
        ro = open_readonly_db(filepath)
        try:
            integ = ro.execute("PRAGMA integrity_check;").fetchone()[0]
            if str(integ).lower() != "ok":
                return {"ok": False, "error": f"PRAGMA integrity_check en échec : {integ}"}
            tables = {r[0] for r in ro.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "eleves" not in tables or "notes" not in tables or "parametres" not in tables:
                return {"ok": False, "error": "Tables essentielles manquantes dans la sauvegarde."}
            nb_el = ro.execute("SELECT COUNT(*) FROM eleves").fetchone()[0]
            nb_nt = ro.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
            an_row = ro.execute("SELECT valeur FROM parametres WHERE cle='annee_scolaire'").fetchone()
            annee = an_row[0] if an_row else "—"

            mem = sqlite3.connect(":memory:")
            try:
                ro.backup(mem)
                chk_mem = mem.execute("PRAGMA quick_check;").fetchone()[0]
                if str(chk_mem).lower() != "ok":
                    return {"ok": False, "error": "Simulation de restauration en mémoire échouée."}
            finally:
                mem.close()
        finally:
            ro.close()

        return {
            "ok": True,
            "integrity": "ok",
            "restore_simulation": "ok",
            "sha256": sha,
            "size_kb": round(size_b / 1024, 1),
            "tables_count": len(tables),
            "nb_eleves": nb_el,
            "nb_notes": nb_nt,
            "annee_scolaire": annee,
        }
    except Exception as exc:
        return {"ok": False, "error": f"Archive SQLite corrompue ou illisible : {exc}"}


def ensure_daily_automatic_backup(conn=None, keep_days=14):
    """
    Crée automatiquement une sauvegarde quotidienne atomique via sqlite3.backup()
    (Auto_Quotidienne_YYYY-MM-DD.db) et conserve les `keep_days` derniers jours.
    """
    os.makedirs(BACKUP_DIR, exist_ok=True)
    today_tag = datetime.now().strftime("%Y-%m-%d")
    daily_fname = f"Auto_Quotidienne_{today_tag}.db"
    daily_fp = os.path.join(BACKUP_DIR, daily_fname)

    created = False
    if not os.path.isfile(daily_fp) and os.path.isfile(DB_PATH):
        own_conn = conn is None
        src = sqlite3.connect(DB_PATH, timeout=15.0) if own_conn else conn
        dst = sqlite3.connect(daily_fp, timeout=15.0)
        try:
            src.backup(dst)
            dst.commit()
            created = True
        finally:
            dst.close()
            if own_conn:
                src.close()

    # Rotation : supprimer uniquement les fichiers Auto_Quotidienne_*.db plus anciens que keep_days
    cutoff = datetime.now() - timedelta(days=int(keep_days))
    pruned = 0
    for fn in os.listdir(BACKUP_DIR):
        if fn.startswith("Auto_Quotidienne_") and fn.endswith(".db"):
            date_part = fn[len("Auto_Quotidienne_"):-3]
            try:
                dt_f = datetime.strptime(date_part, "%Y-%m-%d")
                if dt_f < cutoff:
                    os.remove(os.path.join(BACKUP_DIR, fn))
                    pruned += 1
            except ValueError:
                pass
    return {"daily_file": daily_fname, "created": created, "pruned": pruned}


USB_MARKER_DIR = "BIOLAB_SAUVEGARDES"


def list_removable_drives():
    """Lecteurs amovibles branchés (clés USB) sous Windows : ['E:\\', ...] ; liste vide ailleurs."""
    if os.name != "nt":
        return []
    try:
        import ctypes
        import string
        k32 = ctypes.windll.kernel32
        bitmask = k32.GetLogicalDrives()
        drives = []
        for i, letter in enumerate(string.ascii_uppercase):
            if bitmask & (1 << i):
                root = f"{letter}:\\"
                if k32.GetDriveTypeW(ctypes.c_wchar_p(root)) == 2:  # DRIVE_REMOVABLE
                    drives.append(root)
        return drives
    except Exception:
        return []


def copy_daily_backups_to_usb(drives=None, keep=14):
    """
    v7.7 : copie la sauvegarde automatique du jour vers chaque clé USB branchée qui contient, à sa racine,
    le dossier « BIOLAB_SAUVEGARDES » (créé une fois par le Directeur : aucune écriture sur une clé inconnue).
    Conserve les `keep` copies les plus récentes sur la clé. Retourne la liste des fichiers copiés.
    """
    drives = list_removable_drives() if drives is None else list(drives)
    copied = []
    if not drives or not os.path.isdir(BACKUP_DIR):
        return copied
    dailies = sorted(fn for fn in os.listdir(BACKUP_DIR) if fn.startswith("Auto_Quotidienne_") and fn.endswith(".db"))
    if not dailies:
        return copied
    latest = dailies[-1]
    src = os.path.join(BACKUP_DIR, latest)
    for root in drives:
        target_dir = os.path.join(root, USB_MARKER_DIR)
        if not os.path.isdir(target_dir):
            continue
        dst = os.path.join(target_dir, latest)
        try:
            if not (os.path.isfile(dst) and os.path.getsize(dst) == os.path.getsize(src)):
                tmp = dst + ".tmp"
                shutil.copy2(src, tmp)
                os.replace(tmp, dst)
                copied.append(dst)
            olds = sorted(fn for fn in os.listdir(target_dir) if fn.startswith("Auto_Quotidienne_") and fn.endswith(".db"))
            for fn in olds[:-int(keep)] if len(olds) > int(keep) else []:
                try:
                    os.remove(os.path.join(target_dir, fn))
                except OSError:
                    pass
        except OSError:
            continue
    return copied


def _xor_sha256_ctr_stream(data: bytes, enc_key: bytes, nonce: bytes) -> bytes:
    """Flux de chiffrement par compteur SHA-256 (stdlib pure, rapide par blocs de 32 octets)."""
    out = bytearray(len(data))
    mv = memoryview(data)
    digest = hashlib.sha256
    block_idx = 0
    pos = 0
    n = len(data)
    while pos < n:
        ks = digest(enc_key + nonce + block_idx.to_bytes(8, "big")).digest()
        chunk = mv[pos:pos + 32]
        clen = len(chunk)
        out[pos:pos + clen] = (int.from_bytes(chunk, "big") ^ int.from_bytes(ks[:clen], "big")).to_bytes(clen, "big")
        pos += clen
        block_idx += 1
    return bytes(out)


def encrypt_backup_bytes(raw_db_bytes: bytes, passphrase: str) -> bytes:
    """Chiffrement authentifié Encrypt-then-MAC (PBKDF2-HMAC-SHA256 200k + SHA256-CTR + HMAC-SHA256)."""
    pwd = str(passphrase or "").strip()
    if len(pwd) < 8:
        raise ValueError("La phrase secrète de chiffrement USB doit comporter au moins 8 caractères.")
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(16)
    key_mat = hashlib.pbkdf2_hmac("sha256", pwd.encode("utf-8"), salt, 200_000, dklen=64)
    enc_key, mac_key = key_mat[:32], key_mat[32:]
    ciphertext = _xor_sha256_ctr_stream(raw_db_bytes, enc_key, nonce)
    header_and_ct = ENC_MAGIC + salt + nonce + ciphertext
    tag = hmac.new(mac_key, header_and_ct, hashlib.sha256).digest()
    return header_and_ct + tag


def decrypt_backup_bytes(encrypted_blob: bytes, passphrase: str) -> bytes:
    """Vérifie le tag HMAC-SHA256 en temps constant avant tout déchiffrement."""
    pwd = str(passphrase or "").strip()
    min_len = len(ENC_MAGIC) + 16 + 16 + 32
    if not isinstance(encrypted_blob, (bytes, bytearray)) or len(encrypted_blob) < min_len:
        raise ValueError("Fichier de sauvegarde chiffrée invalide ou tronqué.")
    if not bytes(encrypted_blob).startswith(ENC_MAGIC):
        raise ValueError("En-tête BIOLAB_ENC_V1 non reconnu.")
    off = len(ENC_MAGIC)
    salt = bytes(encrypted_blob[off:off + 16])
    nonce = bytes(encrypted_blob[off + 16:off + 32])
    tag_given = bytes(encrypted_blob[-32:])
    header_and_ct = bytes(encrypted_blob[:-32])
    ciphertext = bytes(encrypted_blob[off + 32:-32])

    key_mat = hashlib.pbkdf2_hmac("sha256", pwd.encode("utf-8"), salt, 200_000, dklen=64)
    enc_key, mac_key = key_mat[:32], key_mat[32:]
    tag_expected = hmac.new(mac_key, header_and_ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag_given, tag_expected):
        raise ValueError("Phrase secrète incorrecte ou fichier chiffré altéré (HMAC invalide).")
    return _xor_sha256_ctr_stream(ciphertext, enc_key, nonce)


def create_encrypted_backup_snapshot(conn, passphrase: str, label="USB_Chiffree"):
    tmp_fd, tmp_db = tempfile.mkstemp(suffix=".db")
    os.close(tmp_fd)
    try:
        dst = sqlite3.connect(tmp_db)
        try:
            conn.backup(dst)
            dst.commit()
        finally:
            dst.close()
        with open(tmp_db, "rb") as f:
            raw_bytes = f.read()
    finally:
        if os.path.exists(tmp_db):
            os.remove(tmp_db)

    enc_bytes = encrypt_backup_bytes(raw_bytes, passphrase)
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"Sauvegarde_{label}_{stamp}.biolab_enc"
    with open(os.path.join(BACKUP_DIR, fname), "wb") as f:
        f.write(enc_bytes)
    return fname, enc_bytes


def restore_backup_into_live_db(backup_filepath, save_backup_fn, live_conn):
    ver = verify_sqlite_backup_integrity(backup_filepath)
    if not ver.get("ok"):
        raise ValueError(ver.get("error") or "La sauvegarde sélectionnée a échoué au contrôle d'intégrité.")

    safety_fname, _ = save_backup_fn(live_conn, label="secours_avant_restauration")

    src = open_readonly_db(backup_filepath)
    dst = sqlite3.connect(DB_PATH, timeout=20.0)
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()

    return {
        "safety_backup": safety_fname,
        "restored_from": os.path.basename(backup_filepath),
        "verification": ver,
    }


def list_readonly_archives():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    archives = []
    for fn in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if not fn.endswith(".db"):
            continue
        fp = os.path.join(BACKUP_DIR, fn)
        st = os.stat(fp)
        ver = verify_sqlite_backup_integrity(fp)
        archives.append({
            "filename": fn,
            "size_kb": round(st.st_size / 1024, 1),
            "date": datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M"),
            "annee_scolaire": ver.get("annee_scolaire", "—"),
            "nb_eleves": ver.get("nb_eleves", 0),
            "nb_notes": ver.get("nb_notes", 0),
            "integrity_ok": bool(ver.get("ok")),
            "sha256_short": (ver.get("sha256") or "")[:16],
        })
    return archives


def inspect_archive_readonly(filename):
    safe_fn = os.path.basename(filename or "")
    fp = os.path.join(BACKUP_DIR, safe_fn)
    if not safe_fn.endswith(".db") or not os.path.isfile(fp):
        raise ValueError("Archive introuvable.")

    ro = open_readonly_db(fp)
    try:
        params = {r["cle"]: r["valeur"] for r in ro.execute("SELECT cle, valeur FROM parametres").fetchall()}
        classes = [
            dict(r)
            for r in ro.execute(
                """SELECT c.nom, c.cycle, c.serie,
                          (SELECT COUNT(*) FROM eleves el WHERE el.classe_id = c.id) AS nb_eleves,
                          (SELECT COUNT(*) FROM eleves el WHERE el.classe_id = c.id AND el.sexe = 'F') AS filles,
                          (SELECT COUNT(*) FROM eleves el WHERE el.classe_id = c.id AND el.sexe = 'M') AS garcons
                   FROM classes c ORDER BY c.ordre"""
            ).fetchall()
        ]
        eleves = [
            dict(r)
            for r in ro.execute(
                """SELECT e.matricule, e.nom, e.prenom, e.sexe, e.date_naissance, c.nom AS classe_nom, e.statut_actif
                   FROM eleves e JOIN classes c ON c.id = e.classe_id
                   ORDER BY c.ordre, e.nom, e.prenom LIMIT 300"""
            ).fetchall()
        ]
        tot_enc = ro.execute("SELECT COALESCE(SUM(montant), 0) FROM paiements WHERE annule = 0").fetchone()[0]
        tot_dep = ro.execute("SELECT COALESCE(SUM(montant), 0) FROM depenses WHERE annule = 0").fetchone()[0]
        return {
            "ok": True,
            "readonly": True,
            "filename": safe_fn,
            "annee_scolaire": params.get("annee_scolaire", "—"),
            "nom_etablissement": params.get("nom_etablissement", "CEG de Diabo"),
            "classes": classes,
            "eleves": eleves,
            "finances": {"encaisse": tot_enc, "depenses": tot_dep, "solde": tot_enc - tot_dep},
        }
    finally:
        ro.close()
