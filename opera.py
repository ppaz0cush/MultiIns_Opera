"""Local Opera for Android instance manager. Windows / Python 3.11+."""

import argparse
import concurrent.futures
import getpass
import hashlib
import json
import os
import re
import secrets
import struct
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
WORK, CACHE, PRIVATE, BUILDS = map(Path, ("work", "cache", "private", "builds"))
for directory in (WORK, CACHE, BUILDS):
    directory.mkdir(exist_ok=True)
KEY, PASS, REG = [
    PRIVATE / n for n in ("opera.p12", "password.local", "instances.json")
]
JAVA = ROOT / "tools/jdk/bin/java.exe"
KEYTOOL = JAVA.with_name("keytool.exe")
ANDROID = ROOT / "tools/android"
SIGN = [JAVA, "-jar", ANDROID / "lib/apksigner.jar"]
AAPT = ANDROID / "aapt.exe"
ADB = ROOT / "tools/platform/adb.exe"
CURL = Path(os.environ["SystemRoot"]) / "System32/curl.exe"
stock = "com.opera.browser"
OFFICIAL = "5d6afbf87f652af04647ada0df634cf22370900b164b09d50bd23aa2cb5285b8"
ARCHIVE = "https://get.geo.opera.com/pub/opera/android/"
PATTERN = r"Opera_([0-9]+(?:_[0-9]+){3})_Generic_Opera_arm8_LZMA\.apk"
serial = None


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def run(*args, env=None, timeout=240, binary=False):
    r = subprocess.run(
        list(map(str, args)),
        capture_output=True,
        timeout=timeout,
        env={**os.environ, **(env or {})},
        stdin=subprocess.DEVNULL,
    )
    if r.returncode:
        raise RuntimeError(
            Path(args[0]).name
            + " failed: "
            + (r.stderr or r.stdout).decode(errors="replace")[-1200:]
        )
    return r.stdout if binary else r.stdout.decode(errors="replace").strip()


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def cert(p):
    ids = re.findall(
        r"Signer #\d+ certificate SHA-256 digest: ([a-f0-9]{64})",
        run(*SIGN, "verify", "--print-certs", p),
    )
    require(len(ids) == 1, "Expected one verified APK signer.")
    return ids[0]


def identity(path, password):
    data = run(
        KEYTOOL,
        "-exportcert",
        "-alias",
        "opera",
        "-keystore",
        path,
        "-storepass:env",
        "OPASS",
        env={"OPASS": password},
        binary=True,
    )
    return hashlib.sha256(data).hexdigest()


def save(reg):
    tmp = REG.with_suffix(".tmp")
    tmp.write_text(json.dumps(reg, indent=2) + "\n", encoding="utf8")
    tmp.replace(REG)


def registry():
    require(
        all(p.exists() for p in (KEY, PASS, REG)),
        "Missing signing files. Restore backup, never generate a replacement for existing copies.",
    )
    reg = json.loads(REG.read_text(encoding="utf8"))
    require(
        reg["signer"] == identity(KEY, PASS.read_text().strip()),
        "Signing identity changed. Stopping.",
    )
    return reg


def fresh():
    require(
        not any(p.exists() for p in (KEY, PASS, REG)),
        "Refusing to replace an existing identity.",
    )
    PRIVATE.mkdir(exist_ok=True)
    run(
        "icacls.exe",
        PRIVATE,
        "/inheritance:r",
        "/grant:r",
        run("whoami.exe") + ":(OI)(CI)F",
        "SYSTEM:(OI)(CI)F",
    )


def init():
    require(not list(BUILDS.glob("*.apk")), "Existing builds found. Restore your key.")
    fresh()
    pwd = secrets.token_hex(32)
    run(
        KEYTOOL,
        "-genkeypair",
        "-alias",
        "opera",
        "-keyalg",
        "RSA",
        "-keysize",
        "3072",
        "-validity",
        "20000",
        "-dname",
        "CN=Local Opera Instances",
        "-keystore",
        KEY,
        "-storetype",
        "PKCS12",
        "-storepass:env",
        "OPASS",
        env={"OPASS": pwd},
    )
    PASS.write_text(pwd)
    save({"signer": identity(KEY, pwd), "instances": {}})


def rekey(src, dest, old, new):
    run(
        KEYTOOL,
        "-importkeystore",
        "-srckeystore",
        src,
        "-srcstorepass:env",
        "OLDPW",
        "-destkeystore",
        dest,
        "-deststorepass:env",
        "NEWPW",
        "-deststoretype",
        "PKCS12",
        "-noprompt",
        env={"OLDPW": old, "NEWPW": new},
    )


