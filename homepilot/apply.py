"""Experimental, explicit USB layout transaction.

Uses SpringBoard's root archive (not the legacy list). Protocol notes:
https://github.com/kats1123/homescreen-mcp#why-other-tools-dump-app-library-apps-onto-your-home-screen
https://github.com/YakupEmreYerli/IconShuffle/blob/main/CONTRIBUTING.md
No uninstalls, settings/credential changes, or blind write retries.
"""
import asyncio
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import plistlib
import secrets
import tempfile
from .layout import parse_layout, UUID
from .preferences import default_path, valid_id

LIMIT=24
def widget(item):
    return isinstance(item,dict) and (
        "gridSize" in item or "elements" in item or item.get("iconType")=="custom"
        or item.get("elementType") in ("widget","widgetStack") or item.get("listType") in ("widget","widgetStack")
        or bool(item.get("widgetIdentifier")))

def folder(item):
    return isinstance(item,dict) and item.get("listType")=="folder"

def raw_at(raw,ref):
    p=[int(n) for n in ref.split(".")]
    if len(p)==2:return raw[p[0]][p[1]]
    if len(p)==4:return raw[p[0]][p[1]]["iconLists"][p[2]][p[3]]
    raise ValueError("Invalid reference for writing.")

def leaf_id(item):
    if isinstance(item,str) and item:return item
    if not isinstance(item,dict):raise ValueError("A special item has no identifier. Nothing was written.")
    display=item.get("displayIdentifier")
    bundle=item.get("bundleIdentifier")
    if item.get("iconType")=="webClip" or item.get("elementType")=="webClip" or "webClipURL" in item or item.get("webClipIdentifier"):
        ident=item.get("webClipIdentifier") or display
    elif isinstance(display,str) and UUID.fullmatch(display) and isinstance(bundle,str) and not UUID.fullmatch(bundle):
        ident=bundle
    else:ident=display or bundle
    if not isinstance(ident,str) or not valid_id(ident) or UUID.fullmatch(ident):
        raise ValueError("A special item was not recognized. Nothing was written to the iPhone.")
    return ident

def encode_item(item):
    if widget(item):
        out=deepcopy(item)
        if out.get("iconLists")==[]:out.pop("iconLists")
        if not out.get("uniqueIdentifier") and out.get("userSelectedElementIdentifier") and not out.get("elements"):
            out["uniqueIdentifier"]=out["userSelectedElementIdentifier"]
        # A single configured widget without an identifiable instance cannot be safely reimported.
        if not (out.get("uniqueIdentifier") or out.get("elements") or out.get("widgetIdentifier") or out.get("displayIdentifier")):
            raise ValueError("A widget has no usable identifier. Nothing was written.")
        if out.get("iconLists"):raise ValueError("Unsupported widget structure.")
        return out
    if folder(item):
        out=deepcopy(item);pages=out.get("iconLists")
        if not isinstance(pages,list) or not pages or any(not isinstance(p,list) or not 1<=len(p)<=9 for p in pages):
            raise ValueError("Unsupported folder structure.")
        if any(widget(c) or folder(c) for p in pages for c in p):
            raise ValueError("A folder contains unsupported special items.")
        out["iconLists"]=[[encode_item(c) for c in p] for p in pages]
        return out
    return leaf_id(item)

def visible_ids(raw):
    """Only leaf apps/web clips, never widget container bundles."""
    seen=set()
    def descend(item):
        if item is None:return
        if folder(item):
            for page in item["iconLists"]:
                for child in page:descend(child)
        elif not widget(item):seen.add(leaf_id(item))
    for page in raw:
        for item in page:descend(item)
    return seen

def footprint(item):
    if not widget(item):return 1
    sz=str(item.get("gridSize","")).lower()
    value={"small":4,"medium":8,"large":16}.get(sz)
    if value is None:raise ValueError("A widget has an unknown size. Nothing was written.")
    return value

def clean(raw):
    if not isinstance(raw,list) or not raw or any(not isinstance(p,list) for p in raw):
        raise ValueError("Unknown Home Screen format.")
    out=[[deepcopy(x) for x in p if x is not None] for p in raw]
    while len(out)>1 and not out[-1]:out.pop()
    if len(out)==1:out.append([])
    if len(out[0])>4 or any(widget(x) or folder(x) for x in out[0]):
        raise ValueError("The Dock does not fit the iPhone grid.")
    for page in out[1:]:
        if sum(footprint(x) for x in page)>LIMIT:raise ValueError("A page has more than the 24 cells an iPhone page can hold.")
    return out

