#!/usr/bin/env python3
"""Capture one window on KDE Plasma (Wayland) by id or name, in the background.

No focus change, no raise: KWin renders the window itself through
org.kde.KWin.ScreenShot2.CaptureWindow, so a window covered by others (or on
another virtual desktop) still comes out whole. Minimized windows are not
rendered; restore them first.

  kwin-window-shot.py --setup                 # once per machine (and after a Python upgrade; done automatically)
  kwin-window-shot.py --list                  # id | class | caption, JSON with --json
  kwin-window-shot.py "Recorder" [out.png]    # first window whose class or caption contains the text
  kwin-window-shot.py --id '{uuid}' [out.png]
  options: --decoration (include the title bar), --shadow

Why the setup: KWin answers ScreenShot2 only for processes whose executable is
named by a .desktop file carrying X-KDE-DBUS-Restricted-Interfaces=
org.kde.KWin.ScreenShot2 (how Spectacle is allowed). Otherwise it returns
org.kde.KWin.ScreenShot2.Error.NoAuthorized. Setup copies the system Python to
~/.local/libexec/kwin-window-shot/python and writes a .desktop file for that copy
alone, so only this script's interpreter is authorized, not every python3.
Checked on Plasma/KWin 6.6.7, Ubuntu, Python 3.14, 2026-12-09.
"""
import filecmp, json, os, shutil, subprocess, sys, time, uuid, zlib, struct

LIBEXEC = os.path.expanduser("~/.local/libexec/kwin-window-shot")
PY = os.path.join(LIBEXEC, "python")
DESKTOP = os.path.expanduser("~/.local/share/applications/kwin-window-shot.desktop")
SYS_PY = os.path.realpath(shutil.which("python3") or "/usr/bin/python3")


