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
import time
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


BACKUP_PASSPHRASE_PARAM_KEY = "backup_passphrase"
BACKUP_ENCRYPTION_ACTIVE_PARAM_KEY = "backup_chiffrement_actif"
_NO_PASSPHRASE_OVERRIDE = object()


def get_backup_passphrase(conn) -> str:
    """Phrase secrète mémorisée, que le chiffrement automatique soit actuellement actif ou non.
    Sert à DÉCHIFFRER toute sauvegarde existante (vérification, consultation, restauration) : une
    sauvegarde chiffrée doit rester lisible même après une désactivation du chiffrement automatique."""
    row = conn.execute("SELECT valeur FROM parametres WHERE cle = ?", (BACKUP_PASSPHRASE_PARAM_KEY,)).fetchone()
    return str(row[0]) if row and row[0] else ""


def is_backup_encryption_active(conn) -> bool:
    """True si le Directeur a activé le chiffrement automatique des PROCHAINES sauvegardes."""
    row = conn.execute("SELECT valeur FROM parametres WHERE cle = ?", (BACKUP_ENCRYPTION_ACTIVE_PARAM_KEY,)).fetchone()
    return bool(row and str(row[0]) == "1")


def get_active_backup_passphrase(conn) -> str:
    """Phrase à utiliser pour CHIFFRER une nouvelle sauvegarde : uniquement si le chiffrement est actif.
    Ne jamais utiliser cette fonction pour déchiffrer un fichier existant : utiliser `get_backup_passphrase`."""
    return get_backup_passphrase(conn) if is_backup_encryption_active(conn) else ""


def _current_active_backup_passphrase() -> str:
    """Variante sans connexion fournie, pour les tâches automatiques (sauvegarde nocturne, copie USB)."""
    if not os.path.isfile(DB_PATH):
        return ""
    tmp_conn = sqlite3.connect(DB_PATH, timeout=5.0)
    try:
        return get_active_backup_passphrase(tmp_conn)
    finally:
        tmp_conn.close()


def set_backup_passphrase(conn, passphrase: str):
    """Définit ou remplace la phrase secrète et active immédiatement le chiffrement automatique des
    prochaines sauvegardes. Les sauvegardes déjà créées (en clair ou chiffrées avec une ancienne phrase)
    ne sont jamais retouchées."""
    pwd = str(passphrase or "").strip()
    if len(pwd) < 8:
        raise ValueError("La phrase secrète du chiffrement automatique doit comporter au moins 8 caractères.")
    conn.execute(
        "INSERT INTO parametres (cle, valeur) VALUES (?, ?) ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
        (BACKUP_PASSPHRASE_PARAM_KEY, pwd),
    )
    conn.execute(
        "INSERT INTO parametres (cle, valeur) VALUES (?, '1') ON CONFLICT(cle) DO UPDATE SET valeur = '1'",
        (BACKUP_ENCRYPTION_ACTIVE_PARAM_KEY,),
    )


def clear_backup_passphrase(conn):
    """Désactive le chiffrement des PROCHAINES sauvegardes (qui redeviennent en clair). La phrase reste
    mémorisée : les sauvegardes déjà chiffrées restent intégralement consultables et restaurables sans
    ressaisie. Pour l'oublier définitivement (et rendre les anciennes sauvegardes chiffrées illisibles
    pour toujours), il faudrait une action distincte, volontairement non proposée dans l'écran courant."""
    conn.execute(
        "INSERT INTO parametres (cle, valeur) VALUES (?, '0') ON CONFLICT(cle) DO UPDATE SET valeur = '0'",
        (BACKUP_ENCRYPTION_ACTIVE_PARAM_KEY,),
    )


