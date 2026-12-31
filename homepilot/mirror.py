"""Client for the documented, user-enabled iPhoneMirror loopback API.

No discovery of credentials, remote URLs, background input or automatic retries.
The API key is held only in this process. A dispatched gesture is not proof of effect.
"""
import base64
import json
import secrets
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

MAX_PNG=12*1024*1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise RuntimeError("Redirect del servizio mirroring rifiutato.")

class MirrorClient:
    def __init__(self,port,key):
        if type(port) is not int or not 1<=port<=65535:
            raise ValueError("Porta locale non valida.")
        if not isinstance(key,str) or not 1<=len(key)<=512 or any(ord(c)<33 or ord(c)>126 for c in key):
            raise ValueError("Inserisci la chiave locale di iPhoneMirror.")
        self.base=f"http://127.0.0.1:{port}/api/v1"
        self.key=key
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())

    def request(self,path,payload=None,lease=None,png=False):
        headers={"X-API-Key":self.key,"Accept":"image/png" if png else "application/json"}
        data=None
        if payload is not None:
            data=json.dumps(payload).encode();headers["Content-Type"]="application/json"
        if lease: headers["X-Control-Session"]=lease
        req=urllib.request.Request(self.base+path,data=data,headers=headers)
        try:
            with self.opener.open(req,timeout=12) as response:
                limit=MAX_PNG if png else 2*1024*1024
                raw=response.read(limit+1)
                if len(raw)>limit: raise RuntimeError("Risposta mirroring troppo grande.")
                if "/input/" in path and response.status!=202:
                    raise RuntimeError("Il servizio non ha confermato il dispatch; verifica il telefono senza riprovare automaticamente.")
                if png:
                    if response.headers.get_content_type()!="image/png": raise RuntimeError("Frame non PNG.")
                    return raw,response.headers.get("X-Screenshot-Geometry-Version")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            code=exc.code
            if code in (401,403): message="Chiave o permessi iPhoneMirror non validi."
            elif code in (404,501): message="Endpoint non disponibile: verifica la versione e la documentazione API locale."
            elif code in (409,422): message="Controllo non disponibile o geometria cambiata. Aggiorna il fotogramma."
            elif code in (429,503): message="Mirroring occupato o senza frame. Verifica che la cattura sia attiva."
            else: message=f"Errore API mirroring HTTP {code}."
            raise RuntimeError(message) from exc
        except (OSError,ValueError) as exc:
            raise RuntimeError("API iPhoneMirror non raggiungibile o risposta non valida. Verifica applicazione, porta e cattura.") from exc

def png_dimensions(raw):
    if len(raw)<24 or raw[:8]!=b"\x89PNG\r\n\x1a\n" or raw[12:16]!=b"IHDR":
        raise RuntimeError("Frame PNG non valido.")
    width,height=struct.unpack(">II",raw[16:24])
    if not (1<=width<=8192 and 1<=height<=8192): raise RuntimeError("Dimensioni non valide.")
    return width,height

class MirrorSession:
    def __init__(self):
        self.lock=threading.Lock()
        self.client=None
        self.devices={}
        self.selected=None
        self.frame_data=None

    def connect(self,port,key):
        with self.lock:
            self.client=None;self.devices={};self.selected=None;self.frame_data=None
            client=MirrorClient(port,key)
            listing=client.request("/devices")
            rows=listing.get("devices") if isinstance(listing,dict) else None
            if not isinstance(rows,list): raise RuntimeError("Elenco dispositivi non valido.")
            devices={}
            for row in rows:
                if not isinstance(row,dict): continue
                ident=row.get("id")
                if not isinstance(ident,str) or not 1<=len(ident)<=512: continue
                devices[ident]={"id":ident,"name":str(row.get("name") or row.get("displayName") or "Dispositivo")[:120],
                                "connection":str(row.get("connection") or "")[:30]}
            self.client=client;self.devices=devices
            return {"devices":list(devices.values())}

    def disconnect(self):
        with self.lock:
            self.client=None;self.devices={};self.selected=None;self.frame_data=None
        return {"ok":True}

    def select(self,ident):
        with self.lock:
            if not self.client or not isinstance(ident,str) or ident not in self.devices:
                raise ValueError("Seleziona un dispositivo dall'elenco iPhoneMirror.")
            self.selected=ident;self.frame_data=None
            return {"selected":self.devices[ident]}

    def path(self):
        if not self.client or not self.selected: raise ValueError("Collega e seleziona un dispositivo in iPhoneMirror.")
        return "/devices/"+urllib.parse.quote(self.selected,safe="")

    def frame(self):
        with self.lock:
            path=self.path()
            self.frame_data=None
            raw,version=self.client.request(path+"/screenshot",png=True)
            width,height=png_dimensions(raw)
            token=secrets.token_urlsafe(16)
            self.frame_data={"token":token,"at":time.monotonic(),"geometry":version,"width":width,"height":height}
            return {"png":base64.b64encode(raw).decode(),"width":width,"height":height,"token":token,"control":bool(version)}

    def gesture(self,body):
        with self.lock:
            path=self.path()
            frame=self.frame_data
            if body.get("confirm") is not True: raise ValueError("Conferma esplicitamente il gesto.")
            if not frame or body.get("frame")!=frame["token"] or time.monotonic()-frame["at"]>25:
                raise ValueError("Fotogramma non più attuale. Acquisiscine uno nuovo.")
            if not frame["geometry"]: raise ValueError("Geometria non disponibile: controllo disattivato.")
            kind=body.get("kind")
            if kind not in ("tap","long-press","swipe","drag"): raise ValueError("Gesto non valido.")
            def point(x,y):
                if type(x) is not int or type(y) is not int or not (0<=x<frame["width"] and 0<=y<frame["height"]):
                    raise ValueError("Punto fuori dal fotogramma.")
                return x,y
            x,y=point(body.get("x"),body.get("y"))
            payload={"x":x,"y":y}
            if kind=="long-press": payload["duration"]=1.2
            if kind in ("swipe","drag"):
                x2,y2=point(body.get("x2"),body.get("y2"))
                if kind=="swipe": payload={"x1":x,"y1":y,"x2":x2,"y2":y2,"duration":0.9}
                else:
                    # For a Home already in edit mode, hold, move, then dwell.
                    kind="touch-path"
                    payload={"points":[{"x":x,"y":y},{"x":x,"y":y},{"x":x2,"y":y2},{"x":x2,"y":y2}],"duration":2.4}
            # Consume token before any dispatch attempt. Never automatically repeat.
            self.frame_data=None
            status=self.client.request(path+"/status")
            geometry=status.get("geometry",{})
            if (str(geometry.get("version"))!=str(frame["geometry"]) or
                geometry.get("width")!=frame["width"] or geometry.get("height")!=frame["height"]):
                raise ValueError("Geometria cambiata. Aggiorna il fotogramma.")
            payload["geometryVersion"]=geometry["version"]
            lease=self.client.request(path+"/control/acquire",{"durationSeconds":15})
            token=lease.get("sessionToken")
            if not isinstance(token,str) or not token: raise RuntimeError("Lease di controllo non disponibile.")
            try:
                self.client.request(path+"/input/"+kind,payload,lease=token)
            finally:
                try: self.client.request(path+"/control/release",{},lease=token)
                except RuntimeError: pass # lease expires; never retry the gesture
            return {"dispatched":True,"message":"Gesto inviato. Controlla il risultato nel fotogramma successivo."}