def make_archive(raw,installed):
    raw=clean(raw)
    if not isinstance(installed,dict) or not installed:
        raise ValueError("The list of installed apps is not available. Nothing was written.")
    # InstallationProxy's Any lookup includes hidden/system applications and placeholders.
    ids={b for b,a in installed.items() if valid_id(b) and isinstance(a,dict) and a.get("ApplicationType") in ("User","System")}
    visible=visible_ids(raw)
    normal={a["id"] for a in parse_layout(raw)["apps"]}
    if not ids or not normal<=ids:
        raise ValueError("The list of installed apps is incomplete. Nothing was written.")
    return {"buttonBar":[encode_item(x) for x in raw[0]],
            "iconLists":[[encode_item(x) for x in p] for p in raw[1:]],
            "ignored":sorted(ids-visible)}

def build_target(raw,plan):
    layout=parse_layout(raw)
    if plan.get("fingerprint")!=layout["fingerprint"]:raise ValueError("The proposal does not match the layout that was read.")
    expected=Counter(a["ref"] for a in layout["apps"]+layout["protected"])
    original={a["ref"]:a for a in layout["apps"]+layout["protected"]}
    seen=Counter()
    def item(node):
        kind=node["kind"];ref=node["ref"]
        if kind=="folder":
            children=[[item(c) for c in p if c] for p in node["pages"]]
            if ref.startswith("suggested-"):
                return {"listType":"folder","displayName":node["name"],"iconLists":children}
            src=deepcopy(raw_at(raw,ref));src["iconLists"]=children
            return src
        if ref not in original:raise ValueError("An item does not belong to the layout that was read.")
        seen[ref]+=1
        src=deepcopy(raw_at(raw,ref))
        if kind=="protected" and src is None:return None
        return src
    visual=plan["visual"]
    target=[[item(n) for n in visual["dock"] if n]]
    target.extend([[item(n) for n in page if n] for page in visual["pages"]])
    if target[0]!=raw[0]:raise ValueError("The original Dock is not preserved.")
    # The preview deliberately lists non-renderable elements separately. Keep every
    # such occurrence, grouped by the page it came from, rather than deleting it.
    special=defaultdict(list)
    for n in visual.get("deferred",[]):
        x=item(n)
        if x is not None:special[int(n["ref"].split(".")[0])].append(x)
    target.extend(special[p] for p in sorted(special))
    if seen!=expected:raise ValueError("Some apps or items are missing or duplicated. Nothing was written.")
    # A blank intermediate page would be compacted by iOS, changing anchored indices.
    if any(not p for p in target[1:-1]):raise ValueError("There is an empty page in the middle. Create the proposal again.")
    return clean(target),len(special)

def signature(raw):
    """Verify ordered occurrences, folders/pages and reported widget identity."""
    def node(x):
        if folder(x):
            return ("folder",str(x.get("displayName") or x.get("defaultDisplayName") or ""),tuple(tuple(node(c) for c in p) for p in x["iconLists"] if p))
        if widget(x):
            parts=x.get("elements") or [x]
            return ("widget",str(x.get("gridSize","")).lower(),tuple(
                (str(z.get("containerBundleIdentifier") or z.get("bundleIdentifier") or ""),str(z.get("widgetIdentifier") or z.get("displayIdentifier") or ""))
                for z in parts if isinstance(z,dict)))
        return ("leaf",leaf_id(x))
    return tuple(tuple(node(x) for x in p) for p in clean(raw))

