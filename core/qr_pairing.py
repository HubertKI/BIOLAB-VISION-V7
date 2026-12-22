"""
BIOLAB NEBULA 7.12 — Appairage sécurisé par QR code (connexion rapide depuis un téléphone).

Un agent déjà connecté sur le poste central génère un jeton à usage unique, affiché sous forme
de QR code. Le téléphone scanne ce QR avec son appareil photo natif (pas de caméra intégrée au
site BIOLAB_VISION lui-même : les navigateurs mobiles bloquent l'accès caméra hors HTTPS, qui
n'est pas disponible de façon fiable sur un poste Windows 100% hors ligne sans dépendance
supplémentaire). Le QR encode directement l'adresse réseau du poste central avec le jeton en
paramètre ; en l'ouvrant, le téléphone obtient sa propre session (révocable séparément depuis
Paramètres › Sécurité), sans ressaisir l'identifiant ni le mot de passe sur un petit clavier.
"""
import secrets
from datetime import datetime, timedelta

TOKEN_VALIDITY_SECONDS = 180  # 3 minutes : assez pour scanner et charger la page, trop court pour être rejoué

MIGRATION_7120 = {
    "version": "7.12.0",
    "description": "Appairage sécurisé par QR code : jetons à usage unique pour connecter un téléphone sans ressaisir le mot de passe",
    "up_sql": """
        CREATE TABLE IF NOT EXISTS qr_pairings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            used INTEGER NOT NULL DEFAULT 0,
            used_at TEXT DEFAULT '',
            used_ip TEXT DEFAULT '',
            FOREIGN KEY(user_id) REFERENCES utilisateurs(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_qr_pairings_token ON qr_pairings(token);
    """,
    "rollback_sql": """
        DROP TABLE IF EXISTS qr_pairings;
    """,
}


def generer_token(conn, user_id):
    """Un seul QR actif à la fois par compte : tout jeton non utilisé est invalidé avant d'en créer un nouveau."""
    now_dt = datetime.now()
    now_s = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("UPDATE qr_pairings SET used = 1 WHERE user_id = ? AND used = 0", (int(user_id),))
    token = secrets.token_urlsafe(32)
    expires_s = (now_dt + timedelta(seconds=TOKEN_VALIDITY_SECONDS)).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO qr_pairings (token, user_id, created_at, expires_at, used) VALUES (?, ?, ?, ?, 0)",
        (token, int(user_id), now_s, expires_s),
    )
    return token, TOKEN_VALIDITY_SECONDS


def etat_token(conn, token, requesting_user_id):
    row = conn.execute("SELECT user_id, used, expires_at FROM qr_pairings WHERE token = ?", (token,)).fetchone()
    if not row or int(row["user_id"]) != int(requesting_user_id):
        return {"existe": False, "utilise": False, "expire": True}
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return {"existe": True, "utilise": bool(row["used"]), "expire": row["expires_at"] < now_s}


def valider_token(conn, token, client_ip):
    """Retourne (user_id, erreur) : si erreur n'est pas vide, le jeton est refusé et n'est pas consommé une seconde fois."""
    row = conn.execute("SELECT id, user_id, used, expires_at FROM qr_pairings WHERE token = ?", (token,)).fetchone()
    if not row:
        return None, "QR invalide ou déjà utilisé."
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if row["used"]:
        return None, "QR invalide ou déjà utilisé."
    if row["expires_at"] < now_s:
        return None, "QR expiré. Générez un nouveau QR sur le poste central."
    conn.execute(
        "UPDATE qr_pairings SET used = 1, used_at = ?, used_ip = ? WHERE id = ?",
        (now_s, str(client_ip or ""), row["id"]),
    )
    return row["user_id"], ""
