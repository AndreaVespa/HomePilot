"""Private loopback web UI, no external scripts or network server exposure."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import asyncio, base64, json, plistlib, secrets, threading, webbrowser, os, subprocess, sys, argparse, socket, time
from pathlib import Path
from .device import read_usb, read_visual_assets
from .discovery import discover
from .layout import parse_layout
from .planner import build_plan, ollama_assign, ai_status, test_local_ai, external_prompt, validate_external, check_model, exported_design
from .preferences import Preferences, empty, valid_id
from .verification import verify_plan
from .sample import DEMO
from .visual import move_preview
from . import __version__
from .apply import execute as execute_apply, BackupStore
from .startup import DEFAULT_PORT,APP_ID,service_url,probe,startup_message

WEB = Path(__file__).parent / "web"
TOKEN = secrets.token_urlsafe(32)
INSTANCE = secrets.token_urlsafe(12)
MAX_BODY = 8*1024*1024
state_lock = threading.Lock()
device_lock = threading.Lock()
state = {}
applying=False
backups=BackupStore()
FROZEN = bool(getattr(sys,"frozen",False))
last_seen = time.monotonic()
MAX_ICON_CACHE = 24 * 1024 * 1024
preferences=Preferences()

def capture(raw, source, serial=None):
    layout = parse_layout(raw)
    with state_lock:
        if applying: raise ValueError("A layout is being applied. Wait for the result.")
        state.clear()
        state.update(layout=layout,raw=raw,source=source,serial=serial,
                     capture_id=secrets.token_urlsafe(16),icons={},reference=None,
                     plan=None,pinned=[],preference="",revision=0,apply_result=None)
        return public_capture(state)

def public_capture(current):
    return {**current["layout"],"source":current["source"],"capture_id":current["capture_id"]}

def require_current(current):
    if state.get("capture_id")!=current["capture_id"]:
        raise ValueError("The loaded layout has changed. Read the Home Screen again.")

def memory_for(current):
    if not current or not current["source"].startswith("iPhone USB"):
        return empty(),None
    try: return preferences.read(),None
    except RuntimeError as exc: return empty(),str(exc)

def memory_summary(current):
    memory,warning=memory_for(current)
    real=bool(current and current["source"].startswith("iPhone USB"))
    favorites=[a["ref"] for a in current["layout"]["apps"] if not a["dock"] and a["id"] in memory["favorites"]] if real else []
    return {"enabled":real,"category_count":len(memory["categories"]),"favorite_count":len(memory["favorites"]),
            "favorites":favorites,"warning":warning}

def category_updates(layout, changes):
    by_ref={a["ref"]:a["id"] for a in layout["apps"]}
    grouped={}
    for ref,category in changes.items():
        ident=by_ref[ref]
        if valid_id(ident): grouped.setdefault(ident,set()).add(category)
    return {ident:next(iter(values)) for ident,values in grouped.items() if len(values)==1}

def store_plan(current, plan, pinned, preference, expected_revision=None, save=None):
    with state_lock:
        require_current(current)
        if applying: raise ValueError("A layout is being applied. Wait for the result.")
        if expected_revision is not None and state["revision"]!=expected_revision:
            raise ValueError("The proposal has changed. Reload the window.")
        if save is not None:
            try: save()
            except (RuntimeError,ValueError) as exc: plan["memory_warning"]=str(exc)
        state["revision"]+=1
        plan.update(revision=state["revision"])
        state.update(plan=plan,pinned=pinned,preference=preference,apply_result=None)
    return plan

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
        global last_seen
        if not self.host_ok():
            self.send_error(403); return
        last_seen=time.monotonic()
        if self.path=="/health":
            self.respond({"app":APP_ID,"ok":True,"version":__version__,"instance":INSTANCE}); return
        routes={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8"),"/style.css":("style.css","text/css; charset=utf-8"),"/icon.png":("icon.png","image/png")}
        if self.path not in routes:
            self.send_error(404); return
        filename,mime=routes[self.path]
        data=(WEB/filename).read_bytes()
        if self.path=="/": data=data.replace(b"__TOKEN__",TOKEN.encode()).replace(b"__INSTANCE__",INSTANCE.encode())
        self.send_response(200); self.headers_common(mime,len(data)); self.wfile.write(data)
    def do_POST(self):
        global applying
        if not self.host_ok() or not secrets.compare_digest(self.headers.get("X-HomePilot-Token",""),TOKEN) or self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_port}":
            self.respond({"error":"Request not authorized."},403); return
        try:
            length=int(self.headers.get("Content-Length",0))
            if not 0<length<=MAX_BODY: raise ValueError("Invalid request size.")
            body=json.loads(self.rfile.read(length))
            if not isinstance(body,dict): raise ValueError("Invalid request.")
            if self.path=="/api/demo": result=capture(DEMO,"DEMO · sample data")
            elif self.path=="/api/discover": result=asyncio.run(discover())
            elif self.path=="/api/ai-status": result=ai_status(body.get("model","qwen3:4b"))
            elif self.path=="/api/ai-test": result=test_local_ai(body.get("model","qwen3:4b"))
            elif self.path=="/api/memory":
                with state_lock: result=memory_summary(state)
            elif self.path=="/api/memory-reset":
                if body.get("confirm") is not True:
                    raise ValueError("Confirmation required.")
                with state_lock:
                    if not state or not state["source"].startswith("iPhone USB"):
                        raise ValueError("Read a real iPhone to manage saved data.")
                    if applying: raise ValueError("A layout is being applied.")
                    preferences.reset()
                    state["plan"]=None
                    state["revision"]+=1
                    result=memory_summary(state)
            elif self.path=="/api/session":
                with state_lock:
                    result={"layout":public_capture(state),"plan":state["plan"],"pinned":state["pinned"],
                            "preference":state["preference"],"icons":dict(state["icons"]),"reference":state["reference"],"apply_result":state.get("apply_result")} if state else {"layout":None}
            elif self.path=="/api/usb":
                with device_lock:
                    raw,serial=asyncio.run(read_usb(return_serial=True))
                    result=capture(raw,"iPhone USB",serial)
            elif self.path=="/api/import":
                data=base64.b64decode(body["data"],validate=True)
                raw=plistlib.loads(data) if not data.lstrip().startswith(b"[") else json.loads(data)
                result=capture(raw,"Imported file")
            elif self.path in ("/api/apply","/api/restore-layout"):
                restore=self.path=="/api/restore-layout"
                if body.get("confirm") is not True:raise ValueError("Confirm the change to your iPhone first.")
                with state_lock:
                    if applying:raise ValueError("A layout is already being applied.")
                    current=dict(state)
                    if not current or not current["serial"] or not current["source"].startswith("iPhone USB"):
                        raise ValueError("Read a real iPhone over USB first.")
                    if body.get("capture_id")!=current["capture_id"] or body.get("fingerprint")!=current["layout"]["fingerprint"]:
                        raise ValueError("The loaded layout has changed. Read the iPhone again.")
                    if not restore and (not current["plan"] or body.get("revision")!=current["revision"]):
                        raise ValueError("Create a proposal before applying.")
                    if not restore and current.get("apply_result"):
                        raise ValueError("This layout was already applied. Read the iPhone again to make another change.")
                    applying=True
                try:
                    with device_lock:
                        result=asyncio.run(execute_apply(current["serial"],current["raw"],current["plan"],backups=backups,restore=restore))
                    with state_lock:
                        require_current(current)
                        state["apply_result"]=result
                finally:
                    with state_lock:applying=False
            elif self.path in ("/api/plan","/api/revise","/api/move","/api/snapshot","/api/assets","/api/external-prompt","/api/verify"):
                with state_lock: current=dict(state)
                if not current or body.get("fingerprint")!=current["layout"]["fingerprint"]:
                    raise ValueError("The layout has changed. Read it again.")
                if (body.get("capture_id") is not None or current["serial"] is not None) and body.get("capture_id")!=current["capture_id"]:
                    raise ValueError("This layout is out of date. Reload the window.")
                if self.path=="/api/external-prompt":
                    pinned=body.get("pinned",[])
                    build_plan(current["layout"],pinned,favorites=body.get("favorites",[]))
                    memory,_=memory_for(current)
                    preference=body.get("preference","")
                    if not isinstance(preference,str): raise ValueError("Invalid request text.")
                    result={"prompt":external_prompt(current["layout"],pinned,memory["categories"],current["capture_id"],preference,body.get("favorites",[]))}
                elif self.path=="/api/verify":
                    if not current["serial"] or not current["plan"]:
                        raise ValueError("Read the same iPhone and create a proposal first.")
                    if body.get("revision")!=current["revision"]:
                        raise ValueError("The proposal has changed. Reload the window.")
                    with device_lock:
                        raw=asyncio.run(read_usb(serial=current["serial"]))
                    with state_lock:
                        require_current(current)
                        if state["revision"]!=current["revision"]: raise ValueError("The proposal has changed.")
                    result=verify_plan(current["plan"],parse_layout(raw))
                elif self.path=="/api/assets":
                    if not current["source"].startswith("iPhone USB"):
                        raise ValueError("Real icons need a layout read from an iPhone.")
                    ids=body.get("ids",[])
                    if not isinstance(ids,list) or len(ids)>24 or any(not isinstance(i,str) for i in ids):
                        raise ValueError("Invalid icon list.")
                    if not set(ids)<={a["id"] for a in current["layout"]["apps"]}:
                        raise ValueError("These icons are not in the layout.")
                    with device_lock:
                        with state_lock:
                            require_current(current)
                            cached={i:state["icons"][i] for i in ids if i in state["icons"]}
                            reference=state["reference"] if body.get("wallpaper") is True else None
                        missing=list(dict.fromkeys(i for i in ids if i not in cached))
                        need_reference=body.get("wallpaper") is True and reference is None
                        fresh={"icons":{},"reference":None,"failed":[]}
                        if missing or need_reference:
                            fresh=asyncio.run(read_visual_assets(current["layout"]["fingerprint"],missing,need_reference,serial=current["serial"]))
                        with state_lock:
                            require_current(current)
                            used=sum(len(v) for v in state["icons"].values())
                            for ident,png in fresh["icons"].items():
                                if ident not in state["icons"] and used+len(png)<=MAX_ICON_CACHE:
                                    state["icons"][ident]=png
                                    used+=len(png)
                            if fresh["reference"]: state["reference"]=fresh["reference"]
                        result={"icons":{**cached,**fresh["icons"]},"reference":reference or fresh["reference"],"failed":fresh["failed"]}
                elif self.path=="/api/snapshot":
                    result={"base64":base64.b64encode(plistlib.dumps(current["raw"],fmt=plistlib.FMT_BINARY)).decode()}
                elif self.path=="/api/move":
                    plan=current["plan"]
                    if not plan or body.get("revision")!=current["revision"]:
                        raise ValueError("The proposal has changed. Reload the window.")
                    result=move_preview(plan,body.get("page"),body.get("from"),body.get("to"))
                    result=store_plan(current,result,current["pinned"],current["preference"],current["revision"])
                elif self.path=="/api/revise":
                    plan=current["plan"]
                    if not plan or body.get("revision")!=current["revision"]:
                        raise ValueError("Create the proposal before changing it.")
                    changes=body.get("changes")
                    if not isinstance(changes,dict) or not changes:
                        raise ValueError("No valid changes.")
                    assignments={a["ref"]:a["category"] for a in plan["classification"]}
                    if not set(changes)<=set(assignments):
                        raise ValueError("You can't change the category of fixed or unknown apps.")
                    assignments.update(changes)
                    manual={a["ref"] for a in plan["classification"] if a["source"]=="Manual"} | set(changes)
                    memory,warning=memory_for(current)
                    result=build_plan(current["layout"],current["pinned"],assignments,plan["strategy"],manual,
                                      favorites=plan.get("favorites",[]),learned=memory["categories"],external=plan["mode"]=="external")
                    result["manual_favorites"]=plan.get("manual_favorites",[] if plan["mode"]=="external" else plan.get("favorites",[]))
                    result["mode"]=plan["mode"]
                    result["requested_mode"]=plan.get("requested_mode",plan["mode"])
                    result["model"]=plan.get("model","qwen3:4b")
                    if "ai_warning" in plan: result["ai_warning"]=plan["ai_warning"]
                    save=None
                    if body.get("remember") is True and current["source"].startswith("iPhone USB"):
                        updates=category_updates(current["layout"],changes)
                        if updates: save=lambda:preferences.update(categories=updates)
                        if len(updates)<len({a["id"] for a in current["layout"]["apps"] if a["ref"] in changes}):
                            result["memory_warning"]="Some corrections could not be remembered."
                    if warning: result["memory_warning"]=warning
                    if plan.get("designed"): result["ai_warning"]="Categories changed, so the pages designed by the AI were replaced with the automatic layout. Create a new prompt to have them designed again."
                    result=store_plan(current,result,current["pinned"],current["preference"],current["revision"],save)
                else:
                    pinned=body.get("pinned",[])
                    favorites=body.get("favorites",[])
                    strategy=body.get("strategy","balanced")
                    # Validate preferences before invoking the model.
                    build_plan(current["layout"],pinned,favorites=favorites,strategy=strategy)
                    manual_favorites=list(dict.fromkeys(favorites))
                    mode=body.get("mode")
                    if mode not in ("offline","ollama","external"): raise ValueError("Unknown method.")
                    preference=body.get("preference","")
                    if not isinstance(preference,str): raise ValueError("Invalid request text.")
                    memory,warning=memory_for(current)
                    assignments=None
                    designed_pages=None
                    ai_warning=None
                    actual_mode=mode
                    model=check_model(body.get("model","qwen3:4b"))
                    if mode=="ollama":
                        try:
                            assignments=ollama_assign(current["layout"],pinned,preference,learned=memory["categories"],model=model)
                        except RuntimeError:
                            actual_mode="offline"
                            ai_warning="Ollama could not finish, so the built-in list was used. Unknown apps stay out of folders."
                    elif mode=="external":
                        external=body.get("external")
                        if isinstance(external,dict) and "capture" not in external and "fingerprint" in external:
                            external=exported_design(current["layout"],pinned,current["capture_id"],external)
                        assignments,suggested=validate_external(current["layout"],pinned,memory["categories"],current["capture_id"],external)
                        favorites=list(dict.fromkeys([*favorites,*suggested]))
                        if "pages" in external:
                            strategy="thematic"
                            designed_pages=external["pages"]
                            if not isinstance(designed_pages,list): raise ValueError("Invalid AI pages.")
                    result=build_plan(current["layout"],pinned,assignments,strategy=strategy,
                                      favorites=favorites,learned=memory["categories"],external=mode=="external",designed_pages=designed_pages)
                    result["manual_favorites"]=manual_favorites
                    result["mode"]=actual_mode
                    result["requested_mode"]=mode
                    result["model"]=model
                    if ai_warning: result["ai_warning"]=ai_warning
                    if warning: result["memory_warning"]=warning
                    save=None
                    if body.get("remember_favorites") is True and mode!="external" and current["source"].startswith("iPhone USB"):
                        apps=[a for a in current["layout"]["apps"] if not a["dock"] and valid_id(a["id"])]
                        visible={a["id"] for a in apps}
                        quick=list(dict.fromkeys(a["id"] for a in apps if a["ref"] in favorites))
                        save=lambda:preferences.update(favorites=quick,visible_ids=visible)
                    result=store_plan(current,result,pinned,preference,current["revision"],save)
            else:
                self.respond({"error":"Unknown function."},404); return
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
                    return subprocess.Popen([str(edge),f"--app={url}",f"--user-data-dir={profile}","--no-first-run"])
                except OSError:
                    pass
    webbrowser.open(url)

def notify(text):
    """The packaged app has no terminal, so important messages need a dialog."""
    if FROZEN and sys.platform=="win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,text,"HomePilot",0x40)
    else: print(text,flush=True)

def self_test():
    """Used on the packaged app: every module needed to talk to an iPhone must load."""
    from importlib import import_module
    for name in ("lockdown","usbmux","services.springboard","services.installation_proxy"):
        import_module("pymobiledevice3."+name)
    asyncio.run(discover())
    return 0 if all((WEB/f).is_file() for f in ("index.html","app.js","style.css","icon.png")) else 1

def should_quit(silent_for,window_closed,is_applying):
    """An open window checks in every few seconds; a minimized one may do so rarely."""
    if is_applying: return False
    return silent_for>(90 if window_closed else 600)

def stop_with_window(server,window):
    """Packaged app only: there is no terminal to close, so end with the window."""
    global last_seen
    previous=time.monotonic()
    while True:
        time.sleep(5)
        now=time.monotonic()
        if now-previous>30: last_seen=now  # the PC was asleep
        previous=now
        if should_quit(now-last_seen,window is not None and window.poll() is not None,applying):
            server.shutdown(); return

class LocalServer(ThreadingHTTPServer):
    # On Windows, prevent a second process from binding the same local port.
    allow_reuse_address=sys.platform!="win32"
    def server_bind(self):
        if sys.platform=="win32" and hasattr(socket,"SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

def main(argv=None):
    parser=argparse.ArgumentParser(description="HomePilot, iPhone Home Screen organizer.")
    parser.add_argument("--port",type=int,default=DEFAULT_PORT)
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--diagnose",action="store_true")
    parser.add_argument("--self-test",action="store_true",help="check that the USB libraries are included")
    args=parser.parse_args(argv)
    if not 1<=args.port<=65535: parser.error("Invalid port.")
    url=service_url(args.port)
    if args.self_test: return self_test()
    if args.diagnose:
        health=probe(args.port)
        notify("\n".join((f"HomePilot {__version__}",f"Address: {url}",
            "Service: "+("running, version "+health["version"] if health else "not running"),
            "USB detection: "+json.dumps(asyncio.run(discover())))))
        return 0
    try:
        server=LocalServer(("127.0.0.1",args.port),Handler)
    except OSError:
        existing=probe(args.port)
        if existing and existing["version"]==__version__:
            print(startup_message(args.port,existing),flush=True)
            if not args.no_browser: open_desktop(url)
            return 0
        notify(startup_message(args.port,existing))
        return 1
    with server:
        print("HomePilot "+__version__+" · "+url,flush=True)
        print("Keep this window open while you use HomePilot. Press Ctrl+C to stop.",flush=True)
        window=None
        if not args.no_browser:
            try: window=open_desktop(url)
            except Exception: notify("Could not open the window. Open this address in your browser: "+url)
            if FROZEN: threading.Thread(target=stop_with_window,args=(server,window),daemon=True).start()
        try: server.serve_forever()
        except KeyboardInterrupt: pass
    print("HomePilot stopped.",flush=True)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
