"""The local server: standard library only, listening on 127.0.0.1.

The browser sends cases (JSON) and receives results; the server holds no physics of its own.
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

from . import __version__ as GUI_VERSION
from . import cases, features, limits, lumin, manual, nk, pvk_tab, picaflor_s_cases, tandem_tab, transients, wholecell
from .cases import CaseError
from .jobs import Manager

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
MAX_BODY = 5 * 1024 * 1024
HOST = "127.0.0.1"


class App:
    """State shared by the request handlers."""

    def __init__(self, run_dir=None):
        self.manager = Manager(run_dir)
        self.started = time.time()


def make_handler(app: App, port_getter):
    class Handler(BaseHTTPRequestHandler):
        server_version = "picaflor-ui/0.1"
        protocol_version = "HTTP/1.1"

        # -- plumbing
        def log_message(self, fmt, *args):             # quiet
            if os.environ.get("picaflor_ui_LOG"):
                sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

        def _host_ok(self):
            host = (self.headers.get("Host") or "").split(":")[0].lower()
            return host in ("127.0.0.1", "localhost", "[::1]")

        def _send(self, code, body: bytes, ctype="application/json", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if "Content-Security-Policy" not in (extra or {}):
                self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def do_HEAD(self):
            if not self._host_ok():
                return self._send(403, b"")
            path = unquote(urlparse(self.path).path)
            if path == "/manual" or path.startswith("/manual/"):
                return self._manual(path, head=True)
            self.send_response(405)
            self.send_header("Allow", "GET")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj).encode("utf-8"))

        def _err(self, msg, code=400, **kw):
            self._json({"error": msg, **kw}, code)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                self.close_connection = True          # the body is not read, so the connection cannot be reused
                raise CaseError("The request is larger than 5 MB.")
            raw = self.rfile.read(n) if n else b""
            return raw

        def _body_json(self):
            raw = self._body()
            try:
                return json.loads(raw.decode("utf-8")) if raw else {}
            except ValueError:
                raise CaseError("The request is not valid JSON.")

        # -- routing
        def do_GET(self):
            self._route("GET")

        def do_POST(self):
            self._route("POST")

        def _route(self, method):
            if not self._host_ok():
                return self._err("Host not allowed.", 403)
            path = unquote(urlparse(self.path).path)
            try:
                if path == "/manual" or path.startswith("/manual/"):
                    if method != "GET":
                        return self._err("Not found.", 404)
                    return self._manual(path)
                if method == "GET" and not path.startswith("/api/"):
                    return self._static(path)
                if method == "POST" and self.headers.get("Content-Type", "").split(";")[0] not in ("application/json", "text/plain", ""):
                    return self._err("Unsupported content type.", 415)
                return self._api(method, path)
            except CaseError as e:
                lim = limits.describe(getattr(e, "limit", None))
                self._err(str(e), **({"limit": lim} if lim else {}))
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:                      # noqa: BLE001
                self._err(f"{type(e).__name__}: {e}", 500)

        def _manual(self, path, head=False):
            """The manual: the built user guide of the interface and, under /manual/engine/, the built engine documentation."""
            def send(code, body, ctype, extra=None):
                extra = {"Content-Security-Policy": manual.MANUAL_CSP, **(extra or {})}
                if head:
                    self.send_response(code)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    for k, v in extra.items():
                        self.send_header(k, v)
                    return self.end_headers()
                self._send(code, body, ctype, extra)

            if path in ("/manual", "/manual/engine"):
                return send(302, b"", "text/plain", {"Location": path + "/"})
            which, rel = manual.split_url(path)
            root = manual.engine_root() if which == "engine" else manual.manual_root()
            current = manual.part_of_url(path)
            if not os.path.isdir(root):
                if manual.installed() and (rel == "" or rel.endswith("/") or rel.split("#")[0].endswith(".html")):
                    return send(200, manual.installed_page(), "text/html; charset=utf-8")     # no manual in the package: say where it is
                if rel in ("", "index.html"):
                    return send(200, manual.inject_bar(manual.not_built_page(which), current), "text/html; charset=utf-8")
                return send(404, b"Not found.", "text/plain; charset=utf-8")
            full = manual.safe_file(root, rel)
            if full is not None and os.path.isdir(full):
                if rel != "" and not rel.endswith("/"):
                    return send(302, b"", "text/plain", {"Location": path + "/"})
                full = os.path.join(full, "index.html")
            if full is None or not os.path.isfile(full):
                return send(404, b"Not found.", "text/plain; charset=utf-8")
            with open(full, "rb") as fh:
                data = fh.read()
            ctype = manual.content_type(full)
            if ctype.startswith("text/html"):
                current = manual.part_of_url("/manual/" + ("engine/" if which == "engine" else "") + os.path.relpath(full, root).replace(os.sep, "/"))
                data = manual.inject_bar(data, current)
            return send(200, data, ctype)

        def _static(self, path):
            if path in ("", "/"):
                path = "/index.html"
            rel = os.path.normpath(path.lstrip("/"))
            if rel.startswith("..") or os.path.isabs(rel) or ".." in rel.split(os.sep):
                return self._err("Not found.", 404)
            full = os.path.join(STATIC, rel)
            if not os.path.isfile(full) or not os.path.abspath(full).startswith(os.path.abspath(STATIC)):
                return self._err("Not found.", 404)
            ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
                ctype += "; charset=utf-8"
            with open(full, "rb") as fh:
                self._send(200, fh.read(), ctype)

        def _api(self, method, path):
            m = app.manager
            if method == "GET":
                if path == "/api/info":
                    import picaflor
                    return self._json({"gui_version": GUI_VERSION, "picaflor_version": picaflor.__version__,
                                       "physics": {"groups": cases.PHYSICS_GROUPS, "presets": cases.PHYSICS_PRESETS,
                                       "fca": cases.FCA_FIELDS, "fca_default": cases.default_fca(), "defect_library": cases.defect_library(),
                                       "temperature_default": cases.default_temperature(), "dopant_names": cases.DOPANT_NAMES,
                                       "dopants": cases.TEMPERATURE_DOPANTS,
                                       "surface_examples": cases.SURFACE_EXAMPLES, "surface_examples_source": cases.SURFACE_EXAMPLES_SOURCE},
                                       "python": sys.version.split()[0], "bases": cases.list_bases(),
                                       "examples": cases.UI_EXAMPLES, "layouts": cases.layouts_spec(),
                                       "resolutions": cases.RESOLUTIONS,
                                       "picaflor_s": picaflor_s_cases.spec(),
                                       "features": features.spec(),
                                       "wholecell": wholecell.spec(), "transients": transients.spec(), "lumin": lumin.spec(), "tandem": tandem_tab.spec(), "perovskite": pvk_tab.spec(),
                                       "uptime": time.time() - app.started})
                if path.startswith("/api/perovskite/preset/"):
                    return self._json(pvk_tab.preset(path[len("/api/perovskite/preset/"):]))
                if path.startswith("/api/picaflor_s/preset/"):
                    return self._json(picaflor_s_cases.new_case(path[len("/api/picaflor_s/preset/"):]))
                if path.startswith("/api/example/"):
                    return self._json(cases.example_case(path[len("/api/example/"):]))
                if path.startswith("/api/basephysics/"):
                    return self._json({"physics": cases.new_case_from_base(path[len("/api/basephysics/"):], modern=False)["physics"]})
                if path.startswith("/api/case/"):
                    name = path[len("/api/case/"):]
                    return self._json(cases.new_case_from_base(name))
                if path == "/api/runs":
                    return self._json({"runs": m.history()})
                mc = re.fullmatch(r"/api/compare/([0-9a-f]{12})/([0-9a-f]{12})", path)
                if mc:
                    from . import compare
                    return self._json(compare.compare(m, mc.group(1), mc.group(2)))
                mr = re.fullmatch(r"/api/report/([0-9a-f]{12})", path)
                if mr:
                    from . import report
                    return self._send(200, report.report(m, mr.group(1)).encode("utf-8"), "text/html; charset=utf-8")
                if path.startswith("/api/runs/"):
                    case, result = m.stored(path[len("/api/runs/"):])
                    return self._json({"case": case, "result": result})
                mt = re.fullmatch(r"/api/jobs/([0-9a-f]+)", path)
                if mt:
                    return self._json(m.get(mt.group(1)).snapshot())
                return self._err("Not found.", 404)
            # POST
            if path == "/api/preview":
                return self._json(cases.preview(self._body_json()["case"]))
            if path in ("/api/optics/preview", "/api/shape/preview"):         # an input being typed: the reason, not a failed request
                fn = features.optics_preview if "optics" in path else features.shape_preview
                try:
                    return self._json(fn(self._body_json()["case"]))
                except CaseError as e:
                    return self._json({"error": str(e)})
            if path == "/api/estimate":
                b = self._body_json()
                try:
                    return self._json(m.estimate(b.get("kind", "run"), b["case"], b.get("param"), b.get("values"), b.get("opts")))
                except CaseError as e:                       # an input that cannot be run has no estimate; the page shows the reason, not a failed request
                    return self._json({"error": str(e)})
            if path == "/api/run":
                b = self._body_json()
                j = m.start("run", b["case"], force=bool(b.get("force")))
                return self._json(j.snapshot(with_result=False) | {"id": j.id})
            if path == "/api/picaflor_s/open":
                return self._json({"case": picaflor_s_cases.open_case(self._body_json().get("case"))})
            if path == "/api/picaflor_s/run":
                b = self._body_json()
                j = m.start("picaflor_s", b["case"], force=bool(b.get("force")))
                return self._json(j.snapshot(with_result=False) | {"id": j.id})
            if path == "/api/fields":
                b = self._body_json()
                j = m.start("fields", b["case"], force=bool(b.get("force")), opts=b.get("opts"))
                return self._json(j.snapshot(with_result=False) | {"id": j.id})
            if path == "/api/picaflor_s/explore":
                b = self._body_json()
                j = m.start("picaflor_s_explore", b["case"], force=bool(b.get("force")), opts=b.get("opts"))
                return self._json(j.snapshot(with_result=False) | {"id": j.id})
            if path == "/api/fit":
                from . import fit
                try:
                    return self._json(fit.fit_request(self._body_json()))
                except ValueError as e:
                    raise CaseError(str(e))
            if path == "/api/nk/curve":
                return self._json(nk.curve_request(self._body_json()))
            if path == "/api/nk/fit":
                return self._json(nk.fit_request(self._body_json()))
            if path == "/api/nk/template":
                return self._send(200, nk.template_request(self._body_json()).encode("utf-8"), "text/csv; charset=utf-8")
            if path == "/api/edge/check":
                return self._json(wholecell.edge_check(self._body_json().get("case") or {}))
            if path in ("/api/transient/check", "/api/lumin/check"):      # an input being typed: the reason, not a failed request
                chk = transients.transient_check if "transient" in path else lumin.lumin_check
                return self._json(chk(self._body_json().get("case") or {}))
            if path in ("/api/transient/run", "/api/lumin/run"):
                b = self._body_json()
                j = m.start("transient" if "transient" in path else "lumin", b["case"], force=bool(b.get("force")))
                return self._json(j.snapshot(with_result=False) | {"id": j.id})
            if path in ("/api/export/transient", "/api/export/lumin"):
                f = transients.export_script if path.endswith("transient") else lumin.export_script
                return self._send(200, f(self._body_json()["case"]).encode("utf-8"), "text/x-python; charset=utf-8")
            if path in ("/api/fullcell/design", "/api/fullcell/check"):    # an input being typed: the reason, not a failed request
                b = self._body_json()
                try:
                    return self._json(wholecell.design_request(b) if path.endswith("design") else {"summary": wholecell.geometry_summary(b.get("geometry"))})
                except CaseError as e:
                    return self._json({"error": str(e)})
            if path == "/api/picaflor_s/use":
                from . import transfer
                b = self._body_json()
                return self._json(transfer.use(b["case"], b["result"], b.get("picaflor_s_case") or {}, b.get("target") or {},
                                               spectral=bool(b.get("spectral")), values=bool(b.get("values", True)), fca=bool(b.get("fca")),
                                               j0=bool(b.get("j0"))))
            if path == "/api/optimise/run":
                b = self._body_json()
                j = m.start("optimise", b["case"], force=bool(b.get("force")), opts=b.get("opts"))
                return self._json(j.snapshot(with_result=False) | {"id": j.id})
            if path == "/api/layout/free":
                return self._json({"case": cases.free_from_case(self._body_json()["case"])})
            if path == "/api/tandem/check":                                 # an input being typed: the reason, not a failed request
                return self._json(tandem_tab.tandem_check(self._body_json().get("case") or {}))
            if path == "/api/tandem/run":
                b = self._body_json()
                j = m.start("tandem", b["case"], force=bool(b.get("force")))
                return self._json(j.snapshot(with_result=False) | {"id": j.id})
            if path == "/api/export/tandem":
                return self._send(200, tandem_tab.export_script(self._body_json()["case"]).encode("utf-8"), "text/x-python; charset=utf-8")
            if path == "/api/perovskite/check":                                 # an input being typed: the reason, not a failed request
                return self._json(pvk_tab.pvk_check(self._body_json().get("case") or {}))
            if path == "/api/perovskite/run":
                b = self._body_json()
                j = m.start("pvk", b["case"], force=bool(b.get("force")))
                return self._json(j.snapshot(with_result=False) | {"id": j.id})
            if path == "/api/export/perovskite":
                return self._send(200, pvk_tab.export_script(self._body_json()["case"]).encode("utf-8"), "text/x-python; charset=utf-8")
            if path in ("/api/edge/run", "/api/fullcell/run"):
                b = self._body_json()
                j = m.start("edge" if path == "/api/edge/run" else "fullcell", b["case"], force=bool(b.get("force")))
                return self._json(j.snapshot(with_result=False) | {"id": j.id})
            if path == "/api/export/edge":
                return self._send(200, wholecell.export_edge_script(self._body_json()["case"]).encode("utf-8"), "text/x-python; charset=utf-8")
            if path == "/api/export/fullcell":
                return self._send(200, wholecell.export_fullcell_script(self._body_json()["case"]).encode("utf-8"), "text/x-python; charset=utf-8")
            if path == "/api/sweep":
                b = self._body_json()
                j = m.start("sweep", b["case"], b["param"], b["values"], force=bool(b.get("force")))
                return self._json(j.snapshot(with_result=False) | {"id": j.id})
            mt = re.fullmatch(r"/api/jobs/([0-9a-f]+)/cancel", path)
            if mt:
                self._body()
                return self._json(m.cancel(mt.group(1)).snapshot(with_result=False))
            if path == "/api/import":
                raw = self._body()
                name = self.headers.get("X-File-Name", "imported.txt")
                name = re.sub(r"[^A-Za-z0-9 _.\-()]", "_", os.path.basename(name))
                if not name.lower().endswith(".txt"):
                    name += ".txt"
                shown = cases.case_name(name)                              # the case is named after the file, without its ending
                if name in [b["name"] for b in cases.list_bases() if b["kind"] == "preset"]:
                    name = "imported_" + name
                os.makedirs(cases.UPLOAD_DIR, exist_ok=True)
                full = os.path.join(cases.UPLOAD_DIR, name)
                with open(full, "wb") as fh:
                    fh.write(raw)
                try:
                    case = cases.new_case_from_base(name, shown, modern=False)       # a file keeps its own physics
                    cases.build_device(case)
                except CaseError:
                    os.remove(full)
                    raise
                return self._json({"case": case, "base": name})
            if path == "/api/export/python":
                return self._send(200, cases.export_script(self._body_json()["case"]).encode("utf-8"),
                                  "text/x-python; charset=utf-8")
            if path == "/api/export/pc3d":
                return self._send(200, cases.export_pc3d_text(self._body_json()["case"]).encode("latin-1", "replace"),
                                  "text/plain; charset=latin-1")
            return self._err("Not found.", 404)

    return Handler


class Server:
    """Start/stop wrapper (used by the launcher and by the tests)."""

    def __init__(self, port=0, run_dir=None):
        self.app = App(run_dir)
        self.httpd = ThreadingHTTPServer((HOST, port), make_handler(self.app, lambda: self.port))
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = None

    @property
    def url(self):
        return f"http://{HOST}:{self.port}/"

    def start_background(self):
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return self

    def serve_forever(self):
        self.httpd.serve_forever()

    def stop(self):
        self.app.manager.shutdown()
        self.httpd.shutdown()
        self.httpd.server_close()


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="picaflor interface (local server, offline)")
    ap.add_argument("--port", type=int, default=8765, help="port on 127.0.0.1 (0 picks a free one)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    a = ap.parse_args(argv)
    try:
        srv = Server(a.port)
    except OSError:
        print(f"Port {a.port} is busy; choosing a free one.", flush=True)
        srv = Server(0)
    print(f"picaflor interface at {srv.url}  (Ctrl+C to stop)", flush=True)          # flushed: a bundled program's output is a pipe
    if not a.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(srv.url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")
    finally:
        srv.stop()
