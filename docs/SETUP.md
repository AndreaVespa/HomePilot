# Connect an iPhone

1. Install Apple Devices from the Microsoft Store and verify the phone appears in it.
2. Use a USB data cable, unlock the phone, confirm Trust This Computer and enter the passcode **on the phone only**.
3. In HomePilot, use the detection button and read the Home Screen. Detection alone does not establish pairing or service compatibility.
4. If USB detection fails, try another data cable or USB port, restart Apple Devices, and check its Apple Mobile Device Service. Do not disable device security to troubleshoot.
5. If a separate development feature requires Developer Mode, on iOS 16 or later open Settings → Privacy & Security → Developer Mode, enable it, restart and confirm on-device. If the setting is absent, Apple documents activation through the developer pairing workflow in Xcode on a Mac. See [Apple's official Developer Mode instructions](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device).
6. HomePilot's USB read/write uses the SpringBoard service, not a locally signed development app. Developer Mode has not been established as necessary for that path. HomePilot does not install an activation app, enable developer mode automatically, or request the passcode. If USB already works, leave the security setting as it is.

Keep the iPhone unlocked during the operation, and do not interact with its Home Screen while an apply or restore is running.
