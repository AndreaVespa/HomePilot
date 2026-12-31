# Third-party dependencies and provenance

- [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), pinned to 11.84.0 in requirements.txt, is the USB library. Its project declares GPL-3.0-or-later. HomePilot retains its existing GPLv3 license. Distribution here is source-only; the library is installed separately using pip, not vendored.
- Apple Devices (USB driver/service) and Microsoft Edge (desktop window) are separately installed products, not redistributed.
- Ollama is optional and its models have their own licensing and distribution conditions. Neither model weights nor executables are distributed.
- The USB archive protocol implementation references public technical notes from [homescreen-mcp](https://github.com/kats1123/homescreen-mcp) and [IconShuffle](https://github.com/YakupEmreYerli/IconShuffle). Existing references are retained in the source. These are provenance references, not runtime dependencies.
- Previous versions integrated the documented local automation API of [iPhoneMirror/Mirract](https://github.com/RayrenSX/iPhoneMirror). The adapter and its endpoints have been removed from the release-candidate tree. Historical commits retain that integration and attribution. No mirroring binary is included.

This is a preliminary source inventory, not a legal opinion or a complete dependency/license audit. Before publication, verify redistribution permissions for any derived code, exact pinned dependency metadata and transitive dependencies. Preserve required notices. Do not relicense as MIT without confirming the rights and GPL compatibility.
