#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prépare un pack Windows BIOLAB_VISION sans accès réseau ni données locales.

Exemples :
  python tools/preparer_pack_windows.py --output dist --vendor /chemin/vendor
  python tools/preparer_pack_windows.py --output dist --runtime /chemin/runtime_python_win64 --autonome

Le mode autonome exige un runtime Windows 64 bits contenant python.exe et pythonw.exe.
Aucune base, sauvegarde, session ou variable d'environnement n'est copiée.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from datetime import datetime, timezone
import zipfile


TOP_LEVEL_FILES = {
    "0_INSTALLER_AUTOMATIQUEMENT_SUR_CE_PC.bat",
    "1_CREER_RACCOURCI_SUR_LE_BUREAU.bat",
    "2_LANCER_LOGICIEL_CEG_DIABO.bat",
    "3_SAUVEGARDER_SUR_CLE_USB.bat",
    "4_ACTIVER_WIFI_LOCAL_POSTE_CENTRAL.bat",
    "5_RESTAURER_SAUVEGARDE_CHIFFREE_USB.bat",
    "ARRETER_SERVEUR_ARRIERE_PLAN.bat",
    "LANCER_BIOLAB_VISION.bat",
    "LANCER_DANS_LE_NAVIGATEUR_MODE_SECOURS.bat",
    "PREPARER_PACK_WINDOWS.bat",
    "VERIFIER_INSTALLATION.bat",
    "LANCER_MODE_FORMATION.bat",
    "_creer_raccourci.ps1",
    "server.py",
    "db_init.py",
    "desktop_window.py",
    "LISEZ_MOI.md",
    "DEPLOIEMENT_WINDOWS_HORS_LIGNE.md",
    "GUIDE_UTILISATEUR_BIOLAB_VISION.md",
    "GUIDE_UTILISATEUR_BIOLAB_VISION.html",
    "Guide_Utilisation_CEG_Diabo.docx",
    "Cahier_des_Charges_BIOLAB_VISION_v7_0_NEBULA.docx",
    "Cahier_des_Charges_CEG_Diabo.docx",
    "Modele_Import_Eleves_CEG_Diabo.xlsx",
    "Presentation_Officielle_BIOLAB_VISION_v7_0_NEBULA_CEG_Diabo.pptx",
    "NOTES_VERSION_v7_8_LOT1.md",
    "RAPPORT_AUDIT_v7_7.md",
}
TOP_LEVEL_DIRS = ("core", "routes", "static", "tools", "tests", "vendor", "vendor_win64")
SKIP_DIRS = {".git", "__pycache__", "data", "dist", ".venv", ".pytest_cache", "node_modules"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".db", ".sqlite", ".sqlite3", ".biolab_enc"}
REQUIRED_FILES = ("server.py", "db_init.py", "desktop_window.py", "static/index.html", "core/database.py")


def parse_args() -> argparse.Namespace:
    default_source = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=default_source, help="Racine du projet (défaut : dépôt courant).")
    parser.add_argument("--output", type=Path, default=None, help="Dossier de sortie ou fichier ZIP.")
    parser.add_argument("--runtime", type=Path, default=None, help="Runtime Windows 64 bits à intégrer.")
    parser.add_argument("--vendor", type=Path, default=None, help="Dépendances Python pures à copier dans vendor/.")
    parser.add_argument("--vendor-win64", type=Path, default=None, help="Bibliothèques Windows natives à copier dans vendor_win64/.")
    parser.add_argument("--autonome", action="store_true", help="Exige et intègre le runtime Windows 64 bits.")
    parser.add_argument("--force", action="store_true", help="Remplace une archive existante après confirmation explicite.")
    return parser.parse_args()


def ignored(path: Path) -> bool:
    if any(part in SKIP_DIRS for part in path.parts):
        return True
    if path.name.startswith(".env"):
        return True
    if path.name.endswith((".db-wal", ".db-shm")):
        return True
    return path.suffix.lower() in SKIP_SUFFIXES


def copy_project_files(source: Path, staging: Path) -> int:
    count = 0
    for name in sorted(TOP_LEVEL_FILES):
        src = source / name
        if src.is_file():
            dst = staging / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            count += 1
    for dirname in TOP_LEVEL_DIRS:
        root = source / dirname
        if not root.is_dir():
            continue
        for src in sorted(root.rglob("*")):
            if not src.is_file() or src.is_symlink():
                continue
            rel = src.relative_to(source)
            if ignored(rel):
                continue
            dst = staging / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            count += 1
    return count