def backup(password):
    reg = registry()
    require(
        len(password) >= 12 and password.isascii() and password.isprintable(),
        "Use 12+ printable ASCII characters.",
    )
    folder = Path("backups")
    folder.mkdir(exist_ok=True)
    out = folder / time.strftime("Opera-%Y%m%d-%H%M%S.zip")
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        dest = Path(t) / "opera.p12"
        rekey(KEY, dest, PASS.read_text().strip(), password)
        require(identity(dest, password) == reg["signer"], "Backup check failed")
        with zipfile.ZipFile(out, "x") as z:
            z.write(dest, "opera.p12")
            z.write(REG, REG.name)
    print(
        "Backup:",
        out.resolve(),
        "\nThe key is password protected. Registry metadata is visible.",
    )
    return out


def restore(path, password):
    with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory(dir=WORK) as t:
        reg = json.loads(z.read(REG.name))
        key = Path(t) / "backup.p12"
        key.write_bytes(z.read("opera.p12"))
        require(identity(key, password) == reg["signer"], "Wrong backup or password.")
        fresh()
        pwd = secrets.token_hex(32)
        rekey(key, KEY, password, pwd)
        PASS.write_text(pwd)
        save(reg)
        registry()
    print("Recovered identity", reg["signer"])


def fetch(url, *args, binary=False):
    return run(
        CURL,
        "-q",
        "-fsSL",
        "--proto",
        "=https",
        "--proto-redir",
        "=https",
        "--retry",
        "2",
        "--connect-timeout",
        "15",
        "--max-time",
        "120",
        *args,
        url,
        timeout=400,
        binary=binary,
    )


def latest():
    dirs = sorted(
        set(map(int, re.findall(r'href="(\d+)/"', fetch(ARCHIVE)))), reverse=True
    )
    for d in dirs[:4]:
        url = ARCHIVE + str(d) + "/"
        versions = re.findall(r'href="' + PATTERN + '"', fetch(url))
        if versions:
            v = max(versions, key=lambda s: tuple(map(int, s.split("_"))))
            name = "Opera_" + v + "_Generic_Opera_arm8_LZMA.apk"
            print("Latest official ARM64:", v.replace("_", "."), "\n" + url + name)
            return url + name
    raise ValueError("No stable ARM64 single APK found. Choose a local file.")


def download(url):
    name = url.rsplit("/", 1)[-1]
    require(
        re.fullmatch(PATTERN, name) and url.startswith(ARCHIVE),
        "Unexpected archive path",
    )
    checksum = fetch(url + ".sha256sum").split()[0].lower()
    require(re.fullmatch("[0-9a-f]{64}", checksum), "Invalid official checksum")
    apk = CACHE / name
    if apk.exists() and sha(apk) == checksum:
        print("Verified cached APK")
        return apk
    with tempfile.TemporaryDirectory(dir=CACHE) as t:
        target = Path(t) / "download"
        headers = fetch(url, "-I")
        sizes = re.findall(r"(?im)^content-length:\s*(\d+)", headers)
        size = int(sizes[-1]) if sizes else 0
        if size and "accept-ranges: bytes" in headers.lower():
            step = 2**20

            def chunk(i):
                end = min(i + step, size) - 1
                b = fetch(
                    url,
                    "--range",
                    f"{i}-{end}",
                    "--max-filesize",
                    str(step),
                    binary=True,
                )
                require(
                    len(b) == end - i + 1,
                    "Incomplete download. Retry or choose a local APK.",
                )
                return b

            with (
                concurrent.futures.ThreadPoolExecutor(8) as pool,
                target.open("wb") as f,
            ):
                for b in pool.map(chunk, range(0, size, step)):
                    f.write(b)
                    print(
                        f"\rDownloading {f.tell() * 100 // size}%", end="", flush=True
                    )
            print()
        else:
            fetch(url, "-o", target, "--max-time", "350")
        require(sha(target) == checksum, "Official SHA-256 mismatch")
        require(cert(target) == OFFICIAL, "Unrecognized Opera signing certificate")
        target.replace(apk)
    return apk


def package(slot):
    require(re.fullmatch(r"\d{2}", slot, re.ASCII) and slot != "00", "Invalid instance")
    return stock + ".clone" + slot


