"""Small, explicit, local preferences. Never store captures, images or device IDs."""
import json
import os
from pathlib import Path
import tempfile
import threading
from .planner import CATEGORIES, LEGACY_CATEGORIES

MAX_BYTES=512*1024
MAX_ENTRIES=2000

def default_path():
    root=Path(os.environ["LOCALAPPDATA"]) if os.environ.get("LOCALAPPDATA") else Path.home()/".local"/"share"
    return root/"HomePilot"/"preferences.json"

def empty():
    return {"version":1,"categories":{},"favorites":[]}

def valid_id(value):
    return isinstance(value,str) and 0<len(value)<=255 and all(c.isalnum() or c in ".-_" for c in value)

def validate(data):
    if not isinstance(data,dict) or data.get("version")!=1:
        raise ValueError("Invalid preferences file.")
    categories,favorites=data.get("categories"),data.get("favorites")
    if isinstance(categories,dict):
        categories={k:LEGACY_CATEGORIES.get(v,v) if isinstance(v,str) else v for k,v in categories.items()}
    if (not isinstance(categories,dict) or len(categories)>MAX_ENTRIES or
        any(not valid_id(k) or v not in CATEGORIES for k,v in categories.items()) or
        not isinstance(favorites,list) or len(favorites)>MAX_ENTRIES or
        any(not valid_id(k) for k in favorites)):
        raise ValueError("Invalid preferences.")
    return {"version":1,"categories":dict(categories),"favorites":list(dict.fromkeys(favorites))}

class Preferences:
    def __init__(self,path=None):
        self.path=Path(path) if path is not None else default_path()
        self.lock=threading.RLock()

    def read(self):
        with self.lock:
            try:
                with self.path.open("rb") as f: raw=f.read(MAX_BYTES+1)
            except FileNotFoundError:
                return empty()
            except OSError as exc:
                raise RuntimeError("Can't read the saved preferences.") from exc
            try:
                if len(raw)>MAX_BYTES: raise ValueError()
                return validate(json.loads(raw))
            except (ValueError,TypeError) as exc:
                raise RuntimeError("The saved preferences are damaged. Use Clear saved data to start over.") from exc

    def _write(self,data):
        data=validate(data)
        raw=json.dumps(data,ensure_ascii=False,indent=2).encode("utf-8")
        if len(raw)>MAX_BYTES: raise ValueError("Saved preferences are too large.")
        temp=None
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False) as f:
                temp=Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
            os.replace(temp,self.path)
        except OSError as exc:
            raise RuntimeError("Can't save the preferences.") from exc
        finally:
            if temp is not None:
                try: temp.unlink(missing_ok=True)
                except OSError: pass
        return data

    def update(self, *, categories=None, favorites=None, visible_ids=None):
        with self.lock:
            data=self.read()
            if categories: data["categories"].update(categories)
            if favorites is not None:
                # A different phone or partially acquired inventory should not
                # erase settings for apps that are not visible in this capture.
                remaining=[i for i in data["favorites"] if i not in (visible_ids or set())]
                data["favorites"]=remaining+list(favorites)
            return self._write(data)

    def reset(self):
        with self.lock:
            return self._write(empty())
