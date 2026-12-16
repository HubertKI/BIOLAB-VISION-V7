"""
BIOLAB NEBULA 7.0 (v7.4 Hardened) — Routes Modulaires d'Authentification & Assistant de Premier Lancement
Corrige les Points Critiques 2, 5 & 6 :
- Aucun nom de compte ni de professeur n'est listé avant connexion (`/api/auth/public_profiles`).
- Assistant de Premier Lancement (`POST /api/auth/first_run_setup`) imposant un mot de passe Directeur >= 8 caractères.
- Verrouillage 5 minutes après 5 échecs (par IP et par compte) + alerte critique au Directeur.
- Cookie `ceg_session` `HttpOnly; SameSite=Strict` exclusif (zéro `token` renvoyé dans le JSON ni stocké dans `localStorage`).
- Détection des anciens mots de passe faibles (< 8 car.) imposant le changement immédiat à la première connexion.
"""

from datetime import datetime

from core.audit import record_audit_event, record_security_alert
from core.authentication import (
    MIN_PASSWORD_LENGTH,
    build_secure_session_cookie,
    check_login_rate_limit,
    create_user_session,
    hash_password_pbkdf2,
    record_login_attempt,
    revoke_sessions,
    validate_password_strength,
    verify_password_pbkdf2,
)
from core.permissions import is_loopback_ip, is_preview_host


def is_home_station(conn) -> bool:
    row = conn.execute("SELECT valeur FROM parametres WHERE cle = 'home_pack_scope'").fetchone()
    return bool(row and row[0])


def is_setup_required(conn) -> bool:
    if is_home_station(conn):
        return False
    cnt = conn.execute("SELECT COUNT(*) FROM utilisateurs WHERE role = 'DIRECTEUR' AND actif = 1").fetchone()[0]
    return cnt == 0


def _is_local_or_preview(handler) -> bool:
    return is_loopback_ip(handler._client_ip()) or is_preview_host(handler.headers.get("Host") or "")


def handle_public_profiles(handler, conn, params):
    """Renvoie uniquement les métadonnées publiques de l'établissement (aucun identifiant ni nom d'agent !)."""
    setup_req = is_setup_required(conn)
    handler._send_json({
        "ok": True,
        "setup_required": setup_req,
        "home_mode": is_home_station(conn),
        "min_password_length": MIN_PASSWORD_LENGTH,
        "nom_logiciel": params.get("nom_logiciel", "BIOLAB_VISION"),
        "nom_etablissement": params.get("nom_etablissement", "COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO"),
        "annee_scolaire": params.get("annee_scolaire", "2026-2027"),
        "devise_pays": params.get("devise_pays", "La Patrie ou la Mort, Nous Vaincrons"),
        "afficher_aide_connexion": True,  # aide générique sans aucun identifiant
        "roles_disponibles": ["DIRECTEUR", "CENSEUR", "INTENDANT", "PROFESSEUR"],
        "profiles": [],  # Sécurité v7.4 : plus aucune énumération publique des comptes avant authentification
    })


