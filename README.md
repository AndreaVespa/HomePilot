<div align="center">
<img src="homepilot/web/icon.png" width="88" alt="">

# HomePilot

**Tidy up your iPhone Home Screen from your Windows PC.**

HomePilot reads your apps over USB, suggests a clearer layout and applies it only when you say so.

### [⬇ Download HomePilot for Windows](https://github.com/AndreaVespa/HomePilot/releases/latest/download/HomePilot.exe)

Free and open source. No account, no jailbreak, nothing to install on the iPhone.

<img src="docs/images/organize.jpg" width="860" alt="HomePilot showing the proposed Home Screen, with apps grouped by theme">
</div>

## Get started

**You need** a PC with Windows 11 (Windows 10 may work but is untested), your iPhone and a USB cable that carries data.

1. Install **[Apple Devices](https://apps.microsoft.com/detail/9np83lwlpz9k)** from the Microsoft Store. It is free and lets Windows talk to the iPhone.
2. **[Download HomePilot.exe](https://github.com/AndreaVespa/HomePilot/releases/latest/download/HomePilot.exe)** and open it. There is no installer.
3. Plug in the iPhone, unlock it and tap **Trust**.
4. In HomePilot, press **Read iPhone**.

> **Windows says "Windows protected your PC"?** The app is not signed with a paid certificate, so Windows does not recognize it yet. If you downloaded it from this page, choose **More info → Run anyway**. You can also [check the file](#check-the-download) or [run it from source](#run-from-source).

No iPhone at hand? Press **Try the demo**.

## How it works

| | |
|---|---|
| **1. Connect** | HomePilot reads your pages, folders and icons. Reading changes nothing. |
| **2. Organize** | Choose **By theme**, **Balanced** or **Compact**. Click an app to change its category, keep it within reach or leave it where it is. Drag to fine-tune. |
| **3. Apply** | HomePilot saves a backup, writes the new layout once, then reads it back to check every app is in place. **Restore backup** goes back. |

<img src="docs/images/apply.jpg" width="860" alt="The Apply step, with a summary of the changes">

## Before you apply

**Applying a layout is experimental.** It relies on an iOS service that Apple does not document, and it has had very little testing on real iPhones so far.

- No app or app data is ever deleted. Only the arrangement changes.
- Widgets and special items may move to an extra page.
- iOS does not share empty gaps, hidden pages or widget settings, so a backup can't bring those back.
- Keep the iPhone unlocked and plugged in until it finishes.

## Privacy

Everything stays on your PC. HomePilot has no account, no tracking and no server. Backups and preferences are saved in `%LOCALAPPDATA%\HomePilot`.

AI is optional: you can sort apps with [Ollama](https://ollama.com) on your own PC (`Install-Ollama.cmd` sets it up), or copy a prompt into ChatGPT or Claude yourself. That prompt contains your app names, and you see it before sending it.

## Problems?

| What you see | What to do |
|---|---|
| **No iPhone found** | Unlock the iPhone, try another cable or USB port, and check that Apple Devices sees it. |
| **It is not trusted yet** | Unplug and replug, unlock, tap **Trust** and enter the passcode on the iPhone. |
| **Can't reach the Apple USB service** | Open Apple Devices once, or restart the PC. |
| **The Home Screen changed** | Something moved since it was read. Press **Read iPhone** again. |

Still stuck? [Open an issue](https://github.com/AndreaVespa/HomePilot/issues). Please don't attach backups or screenshots with personal information.

## Check the download

Every release includes `SHA256SUMS.txt`. In PowerShell, this should print the same code:

```powershell
Get-FileHash .\HomePilot.exe
```

## Run from source

Install [Python 3.12](https://www.python.org/downloads/) with the Python Launcher, download this repository and open `Start-HomePilot.cmd`. The first start installs the USB library.

<details>
<summary>For developers</summary>

```sh
python -m unittest discover -s tests          # tests, no iPhone needed
python -m homepilot --no-browser              # http://127.0.0.1:18764/
python -m pip install -r requirements.txt pyinstaller==6.22.3
python packaging/build.py                     # dist/HomePilot.exe
```

Pushing a tag such as `v1.0.1` builds the app and prepares a draft release. See the [technical notes](docs/TECHNICAL.md), [security](SECURITY.md) and [credits](docs/THIRD_PARTY.md).
</details>

## License

[GNU GPL v3](LICENSE). Made possible by [pymobiledevice3](https://github.com/doronz88/pymobiledevice3). HomePilot is not affiliated with Apple.
