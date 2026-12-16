"""
BIOLAB NEBULA 7.0 (v7.4 Hardened) — Core Authentication, Rate-Limiting & Session Lifecycle
Unifié sur le cookie unique HttpOnly/SameSite=Strict `ceg_session`, politique >= 8 caractères,
verrouillage 5 minutes après 5 échecs (par IP et par compte) et expiration glissante d'inactivité.
"""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

COOKIE_NAME = "ceg_session"
MIN_PASSWORD_LENGTH = 8
SESSION_IDLE_MINUTES = 120   # Expiration après 2h d'inactivité
SESSION_MAX_HOURS = 12       # Durée absolue maximale d'une session
MAX_LOGIN_FAILURES_ACCOUNT = 5
MAX_LOGIN_FAILURES_IP = 10
LOCKOUT_MINUTES = 5
FAILURE_WINDOW_MINUTES = 15  # les échecs plus anciens que 15 min ne comptent plus


def hash_password_pbkdf2(plain_password, salt_hex=None):
    salt_s = salt_hex or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", str(plain_password).encode("utf-8"), salt_s.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt_s}${dk.hex()}"


def verify_password_pbkdf2(plain_password, stored_hash):
    if not stored_hash or "$" not in str(stored_hash):
        return False
    parts = str(stored_hash).split("$")
    if len(parts) != 3 or parts[0] != "pbkdf2_sha256":
        return False
    expected = hash_password_pbkdf2(plain_password, salt_hex=parts[1])
    return hmac.compare_digest(expected.encode("ascii"), str(stored_hash).encode("ascii"))


def validate_password_strength(password: str):
    pwd = str(password or "").strip()
    if len(pwd) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Pour votre sécurité, le mot de passe ou code doit contenir au moins {MIN_PASSWORD_LENGTH} caractères.")
    weak_exact = {"12345678", "00000000", "motdepasse", "password", "admin123", "directeur"}
    if pwd.lower() in weak_exact:
        raise ValueError("Ce mot de passe est trop courant. Choisissez une phrase ou combinaison personnelle.")
    return pwd


def build_secure_session_cookie(token, max_age_seconds=None, is_https=False):
    sec_flag = "; Secure" if is_https else ""
    if not token:
        return f"{COOKIE_NAME}=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict{sec_flag}"
    age = int(max_age_seconds if max_age_seconds is not None else SESSION_MAX_HOURS * 3600)
    return f"{COOKIE_NAME}={token}; Path=/; Max-Age={age}; HttpOnly; SameSite=Strict{sec_flag}"


def _ensure_auth_tables(conn):
    conn.execute(
        """CREATE TABLE IF NOT EXISTS auth_tentatives (
            cle TEXT PRIMARY KEY,
            echecs INTEGER NOT NULL DEFAULT 0,
            bloque_jusqu_a TEXT DEFAULT '',
            derniere_ip TEXT DEFAULT '',
            updated_at TEXT NOT NULL
        )"""
    )