def slots(spec):
    found = set()
    for part in spec.split(","):
        pair = part.strip().split("-")
        require(
            len(pair) <= 2 and all(re.fullmatch("[0-9]{1,2}", n) for n in pair),
            "Use e.g. 1,4 or 2-6",
        )
        a, b = int(pair[0]), int(pair[-1])
        require(1 <= a <= b <= 99, "Choose slots 1 through 99")
        found.update(f"{i:02}" for i in range(a, b + 1))
    return sorted(found)


def manifest(raw, slot):
    # Preserve the existing pool, resource IDs and component class names.
    # Append UTF-16 strings and change only the selected attribute references.
    b = bytearray(raw)

    def u(p):
        return struct.unpack_from("<I", b, p)[0]

    def h(p):
        return struct.unpack_from("<H", b, p)[0]

    def put(p, v):
        return struct.pack_into("<I", b, p, v)

    size, count, start = u(12), u(16), u(28)
    require(
        u(0) == 0x80003
        and u(4) == len(b)
        and u(8) == 0x1C0001
        and not u(20)
        and not u(24)
        and start == 28 + count * 4
        and start < size < len(b) - 8,
        "Unsupported Android manifest format",
    )

    def read(i):
        if i >= count:
            return ""
        p = 8 + start + u(36 + i * 4)
        require(
            h(p) < 32768 and p + 4 + h(p) * 2 <= size + 8, "Invalid manifest string"
        )
        return b[p + 2 : p + 2 + h(p) * 2].decode("utf-16le")

    strings = []
    offsets, extra = bytearray(), bytearray()

    def add(s):
        if s not in strings:
            text = s.encode("utf-16le")
            offsets.extend(struct.pack("<I", size - start + len(extra)))
            extra.extend(struct.pack("<H", len(text) // 2) + text + bytes(2))
            strings.append(s)
        return count + strings.index(s)

    tags = []
    pos = 8 + size
    while pos < len(b):
        length = u(pos + 4)
        require(length >= 8 and pos + length <= len(b), "Invalid manifest chunk")
        if h(pos) == 0x102:
            tag = read(u(pos + 20))
            require(h(pos + 26) == 20, "Unsupported attribute layout")
            attrs = {}
            for j in range(h(pos + 28)):
                a = pos + 16 + h(pos + 24) + 20 * j
                require(a + 20 <= pos + length, "Truncated attribute")
                attrs[read(u(a + 4))] = (a, read(u(a + 16)) if b[a + 15] == 3 else "")
            tags.append((tag, attrs))
        pos += length

    def value(attrs, k):
        return attrs.get(k, (None, ""))[1]

    app = next(a for t, a in tags if t == "application")
    require("label" in app, "Missing application label")
    app_label = u(app["label"][0] + 16)
    permissions = {
        value(a, "name")
        for t, a in tags
        if t in ("permission", "permission-tree", "permission-group")
    }
    prefix = package(slot)
    require(
        permissions and all(s.startswith(stock + ".") for s in permissions),
        "Unexpected custom permissions",
    )
    providers = 0
    for tag, attrs in tags:
        name = value(attrs, "name")
        if tag == "manifest":
            require(
                value(attrs, "package") == stock
                and not ({"split", "sharedUserId", "isSplitRequired"} & attrs.keys()),
                "Expected standalone Opera Stable",
            )
        if tag in (
            "activity",
            "activity-alias",
            "service",
            "provider",
            "receiver",
            "application",
        ):
            require(
                "." in name and not name.startswith("."),
                "Unexpected relative component",
            )
        if tag == "provider":
            require(value(attrs, "authorities"), "Unsupported provider")
            providers += 1
        for key, (a, s) in attrs.items():
            if key == "label" and (
                tag == "application"
                or name.startswith(("com.opera.Launcher", "com.opera.InternetLauncher"))
                or u(a + 16) == app_label
            ):
                new = "Opera " + slot
            elif tag == "manifest" and key == "package":
                new = prefix
            elif key == "authorities" and tag == "provider":
                parts = s.split(";")
                require(
                    all(p.startswith(stock + ".") for p in parts),
                    "New provider namespace requires review",
                )
                new = ";".join(prefix + p[len(stock) :] for p in parts)
            elif s.startswith(stock + ".") and (
                key
                in (
                    "taskAffinity",
                    "permission",
                    "readPermission",
                    "writePermission",
                    "process",
                )
                or (key == "name" and "permission" in tag and s in permissions)
            ):
                new = prefix + s[len(stock) :]
            else:
                continue
            idx = add(new)
            put(a + 8, idx)
            b[a + 15] = 3
            put(a + 16, idx)
    require(providers and prefix in strings, "Missing package or content providers")
    extra.extend(bytes(-len(extra) % 4))
    put(16, count + len(strings))
    put(28, start + len(offsets))
    put(12, size + len(offsets) + len(extra))
    put(4, len(b) + len(offsets) + len(extra))
    return b[: 8 + start] + offsets + b[8 + start : 8 + size] + extra + b[8 + size :]


def metadata(path):
    text = run(AAPT, "dump", "badging", path)
    m = re.search(
        r"package: name='([^']+)' versionCode='(\d+)' versionName='([\d.]+)'", text
    )
    require(m and "native-code: 'arm64-v8a'" in text, "Expected ARM64 Opera APK")
    return m[1], int(m[2]), m[3], text


def source(path):
    require(
        path.suffix.lower() == ".apk" and path.is_file(),
        "Choose a standalone .apk, not a split bundle.",
    )
    require(cert(path) == OFFICIAL, "Not signed with the expected Opera certificate.")
    pkg, code, version, _ = metadata(path)
    require(pkg == stock, "Wrong Opera edition")
    with zipfile.ZipFile(path) as z:
        require(
            any(n.startswith("lib/arm64-v8a/") for n in z.namelist()),
            "Missing native libraries",
        )
        manifest(z.read("AndroidManifest.xml"), "01")
    return code, version, sha(path)


def verify(out, slot, code, signer):
    require(cert(out) == signer, "Wrong clone signing certificate")
    pkg, v, _, text = metadata(out)
    require(
        pkg == package(slot)
        and v == code
        and "application: label='Opera " + slot + "'" in text,
        "Clone metadata mismatch",
    )
    run(ANDROID / "zipalign.exe", "-c", "-P", "16", "4", out)


def build(src, slot, info, reg):
    code, version, digest = info
    out = BUILDS / f"Opera-{slot}-{version}-{code}.apk"
    if out.exists():
        verify(out, slot, code, reg["signer"])
        return out
    print(f"Building Opera {slot} ({version})...", flush=True)
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        base, aligned, signed = [
            Path(t) / n for n in ("base.apk", "aligned.apk", "signed.apk")
        ]
        with src.open("rb") as fd:
            require(
                hashlib.file_digest(fd, "sha256").hexdigest() == digest, "Input changed"
            )
            with zipfile.ZipFile(fd) as z, zipfile.ZipFile(base, "w") as w:
                for item in z.infolist():
                    n = item.filename
                    if re.fullmatch(
                        r"META-INF/([^/]+\.(RSA|DSA|EC|SF)|MANIFEST.MF)", n, re.I
                    ):
                        continue
                    data = z.read(item)
                    if n == "AndroidManifest.xml":
                        data = manifest(data, slot)
                    item.extra = b""
                    w.writestr(item, data)
        run(ANDROID / "zipalign.exe", "-P", "16", "4", base, aligned)
        run(
            *SIGN,
            "sign",
            "--ks",
            KEY,
            "--ks-pass",
            "env:OPASS",
            "--v4-signing-enabled",
            "false",
            "--out",
            signed,
            aligned,
            env={"OPASS": PASS.read_text().strip()},
        )
        verify(signed, slot, code, reg["signer"])
        signed.rename(out)
    return out


def adb(*args):
    require(serial, "No device selected")
    return run(ADB, "-s", serial, *args)


def connect():
    global serial
    devices = [s.split()[0] for s in run(ADB, "devices").splitlines()[1:] if s.strip()]
    require(len(devices) == 1, "Connect exactly one authorized Android device via USB.")
    serial = devices[0]
    require(adb("get-state") == "device", "Authorize USB debugging.")
    require(
        adb("shell", "am", "get-current-user") == "0", "Switch to the owner profile."
    )
    require(
        "arm64-v8a" in adb("shell", "getprop", "ro.product.cpu.abilist"),
        "ARM64 required.",
    )
    print(
        "Connected:",
        adb("shell", "getprop", "ro.product.model"),
        "Android",
        adb("shell", "getprop", "ro.build.version.release"),
    )


def installed():
    text = adb(
        "shell",
        "pm",
        "list",
        "packages",
        "-U",
        "--show-versioncode",
        "--user",
        "0",
        "com.opera",
    )
    result = {}
    for line in text.splitlines():
        match = re.fullmatch(
            r"package:com\.opera\.browser\.clone([0-9]{2}) versionCode:(\d+) uid:(\d+)",
            line,
        )
        if match:
            result[match[1]] = (int(match[2]), int(match[3]))
        elif line.startswith("package:com.opera.browser.clone"):
            raise ValueError("Unexpected instance metadata: " + line)
    return result


def inspect_slot(slot, reg):
    paths = adb("shell", "pm", "path", "--user", "0", package(slot)).splitlines()
    require(
        len(paths) == 1 and paths[0].endswith("/base.apk"),
        "Expected standalone installed copy",
    )
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        local = Path(t) / "installed.apk"
        adb("pull", paths[0].removeprefix("package:"), local)
        require(
            cert(local) == reg["signer"],
            f"Opera {slot} uses another key. No replacement.",
        )
        pkg, code, version, _ = metadata(local)
        require(pkg == package(slot), "Unexpected installed package")
        return code, version


def remember(reg, slot, code, version, uid):
    reg["instances"].setdefault(slot, {}).update(
        package=package(slot), versionCode=code, version=version, uid=uid
    )
    save(reg)


def display(reg, slot):
    name = reg["instances"].get(slot, {}).get("name", "")
    return f"Opera {slot}" + (f"  |  {name}" if name else "")


def show_names(reg, current, active=None):
    print()
    for slot in sorted(current):
        print("  " + display(reg, slot) + ("  <-- open on phone" if slot == active else ""))
    if not current:
        print("  No numbered copies found.")
    print()


def read_focus(current):
    # Filter on the device. No screenshot, page contents or browser history needed.
    text = adb("shell", "dumpsys window | grep mCurrentFocus | grep com.opera.browser || true")
    match = re.search(r"\bcom\.opera\.browser\.clone([0-9]{2})/", text)
    return match[1] if match and match[1] in current else None


def one_slot(spec, current):
    require(re.fullmatch("[0-9]{1,2}", spec), "Enter one number, e.g. 6.")
    slot = spec.zfill(2)
    require(slot in current, f"Opera {slot} is not installed.")
    return slot


def set_name(reg, slot, name):
    name = name.strip()
    require(len(name) <= 48 and name.isprintable(), "Use up to 48 printable characters.")
    item = reg["instances"].setdefault(slot, {"package": package(slot)})
    if name == "-":
        item.pop("name", None)
    elif name:
        item["name"] = name
    else:
        return
    save(reg)


def identify():
    connect()
    print("Names are saved on this PC. Launcher renames do not sync.")
    while True:
        reg = registry()
        current = installed()
        if not current:
            print("No numbered copies installed.")
            return
        active = read_focus(current)
        show_names(reg, current, active)
        print("Tap a browser icon on your phone, then press Enter here to identify it.")
        print("Or type a number to open that copy on your phone.")
        choice = input("Enter = identify   |   1-99 = open   |   0 = exit: ").strip()
        if choice == "0":
            return
        current = installed()
        if choice:
            try:
                slot = one_slot(choice, current)
            except ValueError as error:
                print(error)
                continue
            answer = adb("shell", "am", "start", "-W", "--user", "0",
                         "-a", "android.intent.action.MAIN",
                         "-c", "android.intent.category.LAUNCHER", "-p", package(slot))
            if "Status: ok" not in answer or read_focus(current) != slot:
                print("Could not confirm the open copy. Unlock your phone and try again.")
                continue
        else:
            slot = read_focus(current)
            if not slot:
                print("No numbered Opera copy in front. Open one and dismiss any popup.")
                continue
        reg = registry()
        print(f"\nOpen on phone: {display(reg, slot)}   ({package(slot)})")
        name = input("Name for this PC (Enter = keep, - = clear): ")
        if name.strip():
            try:
                set_name(reg, slot, name)
                print("Saved:", display(reg, slot))
            except ValueError as error:
                print(error)


def status():
    reg = registry()
    connect()
    current = installed()
    if not current:
        print("No numbered copies found.")
    for slot, (code, uid) in sorted(current.items()):
        v, version = inspect_slot(slot, reg)
        require(v == code, "Package changed while inspecting")
        remember(reg, slot, code, version, uid)
        print(
            f"{display(reg, slot)}   {version}   UID {uid}   signing key verified", flush=True
        )


def process(action, spec, src, confirm=False):
    reg = registry()
    existing = {}
    if action != "build":
        connect()
        existing = installed()
    selected = sorted(existing) if spec == "all" and action == "update" else slots(spec)
    require(selected, "No instances selected")
    for slot in selected:
        if action == "create":
            require(
                slot not in existing, f"Opera {slot} already installed. Use Update."
            )
        if action == "update":
            require(slot in existing, f"Opera {slot} is missing. Use Create.")
    path = Path(src.strip().strip('"')).resolve() if src else download(latest())
    info = source(path)
    code, version, _ = info
    print("Verified Opera Stable", version, "version code", code, flush=True)
    todo = []
    for slot in selected:
        if action == "update":
            old, uid = existing[slot]
            require(code >= old, "Downgrade blocked for Opera " + slot)
            print("Checking installed signature for", display(reg, slot), flush=True)
            actual, previous = inspect_slot(slot, reg)
            require(old == actual, "Version changed during check")
            remember(reg, slot, old, previous, uid)
            if code == old:
                print(f"{display(reg, slot)} is already current.")
                continue
        todo.append(slot)
    if not todo:
        return
    print(action.upper(), ", ".join(display(reg, s) for s in todo), "using", version)
    if (
        confirm
        and action != "build"
        and input("Continue? [y/N] ").strip().lower() != "y"
    ):
        return
    for slot in todo:
        out = build(path, slot, info, reg)
        print(out.resolve(), flush=True)
        if action == "build":
            continue
        require(
            installed().get(slot) == existing.get(slot),
            "Installed package changed. Stopping.",
        )
        answer = adb(
            "install", "--user", "0", "-r" if action == "update" else "-R", out
        )
        require("Success" in answer, answer)
        new, uid = installed()[slot]
        require(
            new == code and (action == "create" or existing[slot][1] == uid),
            "Unexpected version or UID after install",
        )
        remember(reg, slot, new, version, uid)
        print(f"OK  {display(reg, slot)}  {version}  UID {uid}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = [
        "check",
        "download",
        "create",
        "update",
        "build",
        "status",
        "backup",
        "restore",
        "init",
        "identify",
    ]
    parser.add_argument("action", nargs="?", choices=actions)
    parser.add_argument(
        "selection",
        nargs="?",
        help="Slots like 1,4-6, all for update, or ZIP for restore",
    )
    parser.add_argument(
        "--apk", help="Local standalone Opera ARM64 APK, otherwise fetch latest"
    )
    args = parser.parse_args()
    action, spec, src = args.action, args.selection, args.apk
    interactive = not action
    if interactive:
        print("\n  OPERA   /   Independent Android installations\n")
        if REG.is_file():
            saved = json.loads(REG.read_text(encoding="utf8"))
            if saved["instances"]:
                print("  Saved copies on this PC  (option 10 for live identification)")
                show_names(saved, saved["instances"])
        for i, label in enumerate(
            [
                "Check latest official release",
                "Download latest official APK",
                "Create and install new copies",
                "Update installed copies",
                "Build APKs only",
                "List and verify installed copies",
                "Back up signing key and registry",
                "Restore backup on a fresh PC",
                "Initialize a NEW identity (first setup only)",
                "Identify, open or name a copy",
            ],
            1,
        ):
            print(f"  {i}   {label}")
        choice = input("\n  0   Exit\n\nChoose: ").strip()
        if choice == "0":
            return
        require(choice in {str(i) for i in range(1, len(actions)+1)}, "Invalid choice")
        action = actions[int(choice) - 1]
    if action == "check":
        latest()
    elif action == "download":
        path = download(latest())
        source(path)
        print(path.resolve())
    elif action == "identify":
        identify()
    elif action == "status":
        status()
    elif action == "backup":
        password = getpass.getpass("Backup password (12+ characters): ")
        require(
            password == getpass.getpass("Repeat password: "), "Passwords did not match."
        )
        backup(password)
    elif action == "restore":
        restore(
            (spec or input("Backup ZIP path: ")).strip().strip('"'),
            getpass.getpass("Backup password: "),
        )
    elif action == "init":
        if input("For brand new installs only. Type NEW to initialize: ") == "NEW":
            init()
    else:
        if interactive:
            if action == "update":
                connect()
                print("Installed on this phone")
                show_names(registry(), installed())
            spec = (
                input(
                    "Numbers (e.g. 1,4-6"
                    + (", or all" if action == "update" else "")
                    + "): "
                )
                .strip()
                .lower()
            )
            src = input("Enter for latest, or drop a local .apk here: ").strip()
        require(spec, "Specify at least one slot")
        process(action, spec, src, interactive)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nCancelled.")
    except Exception as exc:
        sys.exit("Stopped: " + str(exc))
