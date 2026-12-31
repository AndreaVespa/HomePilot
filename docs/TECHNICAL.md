# Architecture

The loopback UI calls the Python standard-library HTTP server; its private per-process token and Origin/Host checks protect the API against cross-origin requests. The window is Microsoft Edge in app mode, or the default browser if Edge is missing. The packaged app has no terminal: it stops shortly after its window is closed, and never while a layout is being written.

Device operations use USBMux → Lockdown → SpringBoardServices. The reader parses formatVersion 2 and keeps original plist references. The planner uses deterministic layout validation and optional local AI or user-imported JSON. The apply transaction serializes the root archive, preserves supported special entries, checks capture freshness, saves a local backup, writes once and reads back. The root archive format and SpringBoard service are not a public stability contract.

`packaging/build.py` creates the single-file executable with PyInstaller. `HomePilot.exe --self-test` checks that the USB libraries load; `--diagnose` shows the connection status.

See homepilot/apply.py for cited protocol notes, homepilot/device.py for the read/asset path, and the tests for executable invariants.