def check_login_rate_limit(conn, client_ip: str, identifiant: str):
    """Vérifie si l'IP ou le couple (IP, compte) est temporairement verrouillé suite à >= 5 échecs."""
    _ensure_auth_tables(conn)
    now_dt = datetime.now()
    now_s = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    ip_key = f"IP:{client_ip or 'local'}"
    acct_key = f"ACCT:{client_ip or 'local'}:{(identifiant or '').strip().lower()[:64]}"

    for key in (acct_key, ip_key):
        row = conn.execute("SELECT echecs, bloque_jusqu_a FROM auth_tentatives WHERE cle = ?", (key,)).fetchone()
        if row and row["bloque_jusqu_a"] and row["bloque_jusqu_a"] > now_s:
            try:
                until_dt = datetime.strptime(row["bloque_jusqu_a"], "%Y-%m-%d %H:%M:%S")
                rem_sec = max(1, int((until_dt - now_dt).total_seconds()))
                rem_min = max(1, (rem_sec + 59) // 60)
            except Exception:
                rem_min = LOCKOUT_MINUTES
            return False, f"Trop de tentatives infructueuses. Réessayez dans {rem_min} minute(s)."
    return True, ""


def record_login_attempt(conn, client_ip: str, identifiant: str, success: bool):
    _ensure_auth_tables(conn)
    now_dt = datetime.now()
    now_s = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    ip_key = f"IP:{client_ip or 'local'}"
    acct_key = f"ACCT:{client_ip or 'local'}:{(identifiant or '').strip().lower()[:64]}"

    if success:
        conn.execute("DELETE FROM auth_tentatives WHERE cle = ?", (acct_key,))
        conn.commit()
        return

    for key, max_fail in ((acct_key, MAX_LOGIN_FAILURES_ACCOUNT), (ip_key, MAX_LOGIN_FAILURES_IP)):
        row = conn.execute("SELECT echecs, bloque_jusqu_a, updated_at FROM auth_tentatives WHERE cle = ?", (key,)).fetchone()
        prev = 0
        stale_s = (now_dt - timedelta(minutes=FAILURE_WINDOW_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
        if row:
            # Si un ancien verrouillage est expiré, ou si les échecs sont anciens (fenêtre glissante), repartir à zéro
            if row["bloque_jusqu_a"] and row["bloque_jusqu_a"] <= now_s:
                prev = 0
            elif not row["bloque_jusqu_a"] and (row["updated_at"] or "") < stale_s:
                prev = 0
            else:
                prev = int(row["echecs"] or 0)
        echecs = prev + 1
        bloque = ""
        if echecs >= max_fail:
            bloque = (now_dt + timedelta(minutes=LOCKOUT_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """INSERT INTO auth_tentatives (cle, echecs, bloque_jusqu_a, derniere_ip, updated_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(cle) DO UPDATE SET
                 echecs = excluded.echecs,
                 bloque_jusqu_a = excluded.bloque_jusqu_a,
                 derniere_ip = excluded.derniere_ip,
                 updated_at = excluded.updated_at""",
            (key, echecs, bloque, str(client_ip or ""), now_s),
        )
    conn.commit()


def create_user_session(conn, user_id: int, client_ip: str = ""):
    tok = secrets.token_hex(32)
    now_dt = datetime.now()
    now_s = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    exp_s = (now_dt + timedelta(minutes=SESSION_IDLE_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(sessions)").fetchall()}
    if "last_activity" in cols and "client_ip" in cols:
        conn.execute(
            "INSERT INTO sessions (token, user_id, created_at, expires_at, last_activity, client_ip) VALUES (?, ?, ?, ?, ?, ?)",
            (tok, int(user_id), now_s, exp_s, now_s, str(client_ip or "")),
        )
    else:
        conn.execute(
            "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (tok, int(user_id), now_s, exp_s),
        )
    return tok


def validate_and_touch_session(conn, token: str):
    """Vérifie la session et prolonge l'expiration glissante d'inactivité (plafonnée à SESSION_MAX_HOURS)."""
    if not token:
        return None
    now_dt = datetime.now()
    now_s = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    row = conn.execute(
        """SELECT u.id, u.identifiant, u.nom_complet, u.role, u.enseignant_id,
                  COALESCE(u.must_change_password, 0) AS must_change_password,
                  s.created_at, s.expires_at
           FROM sessions s
           JOIN utilisateurs u ON u.id = s.user_id
           WHERE s.token = ? AND s.expires_at > ? AND u.actif = 1""",
        (token, now_s),
    ).fetchone()
    if not row:
        return None

    # Plafond absolu depuis created_at
    try:
        created_dt = datetime.strptime(row["created_at"], "%Y-%m-%d %H:%M:%S")
        abs_limit = created_dt + timedelta(hours=SESSION_MAX_HOURS)
        if now_dt >= abs_limit:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            conn.commit()
            return None
        new_exp_dt = min(abs_limit, now_dt + timedelta(minutes=SESSION_IDLE_MINUTES))
        new_exp_s = new_exp_dt.strftime("%Y-%m-%d %H:%M:%S")
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(sessions)").fetchall()}
        if "last_activity" in cols:
            conn.execute("UPDATE sessions SET expires_at = ?, last_activity = ? WHERE token = ?", (new_exp_s, now_s, token))
        else:
            conn.execute("UPDATE sessions SET expires_at = ? WHERE token = ?", (new_exp_s, token))
        conn.commit()
    except Exception:
        pass

    d = dict(row)
    if d["role"] == "SCOLARITE":
        d["role"] = "CENSEUR"
    return d


def list_active_sessions(conn, current_token=""):
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now_s,))
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(sessions)").fetchall()}
    ip_expr = "COALESCE(s.client_ip, '')" if "client_ip" in cols else "''"
    rows = conn.execute(
        f"""SELECT s.token, s.created_at, s.expires_at, {ip_expr} AS client_ip,
                   u.id AS user_id, u.identifiant, u.nom_complet, u.role
            FROM sessions s
            JOIN utilisateurs u ON u.id = s.user_id
            WHERE s.expires_at > ?
            ORDER BY s.created_at DESC""",
        (now_s,),
    ).fetchall()
    out = []
    for r in rows:
        tok = r["token"]
        out.append({
            "session_id": tok[:12],
            "user_id": r["user_id"],
            "identifiant": r["identifiant"],
            "nom_complet": r["nom_complet"],
            "role": r["role"],
            "client_ip": r["client_ip"],
            "created_at": r["created_at"],
            "expires_at": r["expires_at"],
            "is_current": bool(current_token and hmac.compare_digest(tok, current_token)),
        })
    return out


def revoke_sessions(conn, session_id_prefix="", revoke_others_only=False, current_token="", user_id=None):
    cur = conn.cursor()
    if user_id is not None:
        cur.execute("DELETE FROM sessions WHERE user_id = ?", (int(user_id),))
        return cur.rowcount
    if revoke_others_only and current_token:
        cur.execute("DELETE FROM sessions WHERE token != ?", (current_token,))
        return cur.rowcount
    if session_id_prefix:
        cur.execute("DELETE FROM sessions WHERE SUBSTR(token, 1, 12) = ?", (session_id_prefix[:12],))
        return cur.rowcount
    return 0
