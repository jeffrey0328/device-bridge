"""Admission test for control drivers: real work on throwaway targets while a monitor watches the user's input and focus.
A driver becomes usable on this computer only after it passes. Run: python tests/drivers.py [--window WxH] [--scale PERCENT] [driver-id ...]"""
import argparse
import functools
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "control"))
WORK = Path(tempfile.mkdtemp(prefix="device-bridge-test-"))
os.environ["DEVICE_BRIDGE_PROFILE"] = str(WORK / "profile")
import host
import safety
import win

win._bind(win.user, "GetSystemMetrics", win.ctypes.c_int, win.ctypes.c_int)
HARNESS = ROOT / "tests/harness/bin/run/BgHarness.exe"
EDGE = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft/Edge/Application/msedge.exe"
TITLE = "Device Bridge admission test"
PAGE = """<!doctype html><meta charset=utf-8><title>%s</title><style>body{margin:0;font:18px sans-serif}
#note{position:absolute;left:20px;top:80px;width:600px;height:220px;font:18px monospace;line-height:26px;padding:4px}
#save{position:absolute;left:20px;top:20px;width:120px;height:40px}</style><button id=save>Save</button>
<textarea id=note>first line\nsecond line</textarea><script>let dirty=false;
note.oninput=()=>dirty=true;save.onclick=e=>{dirty=false;fetch('/save',{method:'POST',body:JSON.stringify({text:note.value,trusted:e.isTrusted})})};
window.onbeforeunload=e=>{if(dirty){e.preventDefault();return 'x'}}</script>""" % TITLE
TEXT = "后台输入 test 123"
saves = []


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(PAGE.encode())

    def do_POST(self):
        saves.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *_):
        pass