def handle_first_run_setup(handler, conn, body):
    """Assistant de Premier Lancement : crée le compte Directeur initial (uniquement si aucun Directeur n'existe)."""
    client_ip = handler._client_ip()
    if not _is_local_or_preview(handler):
        handler._send_json(
            {"ok": False, "error": "L'initialisation du premier lancement n'est autorisée que localement sur le poste maître (127.0.0.1)."},
            status=403,
        )
        return

    if not is_setup_required(conn):
        handler._send_json({"ok": False, "error": "Cet établissement est déjà initialisé."}, status=400)
        return

    ident = str(body.get("identifiant") or "Directeur").strip() or "Directeur"
    nom_complet = str(body.get("nom_complet") or "Le Directeur").strip() or "Le Directeur"
    nom_etab = str(body.get("nom_etablissement") or "").strip()
    annee_scol = str(body.get("annee_scolaire") or "2026-2027").strip()
    charger_demo = bool(body.get("charger_jeu_essai", False))

    try:
        pwd_clean = validate_password_strength(body.get("password", ""))
    except ValueError as ve:
        handler._send_json({"ok": False, "error": str(ve)}, status=400)
        return

    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.cursor()

    if charger_demo:
        from db_init import _seed_diabo_demo_data, _migrate_v5_biolab_vision
        if cur.execute("SELECT COUNT(*) FROM eleves").fetchone()[0] == 0:
            cur.execute("DELETE FROM config_eval_trimestre")
            cur.execute("DELETE FROM classe_matieres")
            cur.execute("DELETE FROM classes")
            _seed_diabo_demo_data(conn)
            _migrate_v5_biolab_vision(conn)
        # Marquer tout éventuel compte d'essai secondaire en changement de mot de passe obligatoire !
        # v7.4 : aucun code d'essai connu ne reste actif. Les comptes professeurs du jeu d'essai sont créés
        # SANS mot de passe : le Directeur leur attribue un code provisoire (>= 8 car.) depuis « Enseignants ».
        cur.execute("UPDATE utilisateurs SET password_hash = '', must_change_password = 1 WHERE role != 'DIRECTEUR'")

    if nom_etab:
        cur.execute(
            "INSERT INTO parametres (cle, valeur) VALUES ('nom_etablissement', ?) ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
            (nom_etab,),
        )
    if annee_scol:
        cur.execute(
            "INSERT INTO parametres (cle, valeur) VALUES ('annee_scolaire', ?) ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
            (annee_scol,),
        )

    cur.execute("DELETE FROM utilisateurs WHERE role = 'DIRECTEUR'")
    cur.execute(
        """INSERT INTO utilisateurs (identifiant, nom_complet, role, password_hash, enseignant_id, actif, created_at, must_change_password)
           VALUES (?, ?, 'DIRECTEUR', ?, NULL, 1, ?, 0)""",
        (ident, nom_complet, hash_password_pbkdf2(pwd_clean), now_s),
    )
    uid = cur.lastrowid
    tok = create_user_session(conn, uid, client_ip=client_ip)
    record_audit_event(conn, nom_complet, "PREMIER_LANCEMENT", f"Initialisation sécurisée du poste Directeur ({ident})", ip_source=client_ip)
    conn.commit()

    handler._send_json(
        {
            "ok": True,
            "landing_page": "dashboard",
            "user": {
                "id": uid,
                "identifiant": ident,
                "nom_complet": nom_complet,
                "role": "DIRECTEUR",
                "enseignant_id": None,
                "must_change_password": False,
            },
        },
        extra_headers={"Set-Cookie": build_secure_session_cookie(tok)},
    )


