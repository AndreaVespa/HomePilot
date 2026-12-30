"""Only the explicit USB read path is exposed. No layout writes."""
import asyncio

async def read_usb(serial=None):
    try:
        from pymobiledevice3.lockdown import create_using_usbmux
        from pymobiledevice3.services.springboard import SpringBoardServicesService
        from pymobiledevice3.usbmux import list_devices
    except ImportError as exc:
        raise RuntimeError("Dipendenza USB assente. Esegui Setup-Windows.cmd.") from exc

    async def read():
        devices = await list_devices()
        usb = [d for d in devices if d.connection_type == "USB"]
        if not usb:
            raise RuntimeError("Nessun iPhone USB rilevato. Collega e sblocca il dispositivo; verifica Apple Devices.")
        if len(usb) != 1 and not serial:
            raise RuntimeError("Collega un solo iPhone per questa versione.")
        target = serial or usb[0].serial
        if not any(d.serial == target for d in usb):
            raise RuntimeError("Dispositivo USB selezionato non trovato.")
        client = await create_using_usbmux(serial=target, connection_type="USB", pair_timeout=30)
        async with client:
            async with SpringBoardServicesService(lockdown=client) as service:
                raw = await service.get_icon_state(format_version="2")
        return raw
    try:
        return await asyncio.wait_for(read(), timeout=45)
    except TimeoutError as exc:
        raise RuntimeError("Timeout USB. Sblocca l'iPhone, autorizza il computer e riprova.") from exc
