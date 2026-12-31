# HomePilot

HomePilot is a local-first Windows utility for organizing the Home Screen of your own, authorized iPhone. Read your current layout over USB, design a new arrangement, preview folders and pages, and apply the proposal with an automatic layout backup and readback verification.

**Status: 1.0 release candidate.** USB layout writing is experimental and uses a private iOS service. It has worked on the author's device, but compatibility across iOS versions and devices is not established. Do not use on a device you do not own or manage with authorization.

## Installation (Windows 11)

1. Install [Apple Devices](https://support.apple.com/en-us/118290) and [Python 3.12](https://www.python.org/downloads/). The Python Launcher (`py`) must be available.
2. Extract the release source ZIP, then run `Install-HomePilot.cmd` to install a per-user desktop shortcut. No administrator privileges or Git account required. Alternatively, run `Start-HomePilot.cmd` directly from a checkout.
3. Connect and unlock your iPhone with a data-capable USB cable. Confirm **Trust This Computer** on the phone and check that Apple Devices recognizes it.
4. Open HomePilot and select **Leggi iPhone USB**. The interface currently uses Italian labels; **Guida connessione** contains troubleshooting.

The desktop window uses Microsoft Edge app mode (with a regular browser fallback). No Electron runtime, Apple credentials, cloud key, or external mirroring program is required. The installer and the existing developer checkout share the persistent USB Python environment under `%LOCALAPPDATA%\HomePilot\venv`; an already-installed matching dependency is reused. Keep the service terminal open while using the app.

## Organize your Home Screen

- **Prova demo**: try the interface without a device; writing is disabled.
- **Leggi iPhone USB**: read the actual icon layout and load available icons.
- **Genera proposta**: use offline categories, optional local Ollama or import a structured response from ChatGPT/Claude. The external mode creates a prompt for you to manually copy; it does not use a subscription API or send information by itself.
- Select favorite or fixed apps in **Preferenze e inventario**. Inspect folders, browse all proposed pages, correct categories and drag supported icons.
- Save the original or export the proposal. Importing another valid JSON for the same capture replaces the previous preview.
- **Applica all’iPhone**: when ready, click once and leave the device connected. HomePilot backs up the layout, checks that the original capture has not changed, writes once and verifies the result. If the result is uncertain, it does not blindly retry.
- **Ripristina backup**: explicitly restore the most recent appropriate layout backup. This is not a full device backup.

## AI options

Offline categorization has no AI dependency. Install Ollama only if desired using `Install-Ollama.cmd`; the supported local models are qwen3:4b and qwen3:8b. In external mode, the prompt contains app names and your preferences, not bundle identifiers or device serials. Review it before sharing with any provider. A ChatGPT or Claude subscription is not an API entitlement; manual copy/paste works without entering credentials into HomePilot.

## Compatibility and limitations

- Windows 11 is the target. Other platforms and current iOS versions require separate hardware validation.
- USB pairing and a successful SpringBoard service read are the prerequisites for this workflow. Developer Mode is **not established as a requirement** for layout operations; see [setup guide](docs/SETUP.md).
- HomePilot does not uninstall apps or modify app data. The App Library, hidden pages, empty positions, some widgets and other special entries cannot be fully read or reconstructed. Some special entries may move to additional pages. A layout backup does not guarantee restoration of widget settings or invisible positions.
- Native live mirroring and touch injection are not available in this release candidate. The original Apple preview, imported page screenshots and manual destination guide remain available.
- Source package is not a signed standalone EXE. The Windows installer and actual USB path still require physical Windows/iPhone validation.

## Development

```sh
python -m unittest discover -s tests -v
node --check homepilot/web/app.js
node tests/test_external_import.js
python -m homepilot --no-browser
```

Open http://127.0.0.1:18764/ for the local UI. USB dependencies are optional for the mocked tests and required for physical operation. See [technical notes](docs/TECHNICAL.md), [privacy and security](SECURITY.md), [credits](docs/THIRD_PARTY.md) and [release checklist](docs/RELEASE.md).

## License

GNU GPL v3 (see [LICENSE](LICENSE)). HomePilot uses the independently maintained GPL-licensed pymobiledevice3 Python library. No third-party mirroring executable is bundled. HomePilot is not affiliated with Apple, OpenAI, Anthropic, or any of the referenced projects.
