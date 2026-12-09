---
name: screenshot
description: "Take a screenshot on Linux from the CLI: one named app window in the background (no focus, works when covered, KDE Wayland), full screen, monitor, select area, active window, delayed. Use the background window mode whenever the target is one app window, e.g. to check an app's UI. Flameshot for the rest."
---

# Screenshot

## One app window: use the background mode first

To see an app's window (checking a UI, before and after a change), capture that window by name. It does not focus, raise or move anything, so the user can keep working in it, and it captures a window that other windows cover. Do not focus the window and screenshot the desktop instead.

```bash
python3 "$CLAUDE_PLUGIN_ROOT/scripts/kwin-window-shot.py" --list                 # id | class | caption
python3 "$CLAUDE_PLUGIN_ROOT/scripts/kwin-window-shot.py" "<class or caption text>" [out.png]
python3 "$CLAUDE_PLUGIN_ROOT/scripts/kwin-window-shot.py" --id '{uuid}' [out.png]   # when the text matches several
# the same through the wrapper: screenshot.sh window:<text> [out.png], screenshot.sh window:list
```

The match is a case-insensitive substring of the window class or caption; the first hit wins. The PNG is the window's client area at native resolution; `--decoration` adds the title bar, `--shadow` the shadow. Default output `~/Pictures/Screenshots/window-<timestamp>.png`; the path goes to stdout, the window name and size to stderr. Then `Read` the PNG to look at it.

How it works (KDE Plasma 6 on Wayland; checked on KWin 6.6.7, 2026-12-09): KWin's `org.kde.KWin.ScreenShot2.CaptureWindow(<internalId>)` renders the one window itself. KWin answers only processes whose executable a `.desktop` file names with `X-KDE-DBUS-Restricted-Interfaces=org.kde.KWin.ScreenShot2`; anything else gets `Error.NoAuthorized`. So on first use the script copies the system Python to `~/.local/libexec/kwin-window-shot/python`, writes `~/.local/share/applications/kwin-window-shot.desktop` for that copy alone, runs `kbuildsycoca6`, and reruns itself under the copy (it re-copies after a Python upgrade). `--setup` does this explicitly. Window ids come from a throwaway KWin script whose `print()` output is read back from the user journal.

Limits: KDE Plasma Wayland only (on GNOME or X11 use `window` below with a delay). Minimized windows are not rendered: the script says so; ask before restoring one. `Error.InvalidWindow` means the id is stale: run `--list` again. Ruled out: `spectacle -a`/`-u` (active window or window under the cursor only, so the target has to be focused), `flameshot` (no window mode), grim (wlroots only, not KWin), the screenshot portal (asks the user).

## Just run the script

```bash
bash "$CLAUDE_PLUGIN_ROOT/scripts/screenshot.sh" <mode> [output_path] [--clipboard]
```

| Mode | Captures | Needs the user? |
|---|---|---|
| `full` | Whole desktop, all monitors | No |
| `monitor` | Monitor under the cursor | No |
| `region` | Dragged selection, captured on release | Yes |
| `annotate` | Dragged selection, then Flameshot's drawing toolbar | Yes |
| `geom:WxH+X+Y` | Fixed rectangle | No |
| `window:<text>` | One named window, in the background (KDE Wayland) | No |
| `window:list` | Lists windows for `window:<text>` | No |
| `window` | Active window | No |
| `delay:N` | Whole desktop after N seconds | No |

The default output is `~/Pictures/Screenshots/<ISO-timestamp>.png`. The script prints the path on success. `--clipboard` also copies the image.

`SCREENSHOT_DELAY=N` adds a delay to any mode, which gives the user time to focus a window. `SCREENSHOT_BACKEND` forces a backend.

Exit 1 means no backend or an unsupported mode. Exit 2 means nothing was captured, usually a cancelled selection: report that and do not retry.

## Backends

Flameshot is the default because it has the better CLI: it runs on GNOME, KDE and X11, writes raw PNG to stdout, and annotates during capture. It has no active-window mode, so `window` uses Spectacle or gnome-screenshot.

Selection order for everything else: Flameshot, Spectacle, grim (wlroots Wayland), gnome-screenshot.

## Direct commands

| Task | Flameshot | Spectacle | grim |
|---|---|---|---|
| Full | `flameshot full -r > out.png` | `spectacle -b -n -f -o out.png` | `grim out.png` |
| Monitor | `flameshot screen -r > out.png` | `spectacle -b -n -m -o out.png` | `grim -o <name> out.png` |
| Select area | `flameshot gui -s -r > out.png` | `spectacle -b -n -r -o out.png` | `grim -g "$(slurp)" out.png` |
| Active window | none | `spectacle -b -n -a -o out.png` | none |
| Window under cursor | none | `spectacle -b -n -u -o out.png` | none |
| Delay | `-d <milliseconds>` | `-d <milliseconds>` | `sleep` first |

## Notes

- Prefer `window:<text>` to `window`. In `window` mode the active window is often the terminal running this agent. Use `SCREENSHOT_DELAY=5` and tell the user to focus the target window.
- Spectacle window captures include the window shadow, so the image can be larger than the screen.
- `flameshot full --region` hung with no output on v13.3.0 under KDE Wayland (2026-11-07), so `geom:` captures the full screen and crops it with ImageMagick.
- Headless sessions cannot capture: report that and stop.
