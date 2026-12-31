"""Read-only interpretation of the SpringBoard legacy icon layout."""
from collections import Counter
import hashlib
import re
import plistlib
from .visual import make_visual

WIDGET_SIZES={"small":(2,2),"medium":(4,2),"large":(4,4)}
def widget_metadata(item):
    if not isinstance(item,dict): return None
    if not (item.get("widgetIdentifier") or item.get("elementType") in ("widget","widgetStack") or item.get("listType") in ("widget","widgetStack")):
        return None
    size=item.get("gridSize")
    if not isinstance(size,str) or size not in WIDGET_SIZES: return None
    columns,rows=WIDGET_SIZES[size]
    return {"size":size,"columns":columns,"rows":rows}

UUID=re.compile(r"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$",re.I)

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
            identifier=bundle if isinstance(bundle,str) and bundle else display
            if (isinstance(identifier,str) and identifier and not UUID.fullmatch(identifier) and
                (bundle is None or display is None or bundle == display or (isinstance(display,str) and UUID.fullmatch(display) and bool(item.get("displayName")))) and
                kind in ("application","app",None) and
                not any(k in item for k in ("iconLists","widget","widgetIdentifier","userSelectedElementIdentifier","webClipIdentifier","webClipURL","iconSize"))
                and item.get("iconType", "application") in ("application","app",None)
                and item.get("elementType") not in ("widget","widgetStack","webClip")):
                apps.append({"ref": ref,"id": identifier,"name": name if not UUID.fullmatch(name) else identifier,"location":location,"dock":is_dock})
            else:
                # UUIDs alone do not describe an actionable app. Preserve the entry without a cryptic label.
                special_name="Elemento protetto" if UUID.fullmatch(name) else name
                if item.get("widgetIdentifier") or kind in ("widget","widgetStack") or item.get("elementType") in ("widget","widgetStack"):
                    special_name=str(item.get("displayName") or "Widget")
                entry={"name":special_name,"location":location,"ref":ref}
                widget=widget_metadata(item)
                if widget and not is_dock and not inside_folder: entry["widget"]=widget
                protected.append(entry)
    for i, page in enumerate(raw):
        walk(page, "Dock" if i == 0 else f"Pagina {i}", i == 0, [i])
    # Repeated bundle IDs cannot safely be treated as unique installed apps; keep every occurrence identifiable.
    counts = Counter(app["id"] for app in apps)
    for app in apps:
        app["duplicate"] = counts[app["id"]] > 1
    return {"apps":apps,"protected":protected,"pages":len(raw)-1,
            "visual":make_visual(raw,apps,protected),
            "fingerprint":hashlib.sha256(plistlib.dumps(raw,fmt=plistlib.FMT_BINARY)).hexdigest()}
