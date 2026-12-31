"""Loopback server availability and startup diagnostics."""
import json
import urllib.request
from urllib.error import URLError
from . import __version__

DEFAULT_PORT=18764
APP_ID="HomePilot"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise URLError("Redirect refused.")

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
            return "HomePilot is already running. Opening its window."
        return f"HomePilot {existing['version']} is still running. Close its window, wait two minutes, then open this version again."
    return f"HomePilot can't start because port {port} is used by another program. Close any other HomePilot window and try again."
