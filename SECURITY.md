# Security and privacy

HomePilot serves its interface only on IPv4 loopback; write endpoints require the same-origin request and a per-process token. Device identifiers, captured icon assets and layouts are not sent to a cloud service by HomePilot. Ollama requests use its local service. You can manually copy app names and preferences into external AI software; that provider's data policy then applies.

Local backups and preferences may contain sensitive usage information. They remain on your Windows user account under the HomePilot application-data directory; do not attach them to public issues. Imported screenshots remain in browser memory. Do not publicly share identifying screenshots, exported plans, pairing records, or device logs.

USB layout writes are experimental. A stale capture, unsupported widget or uncertain device state must stop the workflow; do not assume recovery is guaranteed. Do not run this service on an untrusted computer or forward its port.

Report vulnerabilities privately through GitHub's private vulnerability reporting if enabled or contact the maintainer privately, without including phone data or credentials in a public issue.