def wait(test, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = test()
        if value:
            return value
        time.sleep(.1)
    raise AssertionError("Timed out")


def refused(call, text):
    try:
        reply = call()
    except (ValueError, safety.Stop) as e:
        reply = {"status": "refused", "reason": str(e)}
    assert reply.get("status") == "refused" and text in reply["reason"], reply


def act(session, **a):
    reply = host.handle("control_act", dict(session=session, commit=True, **a))
    assert reply["status"] == "sent", (a, reply)


def page_work(session, url, k=1):
    at = lambda x, y: dict(x=round(x * k), y=round(y * k))

    def save():
        n = len(saves)
        act(session, type="click", **at(80, 40))
        got = wait(lambda: saves[n:] and saves[n])
        assert got["trusted"]
        return got["text"]

    act(session, type="click", **at(60, 97))
    act(session, type="key", key="Home")
    act(session, type="type", text=TEXT + "\n")
    time.sleep(.3)
    assert save() == TEXT + "\nfirst line\nsecond line", saves[-1]
    act(session, type="click", **at(60, 97))
    act(session, type="key", key="Home")
    act(session, type="key", key="Delete", times=len(TEXT) + 1)
    time.sleep(.3)
    assert save() == "first line\nsecond line", saves[-1]
    act(session, type="click", count=2, **at(40, 97))
    act(session, type="type", text="1st")
    time.sleep(.3)
    assert save().replace("1st ", "1st").startswith("1stline"), saves[-1]
    if "drag" in host.sessions[session].actions:
        end = at(600, 97)
        act(session, type="drag", **at(24, 97), to_x=end["x"], to_y=end["y"])
        act(session, type="type", text="dragged")
        time.sleep(.3)
        assert save() == "dragged\nsecond line", saves[-1]
    picture = host.handle("control_observe", dict(session=session))
    assert len(picture["image"]) > 2000
    host.sessions[session].region = [(0, 0, 5, 5), (8, 0, 5, 5)]
    refused(lambda: host.handle("control_act", dict(session=session, commit=True, type="click", **at(60, 97))), "outside")
    host.sessions[session].region = None
    return at


def window_browser(info, url, size, scale):
    quiet = subprocess.STARTUPINFO()
    quiet.dwFlags, quiet.wShowWindow = 1, 4
    subprocess.Popen([str(EDGE), "--user-data-dir=" + str(WORK / "edge"), "--no-first-run", "--no-default-browser-check", "--disable-sync",
                      *([f"--force-device-scale-factor={scale}"] if scale else []), "--new-window", url], startupinfo=quiet)
    hwnd = wait(lambda: next((h for h in win.top_windows() if TITLE in win.title_of(h)), None), 20)
    pid = win.pid_of(hwnd)
    left = win.user.GetSystemMetrics(0) if win.user.GetSystemMetrics(80) > 1 and win.user.GetSystemMetrics(76) >= 0 else 0
    k = scale or win.user.GetDpiForWindow(hwnd) / 96
    win.user.SetWindowPos(hwnd, None, left + 300, 120, round(size[0] * k), round(size[1] * k), 0x50)
    cover = None
    try:
        time.sleep(1.2)
        s = host.handle("control_open", dict(commit=True, hwnd=hwnd, pid=pid, title=TITLE, driver=info["id"], unverified=True))["session"]
        begin = marker()
        at = page_work(s, url, k)
        refused(lambda: host.handle("control_act", dict(session=s, commit=True, type="click", x=300, y=-20)), "page area")
        refused(lambda: host.handle("control_act", dict(session=s, commit=True, type="key", key="ctrl+a")), "Not available")
        # An unsaved page must not disappear: the prompt is reported and answered, and the work survives.
        act(s, type="click", **at(60, 97))
        act(s, type="type", text="!")
        time.sleep(.3)
        win.user.PostMessageW(hwnd, 0x10, 0, 0)
        box = wait(lambda: win.popups(hwnd))[0]
        assert host.handle("control_observe", dict(session=s))["prompt"] is True
        refused(lambda: host.handle("control_act", dict(session=s, commit=True, type="type", text="x")), "prompt")
        l, t, r, b = win.rect(box)
        wl, wt, *_ = win.rect(win.children(hwnd, "Chrome_RenderWidgetHostHWND")[0])
        act(s, type="click", x=r - wl - 40, y=b - wt - 45)
        wait(lambda: not win.popups(hwnd))
        assert win.user.IsWindow(hwnd)
        n = len(saves)
        act(s, type="click", **at(80, 40))
        assert "!" in wait(lambda: saves[n:] and saves[n])["text"]
        end = marker()
        # Taking the window over ends control; completely covering it does too.
        front = win.user.GetForegroundWindow
        win.user.GetForegroundWindow = lambda: hwnd
        try:
            refused(lambda: host.handle("control_act", dict(session=s, commit=True, type="key", key="Home")), "took over")
        finally:
            win.user.GetForegroundWindow = front
        if info["needs_visible"]:
            cover = subprocess.Popen([str(HARNESS), "winforms", str(WORK / "cover.jsonl")])
            lid = wait(lambda: next((h for h in win.top_windows() if win.pid_of(h) == cover.pid and win.title_of(h)), None))
            x, y, x2, y2 = win.rect(hwnd)
            win.user.SetWindowPos(lid, None, x - 20, y - 20, x2 - x + 40, y2 - y + 40, 0x50)
            time.sleep(.5)
            refused(lambda: host.handle("control_act", dict(session=s, commit=True, type="key", key="Home")), "covered")
        host.handle("control_close", dict(session=s))
        return begin, end, pid
    finally:
        if cover:
            cover.kill()
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)


def background(info, url):
    refused(lambda: host.handle("control_open", dict(commit=True, url=url)), "Ask the user")
    s = host.handle("control_open", dict(commit=True, url=url, mode="background", driver=info["id"], unverified=True))["session"]
    begin = marker()
    page_work(s, url)
    act(s, type="key", key="ctrl+a")
    end = marker()
    host.handle("control_close", dict(session=s))
    return begin, end, None


def program(info, url):
    """A plain desktop program, reached through its own controls."""
    log = WORK / "program.jsonl"
    app = subprocess.Popen([str(HARNESS), "winforms", str(log)])
    try:
        hwnd = wait(lambda: next((h for h in win.top_windows() if win.pid_of(h) == app.pid and win.title_of(h)), None))
        s = host.handle("control_open", dict(commit=True, hwnd=hwnd, pid=app.pid, driver=info["id"], unverified=True))["session"]
        begin = marker()

        def element(text):
            rows = host.handle("control_observe", dict(session=s))["elements"].splitlines()
            return int(next(r for r in rows if text in r).split("[")[1].split("]")[0])

        act(s, type="type", element=element("Note"), text=TEXT)
        act(s, type="click", element=element("Save note"))
        act(s, type="click", element=element("Agree"))
        time.sleep(.5)
        end = marker()
        done = [json.loads(line) for line in log.read_text("utf-8").splitlines()]
        assert [(e["ev"], e["v"]) for e in done] == [("save", TEXT), ("check", True)], done
        host.handle("control_close", dict(session=s))
        return begin, end, app.pid
    finally:
        app.kill()


