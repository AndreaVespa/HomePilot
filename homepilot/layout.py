"""Read-only interpretation of the SpringBoard legacy icon layout."""
from collections import Counter
import hashlib
import plistlib
from .visual import make_visual

def parse_layout(raw):
    if not isinstance(raw, list) or not raw or any(not isinstance(page, list) for page in raw):
        raise ValueError("Formato SpringBoard sconosciuto: atteso [dock, pagina 1, …].")
    apps, protected = [], []
    def walk(items, location, is_dock, path, inside_folder=False):
        for i, item in enumerate(items):
            pos = path + [i]
            ref = ".".join(map(str,pos))
            if not isinstance(item, dict):
                protected.append({"name": "Slot / elemento non interpretato", "location": location, "ref": ref})
                continue
            name = str(item.get("displayName") or item.get("displayIdentifier") or item.get("bundleIdentifier") or "Elemento speciale")
            if item.get("listType") == "folder" and not is_dock and not inside_folder and isinstance(item.get("iconLists"), list) and all(isinstance(p,list) for p in item["iconLists"]):
                for j, fp in enumerate(item["iconLists"]):
                    walk(fp, f"{location} / {name} · {j+1}", False, pos+[j], True)
                continue
            display = item.get("displayIdentifier")
            bundle = item.get("bundleIdentifier")
            kind = item.get("listType", "application")
            if (isinstance(display,str) and display and
                (bundle is None or bundle == display) and
                kind in ("application","app",None) and
                not any(k in item for k in ("iconLists","widget","widgetIdentifier","userSelectedElementIdentifier","webClipIdentifier","iconSize"))
                and item.get("iconType", "application") in ("application","app",None)):
                apps.append({"ref": ref,"id": display,"name": name,"location":location,"dock":is_dock})
            else:
                protected.append({"name":name,"location":location,"ref":ref})
    for i, page in enumerate(raw):
        walk(page, "Dock" if i == 0 else f"Pagina {i}", i == 0, [i])
    # Repeated bundle IDs cannot safely be treated as unique installed apps; keep every occurrence identifiable.
    counts = Counter(app["id"] for app in apps)
    for app in apps:
        app["duplicate"] = counts[app["id"]] > 1
    return {"apps":apps,"protected":protected,"pages":len(raw)-1,
            "visual":make_visual(raw,apps,protected),
            "fingerprint":hashlib.sha256(plistlib.dumps(raw,fmt=plistlib.FMT_BINARY)).hexdigest()}
