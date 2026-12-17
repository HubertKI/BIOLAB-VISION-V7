"""
BIOLAB NEBULA 7.0 (v7.4 Hardened) — Cryptographie de Synchronisation `.biolab` par Établissement
Corrige le Point Critique 1 :
- Zéro clé HMAC en dur : secret maître aléatoire 256 bits (`sync_master_secret`) généré à l'installation.
- Clé personnelle dérivée par enseignant : K_ens = HMAC(master, "ENS:" + matricule).
  Le Pack École remis à un professeur ne contient QUE sa propre clé : il ne peut signer
  que des notes à son nom, sur ses propres classes/matières (contrôle côté poste central).
- Les travaux du Directeur / Censeur / Intendant sont signés avec la portée `CENTRAL`
  (dérivée du secret maître, jamais distribuée).
- Aucun `password_hash` ni secret n'est exporté dans un paquet.
"""

import hashlib
import hmac
import json
import secrets

PRIVATE_PARAM_KEYS = frozenset({
    "sync_master_secret",
    "home_pack_signing_token",
    "home_pack_scope",
    "home_pack_matricule",
    "backup_passphrase",
    "backup_chiffrement_actif",
})

# Paramètres de sécurité qui ne doivent jamais être imposés par un fichier importé
NON_IMPORTABLE_PARAM_KEYS = PRIVATE_PARAM_KEYS | frozenset({
    "reseau_local_autorise",
    "afficher_aide_connexion",
})

SIGNATURE_EXCLUDED_FIELDS = ("signature_hmac",)


def strip_private_params(params_dict: dict) -> dict:
    return {k: v for k, v in (params_dict or {}).items() if k not in PRIVATE_PARAM_KEYS}


def _get_param(conn, key):
    row = conn.execute("SELECT valeur FROM parametres WHERE cle = ?", (key,)).fetchone()
    return str(row[0]) if row and row[0] is not None else ""


def get_or_create_master_sync_secret(conn) -> str:
    cur_val = _get_param(conn, "sync_master_secret")
    if len(cur_val) >= 64:
        return cur_val
    new_sec = secrets.token_hex(32)
    conn.execute(
        "INSERT INTO parametres (cle, valeur) VALUES ('sync_master_secret', ?) "
        "ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
        (new_sec,),
    )
    return new_sec


def is_central_station(conn) -> bool:
    """Poste central = possède un compte Directeur actif et n'est pas un poste « domicile » d'enseignant."""
    if _get_param(conn, "home_pack_scope"):
        return False
    n = conn.execute("SELECT COUNT(*) FROM utilisateurs WHERE role = 'DIRECTEUR' AND actif = 1").fetchone()[0]
    return n > 0


def derive_scoped_key(master_hex: str, scope: str) -> bytes:
    return hmac.new(bytes.fromhex(master_hex), scope.encode("utf-8"), hashlib.sha256).digest()


def teacher_scope(matricule: str) -> str:
    return f"ENS:{str(matricule or '').strip()}"


def central_scope(annee: str) -> str:
    return f"CENTRAL:{annee}"


