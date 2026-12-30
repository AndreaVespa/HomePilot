"""Private loopback web UI, no external scripts or network server exposure."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import asyncio, base64, json, plistlib, secrets, threading, webbrowser, os, subprocess, sys
from pathlib import Path
from .device import read_usb, read_visual_assets
from .discovery import discover
from .layout import parse_layout
from .planner import build_plan, ollama_assign, ai_status, test_local_ai
from .sample import DEMO

WEB = Path(__file__).parent / "web"
TOKEN = secrets.token_urlsafe(32)
MAX_BODY = 8*1024*1024
state_lock = threading.Lock()
device_lock = threading.Lock()
state = {}

def capture(raw, source):
    layout = parse_layout(raw)
    with state_lock:
        state.clear()
        state.update(layout=layout,raw=raw,source=source)
    return {**layout,"source":source}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def headers_common(self, content_type, length):
        self.send_header("Content-Type",content_type)
        self.send_header("Content-Length",str(length))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header("Referrer-Policy","no-referrer")
        self.end_headers()
    def respond(self, obj, status=200):
        data=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status)
        self.headers_common("application/json; charset=utf-8",len(data))
        self.wfile.write(data)
    def host_ok(self):
        return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}"
    def do_GET(self):
        if not self.host_ok():
            self.send_error(403); return
        routes={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8"),"/style.css":("style.css","text/css; charset=utf-8")}
        if self.path not in routes:
            self.send_error(404); return
        filename,mime=routes[self.path]
        data=(WEB/filename).read_bytes()
        if self.path=="/": data=data.replace(b"__TOKEN__",TOKEN.encode())
        self.send_response(200); self.headers_common(mime,len(data)); self.wfile.write(data)
    def do_POST(self):
        if not self.host_ok() or not secrets.compare_digest(self.headers.get("X-HomePilot-Token",""),TOKEN) or self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_port}":
            self.respond({"error":"Richiesta non autorizzata."},403); return
        try:
            length=int(self.headers.get("Content-Length",0))
            if not 0<length<=MAX_BODY: raise ValueError("Dimensione richiesta non valida.")
            body=json.loads(self.rfile.read(length))
            if not isinstance(body,dict): raise ValueError("Richiesta non valida.")
            if self.path=="/api/demo": result=capture(DEMO,"DEMO · dati simulati")
            elif self.path=="/api/discover": result=asyncio.run(discover())
            elif self.path=="/api/ai-status": result=ai_status()
            elif self.path=="/api/ai-test": result=test_local_ai()
            elif self.path=="/api/usb":
                with device_lock: result=capture(asyncio.run(read_usb()),"iPhone USB · lettura reale")
            elif self.path=="/api/import":
                data=base64.b64decode(body["data"],validate=True)
                raw=plistlib.loads(data) if not data.lstrip().startswith(b"[") else json.loads(data)
                result=capture(raw,"File importato")
            elif self.path in ("/api/plan","/api/snapshot","/api/assets"):
                with state_lock: current=dict(state)
                if not current or body.get("fingerprint")!=current["layout"]["fingerprint"]:
                    raise ValueError("Layout cambiato. Acquisiscilo di nuovo.")
                if self.path=="/api/assets":
                    if not current["source"].startswith("iPhone USB"):
                        raise ValueError("Le immagini reali richiedono un layout acquisito da iPhone.")
                    ids=body.get("ids",[])
                    if not isinstance(ids,list) or len(ids)>24 or any(not isinstance(i,str) for i in ids):
                        raise ValueError("Elenco icone non valido.")
                    if not set(ids)<={a["id"] for a in current["layout"]["apps"]}:
                        raise ValueError("Icone non presenti nel layout.")
                    with device_lock: result=asyncio.run(read_visual_assets(current["layout"]["fingerprint"],ids,body.get("wallpaper") is True))
                elif self.path=="/api/snapshot":
                    result={"base64":base64.b64encode(plistlib.dumps(current["raw"],fmt=plistlib.FMT_BINARY)).decode()}
                else:
                    pinned=body.get("pinned",[])
                    # Validate preferences before invoking the model.
                    build_plan(current["layout"],pinned)
                    mode=body.get("mode")
                    if mode not in ("offline","ollama"): raise ValueError("Metodo sconosciuto.")
                    preference=body.get("preference","")
                    if not isinstance(preference,str): raise ValueError("Preferenza non valida.")
                    assignments=ollama_assign(current["layout"],pinned,preference) if mode=="ollama" else None
                    result=build_plan(current["layout"],pinned,assignments,strategy=body.get("strategy","balanced"))
                    result["mode"]=mode
            else:
                self.respond({"error":"Funzione inesistente."},404); return
            self.respond(result)
        except Exception as exc:
            self.respond({"error":str(exc) or type(exc).__name__},400)

def open_desktop(url):
    # Edge app mode provides a dedicated window without browser Chrome.
    if sys.platform=="win32":
        roots=(os.environ.get("PROGRAMFILES(X86)"),os.environ.get("PROGRAMFILES"),os.environ.get("LOCALAPPDATA"))
        for root in roots:
            if not root: continue
            edge=Path(root)/"Microsoft"/"Edge"/"Application"/"msedge.exe"
            if edge.is_file():
                profile=Path(os.environ["LOCALAPPDATA"])/"HomePilot"/"EdgeProfile"
                try:
                    subprocess.Popen([str(edge),f"--app={url}",f"--user-data-dir={profile}","--no-first-run"])
                    return
                except OSError:
                    pass
    webbrowser.open(url)

if __name__=="__main__":
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        url=f"http://127.0.0.1:{server.server_port}/"
        print("HomePilot 0.3.0 · "+url+" (Ctrl+C per chiudere)",flush=True)
        open_desktop(url)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