def get_latest_backup_info():
    """
    Informations sur la sauvegarde locale la plus récente (plate ou chiffrée), ou None si aucune.
    Sert au bandeau « dernière sauvegarde il y a N jours » du tableau de bord et des Paramètres.
    """
    if not os.path.isdir(BACKUP_DIR):
        return None
    bfiles = [f for f in os.listdir(BACKUP_DIR) if f.endswith((".db", ".biolab_enc"))]
    if not bfiles:
        return None
    paths = [os.path.join(BACKUP_DIR, f) for f in bfiles]
    latest_fp = max(paths, key=os.path.getmtime)
    mtime = os.path.getmtime(latest_fp)
    age_seconds = max(0.0, time.time() - mtime)
    return {
        "filename": os.path.basename(latest_fp),
        "modified_at": datetime.fromtimestamp(mtime).strftime("%d/%m/%Y %H:%M"),
        "jours": int(age_seconds // 86400),
    }


def ensure_daily_automatic_backup(conn=None, keep_days=14):
    """
    Crée automatiquement une sauvegarde quotidienne atomique via sqlite3.backup()
    (Auto_Quotidienne_YYYY-MM-DD.db, ou .biolab_enc si une phrase de chiffrement automatique
    est configurée par le Directeur) et conserve les `keep_days` derniers jours.
    """
    os.makedirs(BACKUP_DIR, exist_ok=True)
    today_tag = datetime.now().strftime("%Y-%m-%d")
    passphrase = get_active_backup_passphrase(conn) if conn is not None else _current_active_backup_passphrase()
    ext = ".biolab_enc" if passphrase else ".db"
    daily_fname = f"Auto_Quotidienne_{today_tag}{ext}"
    daily_fp = os.path.join(BACKUP_DIR, daily_fname)

    created = False
    if not os.path.isfile(daily_fp) and os.path.isfile(DB_PATH):
        own_conn = conn is None
        src = sqlite3.connect(DB_PATH, timeout=15.0) if own_conn else conn
        tmp_fd, tmp_db = tempfile.mkstemp(suffix=".db", dir=BACKUP_DIR)
        os.close(tmp_fd)
        try:
            dst = sqlite3.connect(tmp_db, timeout=15.0)
            try:
                src.backup(dst)
                dst.commit()
            finally:
                dst.close()
            if passphrase:
                with open(tmp_db, "rb") as f:
                    raw_bytes = f.read()
                enc_bytes = encrypt_backup_bytes(raw_bytes, passphrase)
                with open(daily_fp, "wb") as f:
                    f.write(enc_bytes)
            else:
                shutil.move(tmp_db, daily_fp)
            created = True
        finally:
            if os.path.exists(tmp_db):
                os.remove(tmp_db)
            if own_conn:
                src.close()

    # Rotation : supprimer uniquement les fichiers Auto_Quotidienne_* (clairs ou chiffrés) plus anciens que keep_days
    cutoff = datetime.now() - timedelta(days=int(keep_days))
    pruned = 0
    for fn in os.listdir(BACKUP_DIR):
        if not fn.startswith("Auto_Quotidienne_"):
            continue
        for suffix in (".db", ".biolab_enc"):
            if fn.endswith(suffix):
                date_part = fn[len("Auto_Quotidienne_"):-len(suffix)]
                try:
                    dt_f = datetime.strptime(date_part, "%Y-%m-%d")
                    if dt_f < cutoff:
                        os.remove(os.path.join(BACKUP_DIR, fn))
                        pruned += 1
                except ValueError:
                    pass
                break
    return {"daily_file": daily_fname, "created": created, "pruned": pruned, "encrypted": bool(passphrase)}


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
    # Copie telle quelle, qu'elle soit en clair (.db) ou déjà chiffrée (.biolab_enc) : aucun second
    # chiffrement n'est nécessaire ici, la clé USB hérite directement du format de la sauvegarde locale.
    dailies = sorted(fn for fn in os.listdir(BACKUP_DIR) if fn.startswith("Auto_Quotidienne_") and fn.endswith((".db", ".biolab_enc")))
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
            olds = sorted(fn for fn in os.listdir(target_dir) if fn.startswith("Auto_Quotidienne_") and fn.endswith((".db", ".biolab_enc")))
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


def verify_backup_file(filepath, passphrase=""):
    """Variante de `verify_sqlite_backup_integrity` consciente du chiffrement : si le fichier se termine
    par `.biolab_enc`, il est d'abord déchiffré dans un fichier temporaire (jamais écrit en clair dans
    data/backups/) avant le contrôle habituel. Retourne le même format, avec en plus `"encrypted"`."""
    if not str(filepath).endswith(".biolab_enc"):
        res = verify_sqlite_backup_integrity(filepath)
        res["encrypted"] = False
        return res
    if not passphrase:
        return {"ok": False, "error": "Cette sauvegarde est chiffrée, mais aucune phrase de chiffrement automatique n'est configurée dans Paramètres > Sauvegardes.", "encrypted": True}
    try:
        with open(filepath, "rb") as f:
            blob = f.read()
        raw = decrypt_backup_bytes(blob, passphrase)
    except Exception as exc:
        return {"ok": False, "error": f"Impossible de déchiffrer cette sauvegarde : {exc}", "encrypted": True}
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".db")
    os.close(tmp_fd)
    try:
        with open(tmp_path, "wb") as f:
            f.write(raw)
        res = verify_sqlite_backup_integrity(tmp_path)
        res["encrypted"] = True
        return res
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def restore_backup_into_live_db(backup_filepath, save_backup_fn, live_conn, passphrase=""):
    ver = verify_backup_file(backup_filepath, passphrase=passphrase)
    if not ver.get("ok"):
        raise ValueError(ver.get("error") or "La sauvegarde sélectionnée a échoué au contrôle d'intégrité.")

    safety_fname, _ = save_backup_fn(live_conn, label="secours_avant_restauration")

    restore_source_path = backup_filepath
    tmp_decrypted = None
    if str(backup_filepath).endswith(".biolab_enc"):
        with open(backup_filepath, "rb") as f:
            raw = decrypt_backup_bytes(f.read(), passphrase)
        tmp_fd, tmp_decrypted = tempfile.mkstemp(suffix=".db")
        os.close(tmp_fd)
        with open(tmp_decrypted, "wb") as f:
            f.write(raw)
        restore_source_path = tmp_decrypted

    try:
        src = open_readonly_db(restore_source_path)
        dst = sqlite3.connect(DB_PATH, timeout=20.0)
        try:
            src.backup(dst)
            dst.commit()
        finally:
            dst.close()
            src.close()
    finally:
        if tmp_decrypted and os.path.exists(tmp_decrypted):
            os.remove(tmp_decrypted)

    return {
        "safety_backup": safety_fname,
        "restored_from": os.path.basename(backup_filepath),
        "verification": ver,
    }


