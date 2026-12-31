# Architecture

The loopback UI calls the Python standard-library HTTP server; its private per-process token and Origin/Host checks protect the API against cross-origin requests. The Windows launcher uses Edge app mode.

Device operations use USBMux → Lockdown → SpringBoardServices. The reader parses formatVersion 2 and keeps original plist references. The planner uses deterministic layout validation and optional local AI or user-imported JSON. The apply transaction serializes the root archive, preserves supported special entries, checks capture freshness, saves a local backup, writes once and reads back. The root archive format and SpringBoard service are not a public stability contract.

Live mirroring and virtual touch were previously offered through an optional external API adapter; that integration has been removed. The screenshot reference and destination guide are independent. Native screen streaming would require a separately designed and hardware-tested implementation, not merely a renamed external adapter.

See homepilot/apply.py for cited protocol notes, homepilot/device.py for the read/asset path, and the tests for executable invariants.
