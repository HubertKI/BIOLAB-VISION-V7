# -*- coding: utf-8 -*-
"""Tests v7.6 — Fenêtre Windows native (logique de choix, replis et cycle de vie du serveur).
WebView2 ne s'exécute pas sous Linux : on vérifie ici tout ce qui l'entoure, par injection."""
import os
import sys
import socket
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import desktop_window as dw  # noqa: E402


class _Ping(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"BIOLAB-OK"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def _new_server():
    return ThreadingHTTPServer(("127.0.0.1", 0), _Ping)


def _port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
    except OSError:
        return False


class TestDesktopWindowV76(unittest.TestCase):
    def test_01_mode_de_lancement(self):
        self.assertEqual(dw.resolve_launch_mode(["server.py"], {}, "nt"), "fenetre")
        self.assertEqual(dw.resolve_launch_mode(["server.py", "--navigateur"], {}, "nt"), "navigateur")
        self.assertEqual(dw.resolve_launch_mode(["server.py"], {"BIOLAB_MODE_NAVIGATEUR": "1"}, "nt"), "navigateur")
        self.assertEqual(dw.resolve_launch_mode(["server.py", "--no-browser"], {}, "nt"), "aucun")
        self.assertEqual(dw.resolve_launch_mode(["server.py", "--no-window"], {}, "nt"), "aucun")
        self.assertEqual(dw.resolve_launch_mode(["server.py"], {"NO_BROWSER": "1"}, "nt"), "aucun")
        self.assertEqual(dw.resolve_launch_mode(["server.py"], {}, "posix"), "aucun")

    def test_02_choix_du_moyen_affichage(self):
        c = dw.choose_display_backend
        self.assertEqual(c("fenetre", True, True, "msedge.exe"), "pywebview")
        self.assertEqual(c("fenetre", True, False, "msedge.exe"), "edge_app")   # WebView2 absent
        self.assertEqual(c("fenetre", False, True, "msedge.exe"), "edge_app")   # pywebview absent
        self.assertEqual(c("fenetre", False, False, None), "navigateur")
        self.assertEqual(c("navigateur", True, True, "msedge.exe"), "navigateur")
        self.assertEqual(c("aucun", True, True, "msedge.exe"), "aucun")
        self.assertEqual(dw.fallback_chain("pywebview", "e.exe"), ["pywebview", "edge_app", "navigateur"])
        self.assertEqual(dw.fallback_chain("pywebview", None), ["pywebview", "navigateur"])
        self.assertEqual(dw.fallback_chain("aucun", None), [])

    def test_03_versions_webview2_et_edge(self):
        self.assertTrue(dw.is_webview2_build_ok("131.0.2903.70"))
        self.assertTrue(dw.is_webview2_build_ok("86.0.622.0"))
        self.assertFalse(dw.is_webview2_build_ok("85.0.564.0"))
        self.assertFalse(dw.is_webview2_build_ok("0"))
        self.assertFalse(dw.is_webview2_build_ok(None))
        env = {"ProgramFiles(x86)": r"C:\Program Files (x86)", "ProgramFiles": r"C:\Program Files"}
        target = os.path.join(r"C:\Program Files", "Microsoft", "Edge", "Application", "msedge.exe")
        self.assertEqual(dw.find_edge_executable(env, exists=lambda p: p == target), target)
        self.assertIsNone(dw.find_edge_executable(env, exists=lambda p: False))
        cmd = dw.build_edge_app_command("msedge.exe", "http://127.0.0.1:8088/")
        self.assertIn("--app=http://127.0.0.1:8088/", cmd)
        if os.name != "nt":
            self.assertIsNone(dw.webview2_runtime_version())

    def test_04_chaine_de_repli(self):
        calls = []
        det = {"pywebview": lambda: True, "webview2": lambda: "131.0", "edge": lambda: "msedge.exe"}
        op = {
            "pywebview": lambda url, **kw: calls.append("pywebview") or None,   # échec de la fenêtre
            "edge_app": lambda edge, url: calls.append("edge") or False,       # échec d'Edge
            "navigateur": lambda url: calls.append("nav") or True,
        }
        backend, outcome = dw.launch_interface("http://x/", mode="fenetre", detectors=det, openers=op)
        self.assertEqual((backend, outcome), ("navigateur", dw.OUTCOME_BACKGROUND))
        self.assertEqual(calls, ["pywebview", "edge", "nav"])

        det2 = {"pywebview": lambda: True, "webview2": lambda: None, "edge": lambda: "msedge.exe"}
        op2 = {"edge_app": lambda edge, url: True}
        self.assertEqual(dw.launch_interface("http://x/", mode="fenetre", detectors=det2, openers=op2),
                         ("edge_app", dw.OUTCOME_BACKGROUND))

    def test_05_fermer_la_fenetre_arrete_le_serveur(self):
        srv = _new_server()
        port = srv.server_address[1]
        seen = {}

        def fake_window(url, **kw):
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3) as r:  # serveur actif pendant la fenêtre
                seen["body"] = r.read()
            seen["kw"] = kw
            return dw.OUTCOME_STOP

        det = {"pywebview": lambda: True, "webview2": lambda: "131.0", "edge": lambda: None}
        backend, outcome = dw.serve_with_interface(srv, f"http://127.0.0.1:{port}/", mode="fenetre",
                                                   detectors=det, openers={"pywebview": fake_window})
        self.assertEqual((backend, outcome), ("pywebview", dw.OUTCOME_STOP))
        self.assertEqual(seen["body"], b"BIOLAB-OK")
        self.assertTrue(seen["kw"]["owns_server"])
        self.assertFalse(_port_open(port), "le port doit être libéré après fermeture de la fenêtre")

    def test_06_repli_edge_le_serveur_continue(self):
        srv = _new_server()
        port = srv.server_address[1]
        det = {"pywebview": lambda: False, "webview2": lambda: None, "edge": lambda: "msedge.exe"}

        def fake_edge(edge, url):
            # Le serveur doit continuer après l'ouverture d'Edge : on l'arrête nous-mêmes un peu plus tard.
            def later():
                ok = _port_open(port)
                seen.append(ok)
                srv.shutdown()
            threading.Timer(0.4, later).start()
            return True

        seen = []
        backend, outcome = dw.serve_with_interface(srv, f"http://127.0.0.1:{port}/", mode="fenetre",
                                                   detectors=det, openers={"edge_app": fake_edge})
        srv.server_close()
        self.assertEqual((backend, outcome), ("edge_app", dw.OUTCOME_BACKGROUND))
        self.assertEqual(seen, [True])

    def test_07_poste_central_laisser_actif(self):
        srv = _new_server()
        port = srv.server_address[1]
        det = {"pywebview": lambda: True, "webview2": lambda: "131.0", "edge": lambda: None}
        got = {}

        def fake_window(url, **kw):
            got.update(kw)
            threading.Timer(0.3, srv.shutdown).start()
            return dw.OUTCOME_BACKGROUND  # « NON : laisser le serveur actif pour les collègues »

        backend, outcome = dw.serve_with_interface(srv, f"http://127.0.0.1:{port}/", mode="fenetre", lan_mode=True,
                                                   detectors=det, openers={"pywebview": fake_window})
        srv.server_close()
        self.assertTrue(got["lan_mode"])
        self.assertEqual(outcome, dw.OUTCOME_BACKGROUND)

    def test_08_integration_server_py(self):
        src = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()
        self.assertIn("import desktop_window as _dw", src)
        self.assertIn("_dw.serve_with_interface(", src)
        self.assertIn('if display_mode == "aucun":', src)
        self.assertIn("owns_server=False", src)          # instance déjà active : simple réouverture
        mod = open(os.path.join(ROOT, "desktop_window.py"), encoding="utf-8").read()
        self.assertIn('webview.settings["ALLOW_DOWNLOADS"] = True', mod)
        self.assertIn("BIOLAB_VISION – CEG de Diabo", mod)
        head = mod.split("def ", 1)[0]
        for forbidden in ("import webview", "import clr", "import winreg"):
            self.assertNotIn(forbidden, head, "aucune dépendance Windows au chargement du module")

    def test_09_bibliotheques_vendor_win64(self):
        self.assertTrue(dw.vendor_win64_compatible("nt", (3, 12, 7), 2 ** 63 - 1))
        self.assertFalse(dw.vendor_win64_compatible("nt", (3, 11, 9), 2 ** 63 - 1))
        self.assertFalse(dw.vendor_win64_compatible("nt", (3, 12, 7), 2 ** 31 - 1))
        self.assertFalse(dw.vendor_win64_compatible("posix", (3, 12, 7), 2 ** 63 - 1))
        if os.name != "nt":
            self.assertFalse(dw.ensure_vendor_win64_path())
            self.assertNotIn(dw.VENDOR_WIN64_DIR, sys.path)
        vdir = dw.VENDOR_WIN64_DIR
        if os.path.isdir(vdir):  # présent dans les sources et le paquet AUTONOME
            for rel in ("webview/__init__.py", "webview/platforms/edgechromium.py", "webview/platforms/winforms.py",
                        "webview/lib/Microsoft.Web.WebView2.Core.dll", "webview/lib/Microsoft.Web.WebView2.WinForms.dll",
                        "webview/lib/runtimes/win-x64/native/WebView2Loader.dll", "clr.py",
                        "pythonnet/runtime/Python.Runtime.dll", "clr_loader/ffi/dlls/amd64/ClrLoader.dll",
                        "_cffi_backend.cp312-win_amd64.pyd", "bottle.py", "proxy_tools/__init__.py",
                        "typing_extensions.py"):
                self.assertTrue(os.path.isfile(os.path.join(vdir, rel)), rel)


if __name__ == "__main__":
    unittest.main()