def list_readonly_archives(passphrase=""):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    archives = []
    for fn in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if not fn.endswith((".db", ".biolab_enc")):
            continue
        fp = os.path.join(BACKUP_DIR, fn)
        st = os.stat(fp)
        ver = verify_backup_file(fp, passphrase=passphrase)
        archives.append({
            "filename": fn,
            "size_kb": round(st.st_size / 1024, 1),
            "date": datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M"),
            "annee_scolaire": ver.get("annee_scolaire", "—"),
            "nb_eleves": ver.get("nb_eleves", 0),
            "nb_notes": ver.get("nb_notes", 0),
            "integrity_ok": bool(ver.get("ok")),
            "sha256_short": (ver.get("sha256") or "")[:16],
            "encrypted": fn.endswith(".biolab_enc"),
        })
    return archives


def inspect_archive_readonly(filename, passphrase=""):
    safe_fn = os.path.basename(filename or "")
    fp = os.path.join(BACKUP_DIR, safe_fn)
    if not safe_fn.endswith((".db", ".biolab_enc")) or not os.path.isfile(fp):
        raise ValueError("Archive introuvable.")

    tmp_decrypted = None
    if safe_fn.endswith(".biolab_enc"):
        if not passphrase:
            raise ValueError("Cette archive est chiffrée, mais aucune phrase de chiffrement automatique n'est configurée.")
        with open(fp, "rb") as f:
            raw = decrypt_backup_bytes(f.read(), passphrase)
        tmp_fd, tmp_decrypted = tempfile.mkstemp(suffix=".db")
        os.close(tmp_fd)
        with open(tmp_decrypted, "wb") as f:
            f.write(raw)
        fp = tmp_decrypted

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
        if tmp_decrypted and os.path.exists(tmp_decrypted):
            os.remove(tmp_decrypted)
