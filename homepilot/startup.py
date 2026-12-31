"""Loopback server availability and startup diagnostics."""
import json
import urllib.request
from urllib.error import URLError
from . import __version__

DEFAULT_PORT=18764
APP_ID="HomePilot"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise URLError("Redirect non consentito.")

def service_url(port=DEFAULT_PORT):
    return f"http://127.0.0.1:{port}/"

def probe(port=DEFAULT_PORT,timeout=2):
    """No proxies, credentials, or device information."""
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        with opener.open(service_url(port)+"health",timeout=timeout) as response:
            data=json.loads(response.read(4096))
        if (isinstance(data,dict) and data.get("app")==APP_ID and
                isinstance(data.get("version"),str) and data.get("ok") is True):
            return data
    except (OSError,ValueError,TypeError):
        pass
    return None

def startup_message(port,existing):
    if existing:
        if existing["version"]==__version__:
            return "HomePilot è già in esecuzione. Riapro la finestra esistente."
        return f"HomePilot {existing['version']} è ancora in esecuzione. Chiudi il suo terminale con Ctrl+C e riavvia Start-HomePilot.cmd."
    return f"Porta {port} occupata o non disponibile. Chiudi il vecchio servizio HomePilot o verifica la porta. Nessun processo è stato terminato."
