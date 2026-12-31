# Release candidate checklist

- [x] Source-only Windows package recipe (no third-party binaries or device data).
- [x] GPLv3 license retained; dependency and protocol credit inventory added.
- [x] Independent USB path retained; external live-mirror integration removed.
- [x] Local connection guide and developer-mode guidance.
- [ ] Verify upstream dependency license at exact pinned version and transitive packages; review historic code provenance.
- [ ] Scan full remote history, branches, tags and GitHub artifacts for secrets and personal data before public visibility.
- [ ] Run Windows CI including browser regression and validate actual installer on clean Windows and existing installation.
- [ ] Test real iPhone read, apply, backup, restore; check devices with and without Developer Mode, multiple iOS versions and widgets.
- [ ] Capture fresh screenshots using synthetic data, not the author's Home Screen.
- [ ] Maintainer explicitly approves public visibility, license and release. No public release is created automatically.

Windows packages are generated as CI artifacts, not published as public releases. The source package shares the existing persistent virtual environment; the desktop installer does not overwrite the developer checkout.
