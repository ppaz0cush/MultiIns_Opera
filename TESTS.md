# Local acceptance tests

Tested on an ARM64 Android 15 phone using the owner profile. The stock browser remained installed at 100.2.5122.89341. Its package update time did not change.

| Check | Observed |
| --- | --- |
| Side-by-side installation | Stock Opera, Opera 01 and Opera 04 received distinct Android UIDs |
| Concurrent browsers | Both copies had live browser and renderer processes under distinct app identities |
| First visit to the same origin | Each copy reported no test cookie and no local storage value |
| In-place update of 04 | 105.0.5290.91908 to 105.1.5290.92006, UID and first installation time unchanged |
| Read after update | Opera 04 returned 04 for both values |
| Cold start of 01 | Opera 01 returned 01 for both values |
| Stock browser | Version and last update time unchanged |
| Wrong operation | Existing slot creation and 105.1 to 105.0 downgrade both blocked |
| Repeated batch update | Both current copies skipped |
| Automatic download | Clean download matched Opera's SHA-256 and certificate |
| Manual input | Accepted both official ARM64 files and rejected locally signed output as input |
| Signing | Both installed certificates matched the permanent local identity |
| Key recovery | Disposable key restored with same fingerprint. Bad password and overwrite attempts rejected |
| Windows setup | Clean tools directory populated successfully. Offline tests and Ruff checks passed |

The initial installs used development builds. After the storage test Opera 01 received the final 105.1 build in place to preserve the external preinstall permission name. Its UID and first installation time were checked again and it launched. Opera 04 already used the final build after the upgrade.

## Reproduce the storage check

Use fresh test slots. Start the local server from the project folder with tools\py\python.exe tests\browser.py. In another terminal run tools\platform\adb.exe reverse tcp:38421 tcp:38421. Open http://127.0.0.1:38421/set/01 in the first test browser and http://127.0.0.1:38421/set/04 in the second. The page writes a persistent one-hour test cookie and a local storage value. After an in-place upgrade, open http://127.0.0.1:38421/read separately in each copy. Each should display its own values. The server logs the operation, prior cookie, prior local storage and matching final value in work/proof.log. It does not record actual account data.

Stop the server and run tools\platform\adb.exe reverse --remove tcp:38421 afterward. The test mapping and server were removed after the recorded run.

## Coverage limits

No real accounts, browser sync, push services, payment flows, phone reboot or destructive uninstall tests were used. These checks do not guarantee login persistence on third-party sites or compatibility with future versions.