def handle_login(handler, conn, body, norm_login_key_fn):
    client_ip = handler._client_ip()
    mode = str(body.get("mode", "standard")).strip()
    ident_raw = str(body.get("identifiant", "")).strip()
    pwd = str(body.get("password", "")).strip()

    allowed, lock_msg = check_login_rate_limit(conn, client_ip, ident_raw or mode)
    if not allowed:
        record_audit_event(conn, ident_raw or "Inconnu", "CONNEXION_BLOQUEE", lock_msg, ip_source=client_ip)
        conn.commit()
        handler._send_json({"ok": False, "locked": True, "error": lock_msg}, status=429)
        return

    cur = conn.cursor()
    cur.execute(
        """SELECT u.*, e.nom_utilisateur AS ens_nom_user, e.nom_complet AS ens_nom_complet
           FROM utilisateurs u
           LEFT JOIN enseignants e ON e.id = u.enseignant_id
           WHERE u.actif = 1"""
    )
    all_users = [dict(r) for r in cur.fetchall()]

    matched_user = None
    is_prof_code_mode = mode in ("code_prof", "prof_code")

    if is_prof_code_mode and not ident_raw:
        prof_matches = [
            cand for cand in all_users
            if cand["role"] == "PROFESSEUR" and verify_password_pbkdf2(pwd, cand["password_hash"])
        ]
        if len(prof_matches) == 1:
            matched_user = prof_matches[0]
        elif len(prof_matches) > 1:
            handler._send_json({"ok": False, "error": "Veuillez préciser également votre identifiant enseignant."}, status=400)
            return
    else:
        key_in = norm_login_key_fn(ident_raw)
        alias_map = {
            "scolarite": "censeur",
            "econome": "intendant",
            "l intendant": "intendant",
            "le censeur": "censeur",
            "le directeur": "directeur",
        }
        key_alt = alias_map.get(key_in, key_in)

        candidates = []
        for cand in all_users:
            if is_prof_code_mode and cand["role"] != "PROFESSEUR":
                continue
            k_id = norm_login_key_fn(cand.get("identifiant"))
            k_nc = norm_login_key_fn(cand.get("nom_complet"))
            k_eu = norm_login_key_fn(cand.get("ens_nom_user"))
            k_ec = norm_login_key_fn(cand.get("ens_nom_complet"))
            tokens_nc = set(k_nc.split()) - {"m", "mme", "mlle", "le", "la", "l"}
            if (
                key_in in (k_id, k_nc, k_eu, k_ec)
                or key_alt in (k_id, k_nc)
                or (key_in and key_in in tokens_nc)
                or (key_alt and key_alt in tokens_nc)
            ):
                candidates.append(cand)

        for cand in candidates:
            if verify_password_pbkdf2(pwd, cand["password_hash"]):
                matched_user = cand
                break

    if not matched_user:
        record_login_attempt(conn, client_ip, ident_raw or mode, success=False)
        still_ok, after_msg = check_login_rate_limit(conn, client_ip, ident_raw or mode)
        if not still_ok:
            record_security_alert(
                conn,
                "ANTI_BRUTEFORCE",
                f"Verrouillage temporaire déclenché après 5 échecs sur « {ident_raw or mode} »",
                ip_source=client_ip,
                utilisateur=ident_raw or mode,
            )
        record_audit_event(conn, ident_raw or "Inconnu", "ECHEC_CONNEXION", f"Tentative rejetée ({mode})", ip_source=client_ip)
        conn.commit()
        err_msg = after_msg if not still_ok else "Identifiant ou mot de passe incorrect."
        handler._send_json({"ok": False, "error": err_msg}, status=429 if not still_ok else 401)
        return

    record_login_attempt(conn, client_ip, ident_raw or matched_user["identifiant"], success=True)

    # Si le mot de passe actuel fait moins de 8 caractères ou est marqué temporaire -> imposer le changement !
    must_change = bool(matched_user.get("must_change_password", 0)) or (len(pwd) < MIN_PASSWORD_LENGTH)
    if must_change and not matched_user.get("must_change_password", 0):
        cur.execute("UPDATE utilisateurs SET must_change_password = 1 WHERE id = ?", (matched_user["id"],))

    role_norm = "CENSEUR" if matched_user["role"] == "SCOLARITE" else matched_user["role"]
    landing_map = {
        "DIRECTEUR": "dashboard",
        "CENSEUR": "eleves",
        "INTENDANT": "caisse",
        "PROFESSEUR": "espace_prof",
    }
    landing_page = landing_map.get(role_norm, "dashboard")

    tok = create_user_session(conn, matched_user["id"], client_ip=client_ip)
    record_audit_event(conn, matched_user["nom_complet"], "CONNEXION", f"Ouverture de session ({role_norm})", ip_source=client_ip)
    conn.commit()

    # Sécurité Point 5 : AUCUN `token` n'est exposé dans la réponse JSON (cookie HttpOnly strict uniquement) !
    handler._send_json(
        {
            "ok": True,
            "landing_page": landing_page,
            "must_change_password": must_change,
            "user": {
                "id": matched_user["id"],
                "identifiant": matched_user["identifiant"],
                "nom_complet": matched_user["nom_complet"],
                "role": role_norm,
                "enseignant_id": matched_user.get("enseignant_id"),
                "must_change_password": must_change,
            },
        },
        extra_headers={"Set-Cookie": build_secure_session_cookie(tok)},
    )


def handle_change_own_password(handler, conn, user, body, current_token: str):
    client_ip = handler._client_ip()
    old_p = str(body.get("ancien_mdp", "")).strip()
    new_p_raw = str(body.get("nouveau_mdp", "")).strip()
    try:
        new_p = validate_password_strength(new_p_raw)
    except ValueError as ve:
        handler._send_json({"ok": False, "error": str(ve)}, status=400)
        return

    cur = conn.cursor()
    row = cur.execute("SELECT password_hash FROM utilisateurs WHERE id = ?", (user["id"],)).fetchone()
    if not row or not verify_password_pbkdf2(old_p, row["password_hash"]):
        handler._send_json({"ok": False, "error": "Votre mot de passe actuel est incorrect."}, status=400)
        return
    if old_p == new_p:
        handler._send_json({"ok": False, "error": "Veuillez choisir un nouveau mot de passe différent de l'ancien."}, status=400)
        return

    cur.execute(
        "UPDATE utilisateurs SET password_hash = ?, must_change_password = 0 WHERE id = ?",
        (hash_password_pbkdf2(new_p), user["id"]),
    )
    # Révoquer toutes les autres sessions éventuelles de cet utilisateur
    if current_token:
        cur.execute("DELETE FROM sessions WHERE user_id = ? AND token != ?", (user["id"], current_token))
    record_audit_event(conn, user["nom_complet"], "CHANGEMENT_MDP_PERSONNEL", "Mot de passe robuste (>= 8 car.) enregistré", ip_source=client_ip)
    conn.commit()
    handler._send_json({"ok": True, "must_change_password": False})