def setup(quiet=False):
    os.makedirs(LIBEXEC, exist_ok=True)
    fresh = not (os.path.exists(PY) and filecmp.cmp(SYS_PY, PY, shallow=False))
    if fresh:
        shutil.copy2(SYS_PY, PY)
    body = ("[Desktop Entry]\nType=Application\nName=KWin Window Shot\n"
            "Comment=Background capture of one window by id (KWin ScreenShot2)\n"
            f"Exec={PY}\nNoDisplay=true\nX-KDE-DBUS-Restricted-Interfaces=org.kde.KWin.ScreenShot2\n")
    old = open(DESKTOP).read() if os.path.exists(DESKTOP) else ""
    if old != body:
        os.makedirs(os.path.dirname(DESKTOP), exist_ok=True)
        open(DESKTOP, "w").write(body)
        fresh = True
    if fresh:
        for b in ("kbuildsycoca6", "kbuildsycoca5"):
            if shutil.which(b):
                subprocess.run([b], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                break
    if not quiet:
        print(f"authorized interpreter: {PY}\ndesktop file: {DESKTOP}")


def reexec_authorized():
    """Run the rest under the authorized interpreter copy."""
    if os.path.realpath(sys.executable) == os.path.realpath(PY):
        return
    setup(quiet=True)
    env = dict(os.environ, PYTHONHOME=sys.base_prefix)
    os.execve(PY, [PY, os.path.abspath(__file__), *sys.argv[1:]], env)


def list_windows():
    """KWin scripting has the window list; print() lands in the user journal."""
    tag = "KWSHOT" + uuid.uuid4().hex[:8]
    path = f"/tmp/{tag}.js"
    with open(path, "w") as f:
        f.write("for (const w of workspace.windowList()) { if (w.normalWindow || w.dialog) print('%s' + JSON.stringify({id: w.internalId.toString(), "
                "class: w.resourceClass, caption: w.caption, minimized: w.minimized, active: w === workspace.activeWindow, "
                "x: w.frameGeometry.x, y: w.frameGeometry.y, width: w.frameGeometry.width, height: w.frameGeometry.height})); }" % tag)
    q = shutil.which("qdbus6") or shutil.which("qdbus")
    since = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 2))
    sid = subprocess.run([q, "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.loadScript", path, tag],
                         capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run([q, "org.kde.KWin", f"/Scripting/Script{sid}", "org.kde.kwin.Script.run"], capture_output=True)
    subprocess.run([q, "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.unloadScript", tag], capture_output=True)
    os.unlink(path)
    out = []
    for _ in range(20):
        time.sleep(0.1)
        log = subprocess.run(["journalctl", "--user", "--since", since, "-o", "cat"], capture_output=True, text=True).stdout
        out = [json.loads(l.split(tag, 1)[1]) for l in log.splitlines() if tag in l]
        if out:
            break
    return out


def capture(win_id, decoration=False, shadow=False):
    import dbus
    iface = dbus.Interface(dbus.SessionBus().get_object("org.kde.KWin", "/org/kde/KWin/ScreenShot2"), "org.kde.KWin.ScreenShot2")
    r, w = os.pipe()
    opts = {"include-decoration": dbus.Boolean(decoration), "include-shadow": dbus.Boolean(shadow),
            "include-cursor": dbus.Boolean(False), "native-resolution": dbus.Boolean(True)}
    meta = iface.CaptureWindow(win_id, opts, dbus.types.UnixFd(w))
    os.close(w)
    chunks = []
    while (c := os.read(r, 1 << 20)):
        chunks.append(c)
    os.close(r)
    return {str(k): str(v) for k, v in meta.items()}, b"".join(chunks)


def to_png(meta, data, out):
    wd, ht, stride, fmt = int(meta["width"]), int(meta["height"]), int(meta["stride"]), int(meta["format"])
    # QImage formats 4/5/6 (RGB32, ARGB32, ARGB32_Premultiplied) are BGRA in memory on little-endian.
    if fmt not in (4, 5, 6):
        raise SystemExit(f"unexpected QImage format {fmt}")
    try:
        from PIL import Image
        Image.frombuffer("RGBA", (wd, ht), data, "raw", "BGRA", stride, 1).convert("RGB").save(out)
        return
    except ImportError:
        pass
    rows = bytearray()
    for y in range(ht):
        row = data[y * stride: y * stride + wd * 4]
        rgb = bytearray(wd * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = row[2::4], row[1::4], row[0::4]
        rows += b"\x00" + rgb
    chunk = lambda t, b: struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    with open(out, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", wd, ht, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b""))


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__); return
    if a[0] == "--setup":
        setup(); return
    if a[0] == "--list":
        wins = list_windows()
        if "--json" in a:
            print(json.dumps(wins, indent=1))
        else:
            for x in wins:
                print(f"{x['id']} | {x['class']} | {x['caption']}" + (" | minimized" if x["minimized"] else "") + (" | active" if x["active"] else ""))
        return
    reexec_authorized()
    decoration, shadow = "--decoration" in a, "--shadow" in a
    a = [x for x in a if x not in ("--decoration", "--shadow")]
    if a[0] == "--id":
        win_id, rest, name = a[1], a[2:], a[1]
    else:
        needle = a[0].lower()
        hits = [x for x in list_windows() if needle in x["class"].lower() or needle in x["caption"].lower()]
        if not hits:
            raise SystemExit(f"no window matches {a[0]!r}; see --list")
        hit = hits[0]
        if hit["minimized"]:
            raise SystemExit(f"{hit['caption']!r} is minimized; KWin does not render minimized windows")
        win_id, rest, name = hit["id"], a[1:], hit["caption"]
    out = rest[0] if rest else os.path.expanduser(f"~/Pictures/Screenshots/window-{time.strftime('%Y-%m-%dT%H-%M-%S')}.png")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    try:
        meta, data = capture(win_id, decoration, shadow)
    except Exception as e:  # dbus.DBusException
        raise SystemExit(f"capture failed: {e}")
    to_png(meta, data, out)
    print(out)
    print(f"{name} {meta['width']}x{meta['height']} scale {meta.get('scale', '1')}", file=sys.stderr)


if __name__ == "__main__":
    main()
