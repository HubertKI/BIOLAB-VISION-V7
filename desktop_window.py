# -*- coding: utf-8 -*-
"""
BIOLAB_VISION v7.6 — Fenêtre Windows native (« application de bureau »).

Ouverture de l'interface dans une vraie fenêtre Windows « BIOLAB_VISION – CEG de Diabo »
(moteur Microsoft Edge WebView2 intégré à Windows 10/11, via pywebview), SANS navigateur.

Chaîne de repli automatique (aucune action requise de l'utilisateur) :
    1. Fenêtre native pywebview + WebView2      -> fermer la fenêtre arrête proprement le logiciel ;
    2. Microsoft Edge en mode application (--app) -> fenêtre sans barre d'adresse ni onglets ;
    3. Navigateur par défaut                     -> comportement historique (v7.5).

Options :
    --navigateur  (ou variable BIOLAB_MODE_NAVIGATEUR=1) : force l'ouverture dans le navigateur ;
    --no-browser  (ou NO_BROWSER=1)                      : n'ouvre aucune interface (mode serveur pur).

Le mode « Poste central / réseau local » est inchangé : les postes clients continuent d'utiliser
un navigateur (ou Edge --app) vers http://IP_DU_POSTE_CENTRAL:8088. Sur le poste central, à la
fermeture de la fenêtre, le logiciel demande s'il faut arrêter le serveur ou le laisser actif
pour les collègues.

Ce module n'importe AUCUNE bibliothèque Windows au chargement : il reste importable et testable
sous Linux (les tests unitaires vérifient la logique de choix et de cycle de vie du serveur).
"""

import os
import sys
import time
import socket
import logging
import subprocess
import webbrowser

APP_TITLE = "BIOLAB_VISION – CEG de Diabo"
MIN_WEBVIEW2_BUILD = "86.0.622.0"

# Résultats possibles de launch_interface()
OUTCOME_STOP = "stop"              # la fenêtre a été fermée : arrêter le serveur et quitter
OUTCOME_BACKGROUND = "background"  # continuer à servir (Edge --app / navigateur / poste central)

FRENCH_LOCALIZATION = {
    "global.quitConfirmation": "Voulez-vous vraiment quitter BIOLAB_VISION ?",
    "global.ok": "OK",
    "global.quit": "Quitter",
    "global.cancel": "Annuler",
    "global.saveFile": "Enregistrer le fichier",
    "windows.fileFilter.allFiles": "Tous les fichiers",
    "windows.fileFilter.otherFiles": "Autres types de fichiers",
}

log = logging.getLogger("biolab.desktop")

VENDOR_WIN64_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor_win64")


def vendor_win64_compatible(platform_name=None, version_info=None, maxsize=None):
    """Les bibliothèques de vendor_win64 (cffi compilé cp312) ne conviennent qu'à Python 3.12 64 bits sous Windows."""
    platform_name = os.name if platform_name is None else platform_name
    version_info = sys.version_info if version_info is None else version_info
    maxsize = sys.maxsize if maxsize is None else maxsize
    return platform_name == "nt" and tuple(version_info[:2]) == (3, 12) and maxsize > 2 ** 32


def ensure_vendor_win64_path():
    """Ajoute vendor_win64/ au chemin d'import (paquet AUTONOME) ; sans effet ailleurs. Retourne True si ajouté."""
    if not vendor_win64_compatible() or not os.path.isdir(VENDOR_WIN64_DIR):
        return False
    unblock_downloaded_files(VENDOR_WIN64_DIR)
    if VENDOR_WIN64_DIR not in sys.path:
        sys.path.append(VENDOR_WIN64_DIR)  # en fin de liste : une installation pip éventuelle reste prioritaire
    return True


def unblock_downloaded_files(folder, suffixes=(".dll", ".pyd", ".exe")):
    """
    Retire la marque « fichier venu d'Internet » (flux NTFS :Zone.Identifier) des bibliothèques extraites
    d'un ZIP téléchargé : sans cela, .NET Framework refuse de charger les DLL WebView2 / pythonnet.
    Équivalent de « Propriétés > Débloquer ». Retourne le nombre de fichiers débloqués.
    """
    if os.name != "nt" or not os.path.isdir(folder):
        return 0
    count = 0
    for root, _dirs, files in os.walk(folder):
        for name in files:
            if not name.lower().endswith(suffixes):
                continue
            try:
                os.remove(os.path.join(root, name) + ":Zone.Identifier")
                count += 1
            except OSError:
                pass
    return count


def _log(msg):
    """Trace discrète dans data/biolab_server.log (stdout est redirigé sous pythonw)."""
    try:
        print(f"[Fenêtre] {msg}", flush=True)
    except Exception:
        pass


