# -*- coding: utf-8 -*-
"""
BIOLAB_VISION v7.8 — Messages d'erreur 100 % en français.

Les messages écrits par le logiciel sont déjà en français. Ce module traduit les messages techniques
produits par Python ou SQLite (en anglais) avant qu'ils n'atteignent l'écran de l'utilisateur.
Le détail technique d'origine reste consigné dans la console / le journal du serveur.
"""
import json
import re
import sqlite3

GENERIQUE = ("Une erreur inattendue s'est produite. L'opération n'a pas été enregistrée. "
             "Réessayez ; si le problème continue, redémarrez le logiciel.")

# (motif anglais, traduction française ; {0}, {1}… = groupes capturés)
_MOTIFS = [
    (r"^invalid literal for int\(\) with base 10: '?(.*?)'?$", "Nombre entier attendu : « {0} » n'est pas valide."),
    (r"^could not convert string to float: '?(.*?)'?$", "Nombre attendu : « {0} » n'est pas valide."),
    (r"^time data '?(.*?)'? does not match format", "Date non valide : « {0} »."),
    (r"^day is out of range for month", "Date non valide : ce jour n'existe pas dans ce mois."),
    (r"^month must be in 1\.\.12", "Date non valide : le mois doit être compris entre 1 et 12."),
    (r"^year (-?\d+) is out of range", "Date non valide : l'année {0} est hors limites."),
    (r"^unconverted data remains", "Date non valide : format attendu JJ/MM/AAAA."),
    (r"^Expecting .*line \d+ column \d+", "Données reçues illisibles. Rechargez la page puis réessayez."),
    (r"^Extra data: line", "Données reçues illisibles. Rechargez la page puis réessayez."),
    (r"^Unterminated string", "Données reçues illisibles. Rechargez la page puis réessayez."),
    (r"'utf-8' codec can't decode", "Le fichier ou le texte reçu n'est pas encodé en UTF-8 (caractères illisibles)."),
    (r"^UNIQUE constraint failed: (\w+)\.(\w+)", "Doublon refusé : cette valeur existe déjà ({1})."),
    (r"^NOT NULL constraint failed: (\w+)\.(\w+)", "Champ obligatoire manquant : {1}."),
    (r"^CHECK constraint failed", "Valeur refusée par les règles de contrôle de la base."),
    (r"^FOREIGN KEY constraint failed", "Opération impossible : cet élément est lié à d'autres données."),
    (r"^database is locked", "La base de données est momentanément occupée. Réessayez dans quelques secondes."),
    (r"^disk I/O error", "Erreur d'écriture sur le disque. Vérifiez l'espace libre et le support de stockage."),
    (r"^database or disk is full", "Le disque est plein : libérez de l'espace puis réessayez."),
    (r"^file is not a database", "Ce fichier n'est pas une base BIOLAB_VISION valide."),
    (r"^no such table: (\w+)", "Base de données incomplète (table {0} absente). Redémarrez le logiciel pour la mettre à jour."),
    (r"^no such column: (\S+)", "Base de données incomplète (colonne {0} absente). Redémarrez le logiciel pour la mettre à jour."),
    (r"^attempt to write a readonly database", "La base est en lecture seule : vérifiez les droits du dossier « data »."),
    (r"\[Errno 13\] Permission denied", "Accès refusé par Windows : le fichier est peut-être ouvert dans un autre programme (Excel…)."),
    (r"\[Errno 2\] No such file or directory", "Fichier ou dossier introuvable."),
    (r"\[Errno 28\] No space left on device", "Le disque est plein : libérez de l'espace puis réessayez."),
    (r"\[WinError 32\]", "Le fichier est utilisé par un autre programme : fermez-le puis réessayez."),
    (r"\[WinError 5\]", "Accès refusé par Windows : vérifiez les droits du dossier."),
    (r"\[WinError 3\]", "Chemin introuvable sur ce PC."),
    (r"^File is not a zip file", "Le fichier choisi n'est pas un fichier Excel (.xlsx) ou une archive valide."),
    (r"^Incorrect padding|^Invalid base64", "Fichier reçu illisible (encodage incorrect)."),
    (r"^Requested range not satisfiable|^timed out$", "Délai d'attente dépassé. Réessayez."),
]
_COMPILED = [(re.compile(p, re.IGNORECASE), fr) for p, fr in _MOTIFS]

# Mots typiquement anglais : si un message en contient sans être reconnu, on affiche le message générique.
_ANGLAIS = re.compile(
    r"\b(the|is|not|of|object|has|no|attribute|argument|arguments|takes|given|index|out of range|"
    r"unsupported|operand|type|division|by zero|expected|got|invalid|failed|error|unknown|cannot|can't|"
    r"must be|missing|required|positional|keyword|subscriptable|iterable|callable|NoneType)\b",
    re.IGNORECASE,
)
_FRANCAIS = re.compile(r"[éèêàùçôîÉÈÀ]|\b(le|la|les|des|une|est|pas|veuillez|introuvable|refus|impossible)\b",
                       re.IGNORECASE)


def _traduire_texte(msg):
    msg = str(msg or "").strip()
    if not msg:
        return GENERIQUE
    for rx, fr in _COMPILED:
        m = rx.search(msg)
        if m:
            try:
                return fr.format(*[(g or "").strip() for g in m.groups()])
            except Exception:
                return fr
    return msg


def traduire_erreur(exc):
    """Retourne un message français lisible pour une exception quelconque."""
    if isinstance(exc, KeyError):
        champ = str(exc.args[0]) if exc.args else ""
        return f"Champ obligatoire manquant : {champ}." if champ else GENERIQUE
    if isinstance(exc, json.JSONDecodeError):
        return "Données reçues illisibles. Rechargez la page puis réessayez."
    if isinstance(exc, (ZeroDivisionError, TypeError, AttributeError, IndexError, NameError, RecursionError)):
        return GENERIQUE
    msg = str(exc)
    if isinstance(exc, sqlite3.Error):
        out = _traduire_texte(msg)
        return out if out != msg else "Erreur de la base de données : l'opération a été annulée."
    out = _traduire_texte(msg)
    if out != msg:
        return out
    # Message non reconnu : on le garde s'il est déjà en français, sinon message générique
    if _FRANCAIS.search(msg) or not _ANGLAIS.search(msg):
        return msg
    return GENERIQUE


def _est_anglais(msg):
    return bool(_ANGLAIS.search(msg)) and not _FRANCAIS.search(msg)


def traduire_message(msg):
    """Traduit un message déjà sous forme de texte (filet de sécurité appliqué à toute réponse d'erreur)."""
    if not isinstance(msg, str) or not msg.strip():
        return msg
    out = _traduire_texte(msg)
    if out != msg.strip():
        return out
    if " : " in msg:
        tete, queue = msg.rsplit(" : ", 1)
        q2 = _traduire_texte(queue)
        if q2 != queue.strip():
            return f"{tete} : {q2}"
        if _est_anglais(queue) and not _est_anglais(tete):
            return f"{tete} (détail technique consigné dans le journal du serveur)."
    if _est_anglais(msg):
        return GENERIQUE
    return msg