def _canonical_pack_bytes(payload_dict: dict) -> bytes:
    core = {k: v for k, v in payload_dict.items() if k not in SIGNATURE_EXCLUDED_FIELDS}
    return json.dumps(core, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _hmac_hex(key: bytes, payload_dict: dict) -> str:
    return hmac.new(key, _canonical_pack_bytes(payload_dict), hashlib.sha256).hexdigest()


def sign_biolab_pack_secure(conn, payload_dict: dict, target_matricule: str = "") -> dict:
    """
    - PACK_ECOLE_REFERENCE (poste central) : si `target_matricule` est fourni, le pack embarque la clé
      personnelle de CE professeur uniquement (`home_pack_token`) ; sinon pack en lecture seule (aucune clé).
    - PACK_TRAVAIL_DOMICILE depuis un poste « domicile » : signé avec la clé personnelle importée.
    - PACK_TRAVAIL_DOMICILE depuis le poste central : signé avec la portée CENTRAL (secret maître).
    """
    annee = str(payload_dict.get("annee_scolaire") or "")
    pack_type = payload_dict.get("pack_type", "")
    out = {k: v for k, v in payload_dict.items() if k not in ("signature_hmac", "home_pack_token", "key_scope")}

    home_tok = _get_param(conn, "home_pack_signing_token")
    home_scope = _get_param(conn, "home_pack_scope")

    if pack_type == "PACK_ECOLE_REFERENCE":
        master_hex = get_or_create_master_sync_secret(conn)
        if target_matricule:
            scope = teacher_scope(target_matricule)
            out["key_scope"] = scope
            out["home_pack_token"] = derive_scoped_key(master_hex, scope).hex()
            out["target_matricule"] = str(target_matricule)
            sign_key = derive_scoped_key(master_hex, scope)
        else:
            scope = f"REF:{annee}"
            out["key_scope"] = scope
            sign_key = derive_scoped_key(master_hex, scope)
        out["signature_hmac"] = _hmac_hex(sign_key, out)
        return out

    if home_tok and home_scope and not is_central_station(conn):
        if out.get("author_role") != "PROFESSEUR":
            raise ValueError("Un poste « domicile » ne peut exporter que le travail d'un professeur.")
        out["key_scope"] = home_scope
        out["signature_hmac"] = _hmac_hex(bytes.fromhex(home_tok), out)
        return out

    master_hex = get_or_create_master_sync_secret(conn)
    scope = central_scope(annee)
    out["key_scope"] = scope
    out["signature_hmac"] = _hmac_hex(derive_scoped_key(master_hex, scope), out)
    return out


def verify_biolab_pack_secure(conn, payload_dict: dict) -> bool:
    """
    Vérification en temps constant. Règles anti-élévation de privilège :
    - portée `ENS:<matricule>` => author_role PROFESSEUR et prof_matricule identique obligatoires ;
    - portée `REF:*` => uniquement un Pack École de référence (lecture seule) ;
    - un Pack École auto-cohérent (clé embarquée) n'est accepté QUE sur un poste non central
      (PC personnel d'un enseignant, accès limité à 127.0.0.1 par la garde centrale).
    """
    if not isinstance(payload_dict, dict):
        return False
    raw_sig = payload_dict.get("signature_hmac")
    scope = str(payload_dict.get("key_scope") or "")
    if not isinstance(raw_sig, str) or len(raw_sig) != 64 or not scope:
        return False
    pack_type = payload_dict.get("pack_type", "")
    author_role = str(payload_dict.get("author_role") or "")

    if scope.startswith("ENS:"):
        if pack_type == "PACK_TRAVAIL_DOMICILE":
            if author_role != "PROFESSEUR":
                return False
            if str(payload_dict.get("prof_matricule") or "") != scope[4:]:
                return False
        elif pack_type != "PACK_ECOLE_REFERENCE":
            return False
    elif scope.startswith("REF:"):
        if pack_type != "PACK_ECOLE_REFERENCE":
            return False
    elif not scope.startswith("CENTRAL:"):
        return False

    given = raw_sig.encode("ascii", errors="replace")
    central = is_central_station(conn)

    if central:
        # Un Pack École embarque la clé ENS de son destinataire : sur le poste central, une portée ENS
        # n'est donc JAMAIS acceptée pour autre chose qu'un travail de professeur (anti-falsification du référentiel).
        if scope.startswith("ENS:") and pack_type != "PACK_TRAVAIL_DOMICILE":
            return False
        master_hex = get_or_create_master_sync_secret(conn)
        expected = _hmac_hex(derive_scoped_key(master_hex, scope), payload_dict).encode("ascii")
        return hmac.compare_digest(given, expected)

    # Poste « domicile » (non central)
    home_tok = _get_param(conn, "home_pack_signing_token")
    home_scope = _get_param(conn, "home_pack_scope")
    if home_tok and scope == home_scope:
        expected = _hmac_hex(bytes.fromhex(home_tok), payload_dict).encode("ascii")
        if hmac.compare_digest(given, expected):
            return True

    if pack_type == "PACK_ECOLE_REFERENCE":
        tok_hex = str(payload_dict.get("home_pack_token") or "")
        if scope.startswith("ENS:") and len(tok_hex) == 64:
            try:
                expected = _hmac_hex(bytes.fromhex(tok_hex), payload_dict).encode("ascii")
            except ValueError:
                return False
            if home_scope and home_scope != scope:
                return False  # Ce PC est déjà lié à un autre enseignant
            return hmac.compare_digest(given, expected)
    return False
