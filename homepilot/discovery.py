"""Read-only device detection, independent of pairing/Lockdown."""
import asyncio
import platform
import plistlib
import struct
from importlib.metadata import PackageNotFoundError, version

MAX_PAYLOAD = 4 * 1024 * 1024

async def windows_mux_probe():
    """Use the Windows Apple Mobile Device Service ListDevices protocol."""
    writer = None
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", 27015), 3)
        data = plistlib.dumps({"MessageType":"ListDevices","ClientVersionString":"HomePilot","ProgName":"HomePilot"})
        writer.write(struct.pack("<IIII",len(data)+16,1,8,1)+data)
        await asyncio.wait_for(writer.drain(), 3)
        head = await asyncio.wait_for(reader.readexactly(16), 3)
        size, ver, msg, tag = struct.unpack("<IIII",head)
        if not (16 < size <= MAX_PAYLOAD+16 and ver == 1 and msg == 8 and tag == 1):
            raise ValueError("Invalid USBMux response.")
        response = plistlib.loads(await asyncio.wait_for(reader.readexactly(size-16),3))
        if not isinstance(response,dict) or not isinstance(response.get("DeviceList"),list):
            raise ValueError("Missing ListDevices response.")
        return [str(d.get("Properties",{}).get("ConnectionType","Unknown")) for d in response["DeviceList"] if isinstance(d,dict) and isinstance(d.get("Properties"),dict)]
    finally:
        if writer:
            writer.close()
            try: await asyncio.wait_for(writer.wait_closed(),1)
            except (OSError,TimeoutError): pass

async def sdk_probe():
    from pymobiledevice3.usbmux import list_devices
    return [d.connection_type for d in await asyncio.wait_for(list_devices(),8)]

async def discover():
    """Report transport counts only. No identifiers, personal data or pairing."""
    try: dependency = version("pymobiledevice3")
    except PackageNotFoundError: dependency = None
    result = {"dependency":dependency,"usb":0,"network":0,"unknown":0,"transport":"USBMux","ok":False}
    try:
        if platform.system()=="Windows":
            try:
                connections = await windows_mux_probe()
                result["method"]="Apple USBMux"
            except Exception:
                if not dependency: raise
                connections = await sdk_probe()
                result["method"]="SDK USBMux"
        else:
            connections = await sdk_probe()
            result["method"]="SDK USBMux"
        result.update(
            usb=sum(c.casefold()=="usb" for c in connections),
            network=sum(c.casefold()=="network" for c in connections),
            unknown=sum(c.casefold() not in ("usb","network") for c in connections),
            ok=True
        )
    except Exception as exc:
        # Keep detailed error classes and avoid dumping potentially personal device values.
        result["error_type"]=type(exc).__name__
        result["hint"]="Check Apple Devices, Apple Mobile Device Service, the USB cable and the USB port."
    return result
