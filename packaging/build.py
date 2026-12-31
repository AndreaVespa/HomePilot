"""Build dist/HomePilot.exe. Run on Windows with Python 3.12:

    python -m pip install -r requirements.txt pyinstaller==6.22.3
    python packaging/build.py
"""
import hashlib
from importlib.metadata import distributions
from pathlib import Path
import sys
import PyInstaller.__main__

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
DIST=ROOT/"dist"
WORK=ROOT/"build"
sys.path.insert(0,str(ROOT))
from homepilot import __version__

def version_file():
    numbers=tuple(int(n) for n in __version__.split("-")[0].split("."))+(0,)
    fields={"FileDescription":"HomePilot","ProductName":"HomePilot","FileVersion":__version__,"ProductVersion":__version__,
            "OriginalFilename":"HomePilot.exe","LegalCopyright":"GPL-3.0 - github.com/AndreaVespa/HomePilot"}
    strings=",".join(f"StringStruct({k!r},{v!r})" for k,v in fields.items())
    path=WORK/"version.txt"
    path.write_text(f"VSVersionInfo(ffi=FixedFileInfo(filevers={numbers},prodvers={numbers}),kids=["
                    f"StringFileInfo([StringTable('040904B0',[{strings}])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])",encoding="utf-8")
    return path

def licenses():
    """Notices of the libraries shipped inside the executable."""
    out=["HomePilot is licensed under the GNU GPL v3. Its source code is at https://github.com/AndreaVespa/HomePilot",
         "The executable includes Python and the following libraries.\n"]
    for dist in sorted(distributions(),key=lambda d:d.metadata["Name"].casefold()):
        meta=dist.metadata
        if meta["Name"].casefold() in ("pip","setuptools"): continue
        license_name=meta.get("License-Expression") or (meta.get("License") or "").strip().split("\n")[0] or \
            "; ".join(c.split(" :: ")[-1] for c in meta.get_all("Classifier",[]) if c.startswith("License"))
        out.append("="*78+f"\n{meta['Name']} {dist.version}\nLicense: {license_name or 'see project page'}\n")
        for file in dist.files or []:
            if any(k in file.name.upper() for k in ("LICENSE","LICENCE","COPYING","NOTICE")) and file.suffix not in (".py",".pyc"):
                try: out.append(file.locate().read_text(encoding="utf-8",errors="replace")+"\n")
                except OSError: pass
    python_license=Path(sys.base_prefix)/"LICENSE.txt"
    if python_license.is_file(): out.append("="*78+"\nPython\n\n"+python_license.read_text(encoding="utf-8",errors="replace"))
    (DIST/"THIRD_PARTY_LICENSES.txt").write_text("\n".join(out),encoding="utf-8")

def main():
    DIST.mkdir(exist_ok=True); WORK.mkdir(exist_ok=True)
    PyInstaller.__main__.run([
        str(HERE/"launch.py"),"--name=HomePilot","--onefile","--windowed","--noconfirm",
        f"--icon={HERE/'homepilot.ico'}",f"--version-file={version_file()}",f"--paths={ROOT}",
        f"--add-data={ROOT/'homepilot'/'web'};homepilot/web","--copy-metadata=pymobiledevice3",
        f"--distpath={DIST}",f"--workpath={WORK}",f"--specpath={WORK}"])
    licenses()
    exe=DIST/"HomePilot.exe"
    digest=hashlib.sha256(exe.read_bytes()).hexdigest()
    (DIST/"SHA256SUMS.txt").write_text(f"{digest}  HomePilot.exe\n",encoding="ascii",newline="\n")
    print(f"{exe} · {exe.stat().st_size/1e6:.1f} MB · {digest}")

if __name__=="__main__": main()