def handle_logout(handler, conn, current_token: str, revoke_all_devices: bool = False):
    client_ip = handler._client_ip()
    user = handler._get_authenticated_user(conn)
    if revoke_all_devices and user:
        revoke_sessions(conn, user_id=user["id"])
        record_audit_event(conn, user["nom_complet"], "DECONNEXION_GLOBALE", "Révocation de toutes les sessions de l'utilisateur", ip_source=client_ip)
        conn.commit()
    elif current_token:
        conn.execute("DELETE FROM sessions WHERE token = ?", (current_token,))
        if user:
            record_audit_event(conn, user["nom_complet"], "DECONNEXION", "Fermeture de session", ip_source=client_ip)
        conn.commit()

    handler._send_json(
        {"ok": True},
        extra_headers={"Set-Cookie": build_secure_session_cookie("")},
    )


def handle_activate_local_account(handler, conn, body, norm_login_key_fn):
    """
    Poste « domicile » d'un enseignant : après import de SON Pack École (qui ne contient aucun hash),
    l'enseignant choisit localement son mot de passe (>= 8 car.). Uniquement en 127.0.0.1 et uniquement
    pour un compte PROFESSEUR encore sans mot de passe.
    """
    client_ip = handler._client_ip()
    if not _is_local_or_preview(handler) or not is_home_station(conn):
        handler._send_json({"ok": False, "error": "Activation locale réservée au poste personnel d'un enseignant (127.0.0.1)."}, status=403)
        return
    ident_raw = str(body.get("identifiant", "")).strip()
    allowed, lock_msg = check_login_rate_limit(conn, client_ip, ident_raw or "activation")
    if not allowed:
        handler._send_json({"ok": False, "locked": True, "error": lock_msg}, status=429)
        return
    try:
        pwd_clean = validate_password_strength(body.get("password", ""))
    except ValueError as ve:
        handler._send_json({"ok": False, "error": str(ve)}, status=400)
        return
    key_in = norm_login_key_fn(ident_raw)
    rows = conn.execute(
        "SELECT id, identifiant, nom_complet, enseignant_id FROM utilisateurs "
        "WHERE role = 'PROFESSEUR' AND actif = 1 AND COALESCE(password_hash, '') = ''"
    ).fetchall()
    target = None
    for r in rows:
        if key_in and key_in in (norm_login_key_fn(r["identifiant"]), norm_login_key_fn(r["nom_complet"])):
            target = r
            break
    if not target:
        record_login_attempt(conn, client_ip, ident_raw or "activation", success=False)
        handler._send_json({"ok": False, "error": "Aucun compte enseignant à activer ne correspond à ce nom."}, status=404)
        return
    conn.execute(
        "UPDATE utilisateurs SET password_hash = ?, must_change_password = 0 WHERE id = ?",
        (hash_password_pbkdf2(pwd_clean), target["id"]),
    )
    tok = create_user_session(conn, target["id"], client_ip=client_ip)
    record_audit_event(conn, target["nom_complet"], "ACTIVATION_COMPTE_LOCAL", "Mot de passe local défini (poste domicile)", ip_source=client_ip)
    conn.commit()
    handler._send_json(
        {
            "ok": True,
            "landing_page": "espace_prof",
            "user": {
                "id": target["id"],
                "identifiant": target["identifiant"],
                "nom_complet": target["nom_complet"],
                "role": "PROFESSEUR",
                "enseignant_id": target["enseignant_id"],
                "must_change_password": False,
            },
        },
        extra_headers={"Set-Cookie": build_secure_session_cookie(tok)},
    )