def copy_optional_tree(source: Path | None, destination: Path) -> bool:
    if source is None:
        return False
    source = source.expanduser().resolve()
    if not source.is_dir():
        raise SystemExit(f"Dossier introuvable : {source}")
    for src in sorted(source.rglob("*")):
        if not src.is_file() or src.is_symlink():
            continue
        rel = src.relative_to(source)
        if ignored(rel):
            continue
        dst = destination / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return True


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def deployment_readme(mode: str, runtime: bool, vendor: bool, vendor_win64: bool) -> str:
    if mode == "autonome":
        launch = (
            "1. Extrayez le ZIP dans un dossier local.\n"
            "2. Lancez 0_INSTALLER_AUTOMATIQUEMENT_SUR_CE_PC.bat.\n"
            "3. Aucune installation de Python n'est nécessaire : le runtime est inclus.\n"
        )
    else:
        launch = (
            "1. Installez Python 3.12 64 bits sur le poste (une seule fois).\n"
            "2. Extrayez le ZIP dans un dossier local.\n"
            "3. Lancez 1_CREER_RACCOURCI_SUR_LE_BUREAU.bat ou LANCER_BIOLAB_VISION.bat.\n"
            "4. Le runtime Python embarqué n'est PAS inclus dans ce pack léger.\n"
        )
    excel = "Les dépendances Excel hors ligne sont incluses dans vendor/." if vendor else "Prévoir openpyxl et et_xmlfile dans vendor/ ou dans l'installation Python hors ligne."
    native = "Les bibliothèques natives vendor_win64/ sont incluses." if vendor_win64 else "Sans vendor_win64/, le lanceur utilise le repli Edge --app ou le navigateur."
    return f"""BIOLAB_VISION — PACK WINDOWS {mode.upper()}
================================================

{launch}
{excel}
{native}

DONNÉES ET SÉCURITÉ
- Aucune base de données, sauvegarde, session ou variable d'environnement n'est incluse.
- La première ouverture crée une base locale et demande de créer le compte Directeur.
- Avant une mise à jour, faites une sauvegarde depuis Paramètres > Sauvegardes.
- Les données existantes sont conservées par le lanceur d'installation prévu à cet effet.

VÉRIFICATION
- MANIFESTE_DEPLOIEMENT.json contient la liste et les empreintes SHA-256 des fichiers.
- Double-cliquez sur VERIFIER_INSTALLATION.bat pour exécuter automatiquement la suite de tests
  (87 contrôles) sur une base temporaire : votre base réelle n'est jamais touchée.
- Testez aussi l'impression, l'export Excel et une sauvegarde sur un poste Windows avant la mise en service.
- La fenêtre native WebView2 doit être vérifiée sur un vrai PC Windows ; le repli Edge/navigateur reste disponible.
"""


def build_pack(args: argparse.Namespace) -> dict:
    source = args.source.expanduser().resolve()
    if not source.is_dir():
        raise SystemExit(f"Projet introuvable : {source}")
    missing = [name for name in REQUIRED_FILES if not (source / name).is_file()]
    if missing:
        raise SystemExit("Fichiers indispensables manquants : " + ", ".join(missing))

    runtime = args.runtime or (source / "runtime_python_win64" if (source / "runtime_python_win64").is_dir() else None)
    vendor = args.vendor or (source / "vendor" if (source / "vendor").is_dir() else None)
    vendor_win64 = args.vendor_win64 or (source / "vendor_win64" if (source / "vendor_win64").is_dir() else None)
    mode = "autonome" if args.autonome or runtime else "leger"
    if mode == "autonome":
        if runtime is None:
            raise SystemExit("Le mode autonome exige --runtime avec python.exe et pythonw.exe.")
        runtime = runtime.expanduser().resolve()
        for executable in ("python.exe", "pythonw.exe"):
            if not (runtime / executable).is_file():
                raise SystemExit(f"Runtime Windows incomplet : {runtime / executable} est absent.")

    output = args.output or (source / "dist")
    output = output.expanduser().resolve()
    zip_path = output if output.suffix.lower() == ".zip" else output / f"BIOLAB_VISION_Windows_{mode}.zip"
    if zip_path.exists() and not args.force:
        raise SystemExit(f"Archive déjà présente : {zip_path}. Utilisez --force pour la remplacer explicitement.")
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="biolab_windows_pack_") as tmp:
        staging = Path(tmp) / "BIOLAB_VISION"
        staging.mkdir()
        project_count = copy_project_files(source, staging)
        runtime_included = copy_optional_tree(runtime, staging / "runtime_python_win64") if runtime else False
        vendor_included = copy_optional_tree(vendor, staging / "vendor") if vendor else False
        vendor_win64_included = copy_optional_tree(vendor_win64, staging / "vendor_win64") if vendor_win64 else False
        (staging / "LISEZ_MOI_DEPLOIEMENT.txt").write_text(
            deployment_readme(mode, runtime_included, vendor_included, vendor_win64_included), encoding="utf-8"
        )

        files = []
        for path in sorted(staging.rglob("*")):
            if path.is_file():
                files.append({"chemin": path.relative_to(staging).as_posix(), "octets": path.stat().st_size, "sha256": sha256_file(path)})
        manifest = {
            "application": "BIOLAB_VISION",
            "mode": mode,
            "cree_le_utc": datetime.now(timezone.utc).isoformat(),
            "runtime_inclus": runtime_included,
            "vendor_inclus": vendor_included,
            "vendor_win64_inclus": vendor_win64_included,
            "donnees_incluses": False,
            "fichiers_projet": project_count,
            "fichiers": files,
        }
        (staging / "MANIFESTE_DEPLOIEMENT.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(staging.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(staging).as_posix())
        with zipfile.ZipFile(zip_path) as archive:
            corrupt = archive.testzip()
            if corrupt:
                raise SystemExit(f"Archive ZIP corrompue au contrôle : {corrupt}")

    report = {
        "ok": True,
        "zip": str(zip_path),
        "mode": mode,
        "fichiers": len(files) + 1,
        "taille_octets": zip_path.stat().st_size,
        "sha256": sha256_file(zip_path),
        "runtime_inclus": runtime_included,
        "vendor_inclus": vendor_included,
        "vendor_win64_inclus": vendor_win64_included,
        "donnees_incluses": False,
    }
    report_path = zip_path.with_suffix(zip_path.suffix + ".rapport.json")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    args = parse_args()
    report = build_pack(args)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