def marker():
    tick = win.ctypes.windll.kernel32.GetTickCount64
    tick.restype = win.ctypes.c_uint64
    return tick()


def interference(events, begin, end, pid):
    ready = next(e for e in events if e["ev"] == "ready")["v"]
    assert ready["hooks"] and ready["control"] == 2, "Monitor is blind"
    during = [e for e in events if begin <= e["t"] <= end]
    assert not [e for e in during if e["ev"] in ("injectedMouse", "injectedKey")], "Driver used system input"
    assert not [e for e in during if e["ev"] == "foreground" and pid and e["v"].endswith(f":{pid}")], "Driver took the foreground"
    polling = next(e for e in events if e["ev"] == "polling")["v"]
    assert polling["polls"] > 500, "Foreground was not watched"
    print(f"  foreground checked {polling['polls']} times, longest gap {polling['longestGapMs']} ms; "
          f"notices without a real change: {sum(e['ev'] == 'foregroundNotice' for e in during)}")
    summary = next(e for e in events if e["ev"] == "end")["v"]
    assert summary["unexplainedCursorTicks"] <= max(8, summary["ticks"] // 100), "Pointer moved without the user"


def admit(info, url, window, scale):
    log = WORK / (info["id"] + "-monitor.jsonl")
    monitor = subprocess.Popen([str(HARNESS), "monitor", str(log), "170"])
    try:
        time.sleep(1.2)
        test = background if "page" in info["targets"] else functools.partial(window_browser, size=window, scale=scale) if info["needs_visible"] else program
        begin, end, pid = test(info, url)
    finally:
        for s in host.sessions.values():
            s.stopped.set()
            s.driver.end()
        Path(str(log) + ".stop").write_text("")
        monitor.wait(10)
    interference([json.loads(line) for line in log.read_text("utf-8").splitlines()], begin, end, pid)
    try:
        passed = json.loads(host.VERIFIED.read_text("utf-8"))
    except (OSError, ValueError):
        passed = {}
    passed[info["id"]] = {"fingerprint": host.fingerprint(info["folder"]), "date": time.strftime("%Y-%m-%d %H:%M")}
    host.VERIFIED.write_text(json.dumps(passed, indent=1), "utf-8")


def window_size(text):
    width, height = (int(v) for v in text.lower().split("x"))
    if width < 700 or height < 450:
        raise argparse.ArgumentTypeError("the test page needs at least 700x450")
    return width, height


def scale_factor(text):
    percent = float(text.rstrip("%"))
    if not 100 <= percent <= 500:
        raise argparse.ArgumentTypeError("scale is a percentage from 100 to 500")
    return percent / 100


def main():
    parser = argparse.ArgumentParser(description="Admission test for control drivers.")
    parser.add_argument("drivers", nargs="*", metavar="driver-id")
    parser.add_argument("--window", type=window_size, default=(1000, 700), metavar="WxH",
                        help="visible test window size at 100%% scaling (default 1000x700)")
    parser.add_argument("--scale", type=scale_factor, metavar="PERCENT",
                        help="render the visible test window at this scaling (default: the display's)")
    options = parser.parse_args()
    site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=site.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{site.server_port}/"
    failed = 0
    try:
        for info in host.drivers().values():
            if options.drivers and info["id"] not in options.drivers:
                continue
            try:
                admit(info, url, options.window, options.scale)
                print(info["id"], "PASS")
            except Exception as e:
                if "is not installed" in str(e):
                    print(info["id"], "SKIP", str(e)[:200])
                    continue
                failed += 1
                import traceback
                frames = [f"{Path(f.filename).name}:{f.lineno}" for f in traceback.extract_tb(e.__traceback__)]
                print(info["id"], "FAIL", type(e).__name__, str(e)[:400], " < ".join(reversed(frames[-4:])))
    finally:
        site.shutdown()
        time.sleep(.5)
        shutil.rmtree(WORK, ignore_errors=True)
    return failed


if __name__ == "__main__":
    sys.exit(main())