# --------------------------------------------------------------------------------------------
# 1. Choix du mode d'affichage (logique pure, testable)
# --------------------------------------------------------------------------------------------
def resolve_launch_mode(argv=None, env=None, platform_name=None):
    """
    Retourne 'fenetre' (fenêtre native souhaitée), 'navigateur' (forcé) ou 'aucun' (mode serveur pur).
    Hors Windows, aucune interface n'est ouverte automatiquement (serveur de démonstration / Linux).
    """
    argv = list(sys.argv if argv is None else argv)
    env = os.environ if env is None else env
    platform_name = os.name if platform_name is None else platform_name
    if env.get("NO_BROWSER") == "1" or "--no-browser" in argv or "--no-window" in argv:
        return "aucun"
    if platform_name != "nt":
        return "aucun"
    if "--navigateur" in argv or env.get("BIOLAB_MODE_NAVIGATEUR") == "1":
        return "navigateur"
    return "fenetre"


def choose_display_backend(mode, has_pywebview, has_webview2, edge_path):
    """
    Choix du moyen d'affichage, dans l'ordre de préférence :
    'pywebview' > 'edge_app' > 'navigateur' ; 'aucun' si le mode serveur pur est demandé.
    """
    if mode == "aucun":
        return "aucun"
    if mode == "navigateur":
        return "navigateur"
    if has_pywebview and has_webview2:
        return "pywebview"
    if edge_path:
        return "edge_app"
    return "navigateur"


def fallback_chain(first_backend, edge_path):
    """Ordre des tentatives à partir du moyen choisi (si l'un échoue, on passe au suivant)."""
    order = ["pywebview", "edge_app", "navigateur"]
    if first_backend not in order:
        return []
    chain = order[order.index(first_backend):]
    if not edge_path:
        chain = [b for b in chain if b != "edge_app"]
    return chain


def _version_tuple(v):
    out = []
    for part in str(v or "0").split("."):
        try:
            out.append(int(part))
        except ValueError:
            out.append(0)
    return tuple(out)


def is_webview2_build_ok(build):
    if not build or str(build).strip() in ("", "0"):
        return False
    return _version_tuple(build) >= _version_tuple(MIN_WEBVIEW2_BUILD)


# --------------------------------------------------------------------------------------------
# 2. Détections Windows (protégées : renvoient None / False hors Windows)
# --------------------------------------------------------------------------------------------
_WEBVIEW2_CLIENT_KEYS = (
    "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",  # Runtime Evergreen WebView2
    "{2CD8A007-E189-409D-A2C8-9AF4EF3C72AA}",  # Beta
    "{0D50BFEC-CD6A-4F9A-964C-C7416E3ACB10}",  # Dev
    "{65C35B14-6C1D-4122-AC46-7148CC9D6497}",  # Canary
)


