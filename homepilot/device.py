"""Only the explicit USB read path is exposed. No layout writes."""
import asyncio

async def read_usb(serial=None, *, return_serial=False):
    try:
        from pymobiledevice3.lockdown import create_using_usbmux
        from pymobiledevice3.services.springboard import SpringBoardServicesService
        from pymobiledevice3.usbmux import list_devices
    except ImportError as exc:
        raise RuntimeError("USB support is missing. Download HomePilot again, or run Start-HomePilot.cmd if you use the source code.") from exc

    async def read():
        try:
            devices = await list_devices()
        except Exception as exc:
            raise RuntimeError("Can't reach the Apple USB service. Open Apple Devices and check that it sees your iPhone.") from exc
        usb = [d for d in devices if d.connection_type == "USB"]
        if not usb:
            raise RuntimeError("No iPhone found over USB. Connect and unlock it, then check Apple Devices.")
        if len(usb) != 1 and not serial:
            raise RuntimeError("Connect only one iPhone at a time.")
        target = serial or usb[0].serial
        if not any(d.serial == target for d in usb):
            raise RuntimeError("The selected USB device was not found.")
        try:
            client = await create_using_usbmux(serial=target, connection_type="USB", pair_timeout=30)
        except Exception as exc:
            raise RuntimeError("iPhone found, but it is not trusted yet. Unlock it, tap ‘Trust This Computer’ and try again.") from exc
        try:
            async with client:
                async with SpringBoardServicesService(lockdown=client) as service:
                    raw = await service.get_icon_state(format_version="2")
        except Exception as exc:
            raise RuntimeError("Connected to the iPhone, but its Home Screen could not be read. Keep it unlocked and try again.") from exc
        return (raw,target) if return_serial else raw
    try:
        return await asyncio.wait_for(read(), timeout=45)
    except TimeoutError as exc:
        raise RuntimeError("The iPhone did not answer in time. Unlock it, trust this computer and try again.") from exc

async def read_visual_assets(fingerprint, ids, wallpaper=False, *, serial=None):
    """Read icons and an optional separate Apple Home preview (never a backdrop)."""
    import base64
    from .layout import parse_layout
    from pymobiledevice3.lockdown import create_using_usbmux
    from pymobiledevice3.services.springboard import SpringBoardServicesService
    from pymobiledevice3.usbmux import list_devices
    if len(ids)>24 or any(not isinstance(i,str) for i in ids):
        raise ValueError("24 icons per request at most.")
    def encode(data,limit):
        if not isinstance(data,bytes) or not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data)>limit:
            return None
        return base64.b64encode(data).decode("ascii")
    async def work():
        devices=[d for d in await list_devices() if d.connection_type=="USB"]
        if serial is not None:
            matches=[d for d in devices if d.serial==serial]
            if len(matches)!=1:
                raise RuntimeError("This iPhone is no longer connected. Reconnect the same one, or read the Home Screen again.")
            target=matches[0]
        else:
            if len(devices)!=1:
                raise RuntimeError("To load icons, connect only one iPhone.")
            target=devices[0]
        client=await create_using_usbmux(serial=target.serial,connection_type="USB",pair_timeout=15)
        result={"icons":{},"reference":None,"failed":[]}
        async with client:
            # Verify layout before requesting any asset.
            async with SpringBoardServicesService(lockdown=client) as service:
                raw=await service.get_icon_state(format_version="2")
                current=parse_layout(raw)
                if current["fingerprint"]!=fingerprint:
                    raise ValueError("The Home Screen has changed. Read it again before loading icons.")
                known={a["id"] for a in current["apps"]}
                if not set(ids)<=known: raise ValueError("These icons are not in the layout.")
            # Recover from an isolated error by creating a fresh service for the next icon.
            # A single missing app must not prevent later icons from being loaded.
            index=0
            while index<len(ids):
                try:
                    async with SpringBoardServicesService(lockdown=client) as service:
                        while index<len(ids):
                            ident=ids[index]
                            index+=1
                            try:
                                data=await asyncio.wait_for(service.get_icon_pngdata(ident),4)
                                image=encode(data,1_500_000)
                                if image: result["icons"][ident]=image
                                else: result["failed"].append(ident)
                            except Exception:
                                result["failed"].append(ident)
                                break
                except Exception:
                    result["failed"].extend(i for i in ids[index:] if i not in result["failed"])
                    break
            if wallpaper:
                try:
                    async with SpringBoardServicesService(lockdown=client) as service:
                        data=await asyncio.wait_for(service.get_wallpaper_preview_image("homescreen"),6)
                        # Some iOS builds return a composite screenshot, already with icons.
                        result["reference"]=encode(data,8_000_000)
                except Exception:
                    pass
        return result
    try:
        return await asyncio.wait_for(work(),timeout=125)
    except TimeoutError as exc:
        raise RuntimeError("Loading icons took too long. The layout is still available.") from exc
