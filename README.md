# MultiIns Opera

Create independent copies of Opera Stable for Android on a Windows x64 PC. Each copy gets its own cookies, history and app storage. No root or Morphe required.

## Get your APKs

1. [Download the source ZIP](https://github.com/ppaz0cush/MultiIns_Opera/archive/refs/heads/main.zip), extract it and open PowerShell in the extracted folder.
2. Run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Setup.ps1` once to download and verify the tools.
3. Double-click **Opera.cmd**. For a new setup, choose **9** and type `NEW`. If you already have copies on your phone, choose **8** to restore the original signing key instead.
4. Reopen **Opera.cmd**, choose **5**, enter `1-6` for six copies, then press **Enter** to use the latest official ARM64 APK. Your signed APKs appear in **`builds`**.

**Back up your key with option 7.** You need it to update existing copies. Store the backup and password separately.

To install directly on an authorized USB device, choose **3**. To update, choose **4**. The repository contains source code only. This is an independent project, unaffiliated with Opera.

[All menu options and troubleshooting](GUIDE.md) | [Android test results](TESTS.md)