def webview2_runtime_version():
    """Version installée du moteur WebView2 (registre Windows), ou None. Exige aussi .NET >= 4.6.2."""
    if os.name != "nt":
        return None
    try:
        import winreg  # type: ignore
    except Exception:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full") as k:
            release, _ = winreg.QueryValueEx(k, "Release")
            if int(release) < 394802:  # .NET Framework 4.6.2 (pythonnet / WinForms)
                return None
    except Exception:
        return None
    found = []
    for key in _WEBVIEW2_CLIENT_KEYS:
        for hive, sub in (
            (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{key}"),
            (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{key}"),
            (winreg.HKEY_CURRENT_USER, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{key}"),
        ):
            try:
                with winreg.OpenKey(hive, sub) as k:
                    pv, _ = winreg.QueryValueEx(k, "pv")
                    if is_webview2_build_ok(pv):
                        found.append(str(pv))
            except Exception:
                continue
    if not found:
        return None
    return max(found, key=_version_tuple)


def pywebview_available():
    """(True, version) si pywebview + pythonnet sont importables (dossier vendor/ ou pip), sinon (False, raison)."""
    try:
        import importlib.util
        ensure_vendor_win64_path()
        if importlib.util.find_spec("webview") is None:
            return False, "pywebview absent"
        if os.name == "nt" and importlib.util.find_spec("clr") is None:
            return False, "pythonnet absent"
        import importlib.metadata as _md
        try:
            ver = _md.version("pywebview")
        except Exception:
            ver = "?"
        return True, ver
    except Exception as exc:
        return False, f"erreur de détection : {exc}"


def find_edge_executable(env=None, exists=os.path.isfile):
    """Chemin de msedge.exe (installé par défaut sur Windows 10/11), ou None."""
    env = os.environ if env is None else env
    roots = [env.get("ProgramFiles(x86)"), env.get("ProgramFiles"), env.get("LOCALAPPDATA"),
             r"C:\Program Files (x86)", r"C:\Program Files"]
    seen = set()
    for root in roots:
        if not root or root in seen:
            continue
        seen.add(root)
        cand = os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe")
        if exists(cand):
            return cand
    return None


def build_edge_app_command(edge_path, url):
    return [edge_path, f"--app={url}", "--start-maximized", "--no-first-run"]


# --------------------------------------------------------------------------------------------
# 3. Attente du moteur HTTP
# --------------------------------------------------------------------------------------------
def wait_for_port(host, port, timeout=10.0):
    """Attend que le serveur local réponde sur (host, port). True si joignable avant l'échéance."""
    deadline = time.time() + float(timeout)
    while time.time() < deadline:
        try:
            with socket.create_connection((host, int(port)), timeout=0.3):
                return True
        except OSError:
            time.sleep(0.12)
    return False


# --------------------------------------------------------------------------------------------
# 4. Moyens d'affichage
# --------------------------------------------------------------------------------------------
def open_default_browser(url):
    """Navigateur par défaut (comportement historique)."""
    if hasattr(os, "startfile"):
        try:
            os.startfile(url)  # type: ignore[attr-defined]
            return True
        except Exception:
            pass
    try:
        if webbrowser.open(url, new=2):
            return True
    except Exception:
        pass
    if os.name == "nt":
        try:
            subprocess.Popen(["cmd.exe", "/c", "start", "", url],
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return True
        except Exception:
            pass
    return False


def open_edge_app(edge_path, url, popen=subprocess.Popen):
    """Microsoft Edge en mode application : fenêtre dédiée sans barre d'adresse ni onglets."""
    if not edge_path:
        return False
    try:
        popen(build_edge_app_command(edge_path, url),
              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0)
        return True
    except Exception as exc:
        _log(f"Edge --app indisponible : {exc}")
        return False


def _ask_lan_close_choice():
    """
    Poste central (réseau local actif) : Oui = tout arrêter, Non = fermer la fenêtre mais laisser
    le serveur actif pour les collègues, Annuler = rester dans le logiciel.
    Retourne 'stop', 'keep' ou 'cancel'.
    """
    try:
        import ctypes
        MB_YESNOCANCEL, MB_ICONQUESTION, MB_TOPMOST, MB_DEFBUTTON2 = 0x3, 0x20, 0x40000, 0x100
        res = ctypes.windll.user32.MessageBoxW(
            0,
            "Ce poste est le POSTE CENTRAL du réseau local du CEG de Diabo.\n\n"
            "• OUI : arrêter complètement BIOLAB_VISION (les autres postes seront déconnectés).\n"
            "• NON : fermer seulement cette fenêtre et laisser le serveur actif pour les collègues.\n"
            "• ANNULER : revenir au logiciel.",
            "BIOLAB_VISION – Fermeture du poste central",
            MB_YESNOCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_DEFBUTTON2,
        )
        return {6: "stop", 7: "keep"}.get(int(res), "cancel")
    except Exception:
        return "stop"


def _enable_native_context_menu():
    """Réactive le clic droit (Copier / Coller) que pywebview désactive hors mode débogage."""
    try:
        from webview.platforms import edgechromium as _ec  # importé uniquement sous Windows
        if getattr(_ec.EdgeChrome, "_biolab_patched", False):
            return
        _orig = _ec.EdgeChrome.on_webview_ready

        def _patched(self, sender, args):
            _orig(self, sender, args)
            try:
                if args.IsSuccess:
                    sender.CoreWebView2.Settings.AreDefaultContextMenusEnabled = True
            except Exception:
                pass

        _ec.EdgeChrome.on_webview_ready = _patched
        _ec.EdgeChrome._biolab_patched = True
    except Exception as exc:
        _log(f"Menu contextuel natif non réactivé : {exc}")


def run_native_window(url, *, lan_mode=False, storage_dir=None, icon=None, owns_server=True):
    """
    Ouvre la fenêtre native (bloquant jusqu'à sa fermeture ; doit tourner sur le fil principal).
    Retourne OUTCOME_STOP, OUTCOME_BACKGROUND, ou None si la fenêtre n'a pas pu être créée.
    """
    os.environ.setdefault("PYWEBVIEW_LOG", "WARNING")
    ensure_vendor_win64_path()
    try:
        import webview  # type: ignore
    except Exception as exc:
        _log(f"pywebview non importable : {exc}")
        return None

    try:
        webview.settings["ALLOW_DOWNLOADS"] = True                 # Excel, .biolab, sauvegardes, CSV
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True  # liens externes -> navigateur
        webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] = False
    except Exception:
        pass
    _enable_native_context_menu()

    decision = {"value": OUTCOME_STOP}

    def _on_closing():
        if lan_mode and owns_server:
            choice = _ask_lan_close_choice()
            if choice == "cancel":
                return False  # annule la fermeture
            decision["value"] = OUTCOME_BACKGROUND if choice == "keep" else OUTCOME_STOP
        return True

    try:
        window = webview.create_window(
            APP_TITLE,
            url,
            width=1366,
            height=820,
            min_size=(1024, 640),
            maximized=True,
            text_select=True,
            zoomable=True,
            background_color="#0B1020",
            localization=FRENCH_LOCALIZATION,
        )
        window.events.closing += _on_closing
        start_kwargs = {"private_mode": False, "localization": FRENCH_LOCALIZATION}
        if storage_dir:
            try:
                os.makedirs(storage_dir, exist_ok=True)
                start_kwargs["storage_path"] = storage_dir
            except Exception:
                pass
        if icon and os.path.isfile(icon):
            start_kwargs["icon"] = icon
        try:
            webview.start(**start_kwargs)
        except TypeError:
            # Anciennes versions de pywebview : paramètres réduits
            webview.start(private_mode=False)
    except Exception as exc:
        _log(f"Échec de la fenêtre native : {exc}")
        return None
    return decision["value"] if owns_server else OUTCOME_STOP


# --------------------------------------------------------------------------------------------
# 5. Orchestration
# --------------------------------------------------------------------------------------------
def launch_interface(url, *, mode, lan_mode=False, storage_dir=None, icon=None, owns_server=True,
                     detectors=None, openers=None):
    """
    Ouvre l'interface selon le mode et la chaîne de repli. Retourne (backend_utilisé, outcome).
    `detectors` / `openers` permettent l'injection en test (aucune dépendance Windows requise).
    """
    detectors = detectors or {}
    openers = openers or {}
    has_pywebview = detectors.get("pywebview", lambda: pywebview_available()[0])()
    has_webview2 = bool(detectors.get("webview2", webview2_runtime_version)())
    edge_path = detectors.get("edge", find_edge_executable)()

    first = choose_display_backend(mode, has_pywebview, has_webview2, edge_path)
    _log(f"mode={mode} pywebview={has_pywebview} webview2={has_webview2} edge={bool(edge_path)} -> {first}")
    if first == "aucun":
        return "aucun", OUTCOME_BACKGROUND

    run_window = openers.get("pywebview", run_native_window)
    run_edge = openers.get("edge_app", open_edge_app)
    run_browser = openers.get("navigateur", open_default_browser)

    for backend in fallback_chain(first, edge_path):
        if backend == "pywebview":
            outcome = run_window(url, lan_mode=lan_mode, storage_dir=storage_dir, icon=icon,
                                 owns_server=owns_server)
            if outcome is not None:
                return "pywebview", outcome
        elif backend == "edge_app":
            if run_edge(edge_path, url):
                return "edge_app", OUTCOME_BACKGROUND
        elif backend == "navigateur":
            if run_browser(url):
                return "navigateur", OUTCOME_BACKGROUND
    return "aucun", OUTCOME_BACKGROUND


def serve_with_interface(server, url, *, mode, lan_mode=False, storage_dir=None, icon=None,
                         detectors=None, openers=None, thread_factory=None):
    """
    Lance le serveur HTTP dans un fil d'arrière-plan, ouvre l'interface sur le fil principal, puis :
      - fenêtre native fermée  -> server.shutdown() + server_close() (arrêt propre, base SQLite fermée) ;
      - Edge --app / navigateur / « laisser actif » -> le serveur continue jusqu'à l'arrêt du processus.
    Retourne (backend, outcome).
    """
    import threading
    factory = thread_factory or threading.Thread
    srv_thread = factory(target=server.serve_forever, kwargs={"poll_interval": 0.4},
                         name="biolab-http", daemon=True)
    srv_thread.start()
    host, port = server.server_address[0], server.server_address[1]
    probe_host = "127.0.0.1" if host in ("", "0.0.0.0", "::") else host
    wait_for_port(probe_host, port, timeout=10.0)

    backend, outcome = launch_interface(url, mode=mode, lan_mode=lan_mode, storage_dir=storage_dir,
                                        icon=icon, owns_server=True, detectors=detectors, openers=openers)
    if outcome == OUTCOME_STOP:
        _log("Fenêtre fermée : arrêt propre du serveur BIOLAB_VISION.")
        try:
            server.shutdown()
        finally:
            try:
                server.server_close()
            except Exception:
                pass
        try:
            srv_thread.join(timeout=5)
        except Exception:
            pass
        return backend, outcome

    # Le serveur continue (Edge --app, navigateur, poste central laissé actif)
    try:
        while srv_thread.is_alive():
            srv_thread.join(timeout=1.0)
    except KeyboardInterrupt:
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass
    return backend, outcome
