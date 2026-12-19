# Opera instances for Android

After [first-time setup](README.md), open **Opera.cmd** on Windows.
Use one authorized USB device with the Android owner profile active. No Morphe, root, WSL, system Java or system Python is required.

## Everyday use

| Menu | What to enter |
| --- | --- |
| 1 | Check the latest version in Opera's official ARM64 archive |
| 2 | Download that APK into cache and verify it |
| 3 | Create new copies. Enter 2,3 for Opera 02 and Opera 03 |
| 4 | Update installed copies. Enter 4 for Opera 04 or all for every numbered copy |
| 5 | Build signed APKs without installing them |
| 6 | Read installed versions and verify signing identities |
| 7 | Create a password-protected signing key backup |
| 8 | Restore a backup into a fresh setup |
| 9 | Initialize a new signing identity on a completely new installation only |
| 10 | Identify, open or name a copy |

For options 3 through 5, press Enter at the APK prompt to use the latest download, or drag a single original Opera Stable ARM64 .apk into the window and press Enter. Use the full Generic Opera arm8 LZMA release. Split bundles, APKM, Beta, Mini, GX and previously modified APKs are unsupported.

Numbers range from 1 through 99. Commas and ranges work together, for example 2,5-7. One build needs roughly 280 MB on disk plus temporary space. Allow extra space on the phone for each browser's storage. Batch operations run in order. If one fails, earlier successful installs remain in place.

## Which icon is Opera 06?

Connect and unlock your phone. Choose option 10 or run Opera.cmd identify. Type 6 to open Opera 06, or tap a renamed icon on the phone and press Enter in the menu to see its number. Dismiss any overlays first.

Enter a nickname to display next to the number in this PC's menu and updates. Press Enter to keep the existing name, or type a single hyphen to clear it. Names follow slot numbers and are stored in the local registry. Launcher changes do not synchronize. The startup list shows saved slots. Option 10 lists live installs. Make a new backup to include new nicknames.

## Keeping data through updates

Slot 4 always uses com.opera.browser.clone04. The app identifier and local signing key must both match on every update. The tool reads the installed APK to verify its certificate before replacement. It refuses downgrades, skips matching versions and never automatically uninstalls or clears data. USB checks can take a while since each APK must be read from the phone.

Use menu 4 for future releases. Try one copy first, check that it opens and browses correctly, then update the others. New Opera releases can change how startup or storage works. Passing a signature or manifest check cannot guarantee runtime compatibility. A failed launch after an upgrade may need a new patch. Avoid uninstalling the copy if you want to keep its data.

Android separates each app's private data. Files exported to shared storage, the device clipboard and online synchronization are outside that boundary. Signing into the same sync account may share data. Re-signed apps can have limitations with sign-in, notifications and services that check the official signing certificate.

## Protect the signing key

Keep the private folder confidential. It contains the PKCS12 signing key, the local password used by the program and a registry of installed versions. Anyone who obtains the key and password can sign updates. Do not upload those files, backups, or Opera APKs.

Use menu 7 to create a ZIP. The signing key inside is protected by your backup password. Registry metadata is readable. Save the ZIP off the PC and the password separately. A key backup does not contain browser data. Losing the key prevents future in-place updates.

On a new PC copy only the source files, run Setup.ps1 in PowerShell, then use menu 8 and the ZIP and password. Run menu 6 to refresh the registry. Never initialize a new key for an existing installation. The setup script downloads pinned tool versions and validates SHA-256. Google's platform-tools URL rotates, so a future hash mismatch requires checking the new official release before changing the pin.

## Commands from this folder

    .\Opera.cmd check
    .\Opera.cmd download
    .\Opera.cmd build 4 --apk "C:\Downloads\Opera.apk"
    .\Opera.cmd create 2,3
    .\Opera.cmd update 4
    .\Opera.cmd update all
    .\Opera.cmd status

Command-line create and update run without an interactive confirmation. The numbered menu asks first.

## Local testing

Run tools\py\python.exe -B tests\check.py to exercise slot parsing, cached manifests, signed builds and disposable backup/restore. The device test uses tests\browser.py on loopback and a temporary ADB reverse mapping. See [TESTS.md](TESTS.md) for the results and reproduction steps.

Only the binary Android manifest is edited. Package names, private provider authorities, declared permissions, task affinities and labels are assigned per slot. DEX bytecode, native code and website content are left unchanged. The APK is aligned and signed locally. No updater or analytics service runs in the background.