class UsbTransport:
    def __init__(self,serial):
        if not serial:raise ValueError("The same iPhone that was read is required.")
        self.serial=serial
    async def _client(self):
        from pymobiledevice3.lockdown import create_using_usbmux
        from pymobiledevice3.usbmux import list_devices
        connected=await list_devices()
        if not any(d.connection_type=="USB" and d.serial==self.serial for d in connected):
            raise RuntimeError("That iPhone is not connected over USB.")
        return await create_using_usbmux(serial=self.serial,connection_type="USB",pair_timeout=15)
    async def inspect(self):
        from pymobiledevice3.services.springboard import SpringBoardServicesService
        from pymobiledevice3.services.installation_proxy import InstallationProxyService
        async with await self._client() as client:
            info=client.all_values
            if not str(info.get("ProductType","")).startswith("iPhone"):raise ValueError("Applying a layout only works on an iPhone.")
            async with SpringBoardServicesService(lockdown=client) as sb:raw=await sb.get_icon_state(format_version="2")
            async with InstallationProxyService(lockdown=client) as ip:
                installed=await ip.get_apps(application_type="Any",calculate_sizes=False,show_placeholders=True)
            return raw,installed
    async def read(self):
        from pymobiledevice3.services.springboard import SpringBoardServicesService
        async with await self._client() as client:
            async with SpringBoardServicesService(lockdown=client) as sb:return await sb.get_icon_state(format_version="2")
    async def send(self,archive):
        from pymobiledevice3.services.springboard import SpringBoardServicesService
        if not isinstance(archive,dict) or set(archive)!={"buttonBar","iconLists","ignored"}:
            raise ValueError("Unsafe format refused.")
        async with await self._client() as client:
            async with SpringBoardServicesService(lockdown=client) as sb:
                await sb.service.send_plist({"command":"setIconState","iconState":archive})
                # Do not wait forever for a reply or infer success from transport.
                await asyncio.sleep(.8)

class BackupStore:
    def __init__(self,root=None):self.root=Path(root) if root else default_path().parent/"backups"
    def directory(self,serial):return self.root/hashlib.sha256(serial.encode()).hexdigest()[:32]
    def save(self,serial,raw,archive):
        directory=self.directory(serial);directory.mkdir(parents=True,exist_ok=True)
        name=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(4)+".plist"
        data=plistlib.dumps({"version":1,"raw":raw,"archive":archive},fmt=plistlib.FMT_BINARY)
        temp=None
        try:
            with tempfile.NamedTemporaryFile(dir=directory,delete=False) as file:
                temp=Path(file.name);file.write(data);file.flush();os.fsync(file.fileno())
            os.replace(temp,directory/name)
        finally:
            if temp:temp.unlink(missing_ok=True)
        return name
    def latest(self,serial):
        files=sorted(self.directory(serial).glob("*.plist"),key=lambda p:p.stat().st_mtime_ns)
        if not files:return None
        return files[-1]
    def load_latest(self,serial):
        file=self.latest(serial)
        if not file:raise ValueError("There is no backup for this iPhone.")
        value=plistlib.loads(file.read_bytes())
        if value.get("version")!=1:raise ValueError("This backup is not compatible.")
        return value

async def execute(serial,raw,plan,*,transport=None,backups=None,restore=False,delay=1.5):
    """One dispatch at most. A success is two consecutive matching live reads."""
    transport=transport or UsbTransport(serial);backups=backups or BackupStore()
    fresh,installed=await asyncio.wait_for(transport.inspect(),60)
    if parse_layout(fresh)["fingerprint"]!=parse_layout(raw)["fingerprint"] and not restore:
        raise ValueError("The Home Screen changed after it was read. Read it again before applying.")
    original_archive=make_archive(fresh,installed)
    if restore:
        backup=backups.load_latest(serial)
        target=clean(backup["raw"]);extra=0
    else:target,extra=build_target(fresh,plan)
    archive=make_archive(target,installed)
    expected=signature(target)
    if signature(fresh)==expected:
        return {"match":True,"status":"unchanged","message":"The iPhone already has this layout.","extra_pages":extra}
    # Persist original before any action; read again to detect changes during preparation.
    backup_name=backups.save(serial,fresh,original_archive)
    check=await asyncio.wait_for(transport.read(),45)
    if parse_layout(check)["fingerprint"]!=parse_layout(fresh)["fingerprint"]:
        raise ValueError("The Home Screen changed while preparing. Nothing was written.")
    error=None
    try:await asyncio.wait_for(transport.send(archive),15)
    except Exception as exc:error=type(exc).__name__
    matched=0;last=None
    for _ in range(5):
        await asyncio.sleep(delay)
        try:
            last=await asyncio.wait_for(transport.read(),20)
            matched=matched+1 if signature(last)==expected else 0
            if matched==2:
                return {"match":True,"status":"verified","backup":backup_name,"extra_pages":extra,
                        "message":"Layout applied and read back twice. The order matches. Gaps, hidden pages and widget settings can't be checked."}
        except Exception:matched=0
    return {"match":False,"status":"unverified","backup":backup_name,"extra_pages":extra,
            "message":"The new layout could not be confirmed. HomePilot will not try again by itself. Look at your iPhone: you can restore the backup if needed.",
            "transport_error":error or ""}
