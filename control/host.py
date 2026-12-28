"""Control host. Speaks JSON lines with the MCP server, owns safety, and leaves the how to replaceable drivers."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit
import uuid

from PIL import Image
import planner
import safety
import win

ROOT = Path(__file__).resolve().parent.parent
LOCAL = Path(os.environ["LOCALAPPDATA"]) / "WindowsVisionMcp"
RESULTS = LOCAL / "results"
VERIFIED = LOCAL / "drivers-verified.json"


def fingerprint(folder):
    digest = hashlib.sha256()
    for path in [*sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts),
                 ROOT / "control/sdk.py", ROOT / "control/win.py"]:
        digest.update(path.name.encode() + b"\0" + path.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()


def drivers():
    """Built-in drivers plus any the user drops into the local folder. Same id: the local one wins."""
    try:
        passed = json.loads(VERIFIED.read_text("utf-8"))
    except (OSError, ValueError):
        passed = {}
    found = {}
    for base in (ROOT / "drivers", LOCAL / "drivers"):
        for manifest in sorted(base.glob("*/driver.json")) if base.is_dir() else []:
            info = json.loads(manifest.read_text("utf-8-sig"))
            info["folder"] = manifest.parent
            info["verified"] = passed.get(info["id"], {}).get("fingerprint") == fingerprint(manifest.parent)
            found[info["id"]] = info
    return found


class Driver:
    def __init__(self, info):
        self.info = info
        command = [sys.executable if part == "{python}" else part for part in info["command"]]
        self.process = subprocess.Popen(command, cwd=info["folder"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=0x08000000,
                                        env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1"))
        self.lock = threading.Lock()

    def call(self, op, timeout=60, **args):
        with self.lock:
            timer = threading.Timer(timeout, self.process.kill)
            timer.start()
            try:
                self.process.stdin.write(json.dumps({"op": op, **args}) + "\n")
                self.process.stdin.flush()
                line = self.process.stdout.readline()
            except OSError:
                line = ""
            finally:
                timer.cancel()
        if not line:
            return {"status": "unknown" if op == "act" else "failed", "reason": "driver ended"}
        return json.loads(line)

    def end(self):
        if self.process.poll() is None:
            self.call("close", 20)
            try:
                self.process.wait(5)
            except subprocess.TimeoutExpired:
                self.process.kill()


def need(ok, why):
    if not ok:
        raise ValueError(why)


def choose(kind, target, wanted=None, unverified=False):
    """Ask each verified driver how well it suits this target and start the best one."""
    best, notes = None, []
    for info in drivers().values():
        if kind not in info["targets"] or (wanted and info["id"] != wanted):
            continue
        if not info["verified"] and not unverified:
            notes.append(f"{info['id']}: has not passed the non-interference test on this computer")
            continue
        d = Driver(info)
        reply = d.call("probe", 20, **target)
        score = reply.get("score", 0)
        notes.append(f"{info['id']}: {reply.get('reason', 'unavailable')}")
        if score > 0 and (best is None or score > best[0]):
            if best:
                best[1].end()
            best = score, d
        else:
            d.end()
    need(best, "No suitable driver. " + "; ".join(notes))
    return best[1]


class Session:
    def __init__(self, args):
        need(args.get("commit") is True, "Explicit authorization and commit=true required")
        self.id = uuid.uuid4().hex
        self.stopped = threading.Event()
        self.task = None
        self.own_window = False
        url, mode, hwnd = args.get("url"), args.get("mode"), args.get("hwnd")
        login = bool(args.get("login"))
        need(bool(url) != bool(hwnd), "Give either a url or a window (hwnd and pid)")
        if url:
            u = urlsplit(url)
            need(u.scheme in ("http", "https") and u.hostname and not u.username and not u.password, "Use an http(s) address without credentials")
            need(mode in ("visible", "background"), "Ask the user: operate a browser window they can watch (visible), or work without a window (background)?")
        else:
            need(mode in (None, "visible"), "An open window can only be operated visibly")
        if url and mode == "background":
            self.kind, target, self.guard = "page", {"url": url}, safety.PageGuard()
            self.driver = choose("page", target, args.get("driver"), args.get("unverified"))
            opened = {**target, "login": login}
        else:
            need(not login, "Sign in directly in the visible window")
            self.kind = "window"
            if url:
                hwnd = self.new_window(url, args.get("title"))
                own_windows.add((hwnd, win.pid_of(hwnd)))
            pid = args.get("pid") or (win.pid_of(hwnd) if url else 0)
            need(pid, "Window needs hwnd and pid")
            target = {"hwnd": hwnd, "pid": pid}
            self.hwnd = hwnd
            self.own_window = (hwnd, pid) in own_windows
            self.guard = safety.WindowGuard(hwnd, pid, args.get("title"))
            self.driver = choose("window", target, args.get("driver"), args.get("unverified"))
            self.guard.needs_visible = self.driver.info["needs_visible"]
            opened = target
        try:
            self.guard.check()
            reply = self.driver.call("open", 90, **opened)
            need("size" in reply, "Driver could not open the target: " + reply.get("reason", ""))
            self.size = tuple(reply["size"])
            self.region = safety.region(args.get("region"), self.size)
        except BaseException:
            self.driver.end()
            raise
        self.actions, self.keys = self.driver.info["actions"], self.driver.info["keys"]

    @staticmethod
    def new_window(url, title):
        """A separate window of the user's own browser, placed without activating it."""
        exe = next((p for p in (Path(os.environ.get(v, "")) / "Microsoft/Edge/Application/msedge.exe"
                                for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")) if p.is_file()), None)
        need(exe, "Edge not found")
        old, front = set(win.top_windows()), win.user.GetForegroundWindow()
        quiet = subprocess.STARTUPINFO()
        quiet.dwFlags, quiet.wShowWindow = 1, 4
        subprocess.Popen([str(exe), "--new-window", url], startupinfo=quiet)
        end = time.monotonic() + 20
        while time.monotonic() < end:
            new = [h for h in win.top_windows() if h not in old and win.class_of(h).startswith("Chrome_WidgetWin")
                   and win.title_of(h) and not win.user.GetWindow(h, 4)]
            if len(new) == 1 and (not title or title in win.title_of(new[0])):
                break
            time.sleep(.25)
        else:
            raise ValueError("Could not identify the new browser window. Look before trying again")
        h = new[0]
        count = win.user.GetSystemMetrics(80)
        left = win.user.GetSystemMetrics(0) if count > 1 and win.user.GetSystemMetrics(76) >= 0 else 0
        win.user.ShowWindow(h, 4)
        win.user.SetWindowPos(h, None, left + 80, 20, 1700, 1000, 0x50)
        # A browser the user is working in may bring its new window forward. Hand the focus straight back.
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            if win.user.GetForegroundWindow() == h and front and win.user.IsWindow(front):
                win.return_focus(h, front)
            time.sleep(.02)
        return h

    def info(self):
        out = {"session": self.id, "driver": self.driver.info["id"], "kind": self.kind, "size": self.size,
               "actions": self.actions, "keys": self.keys, "active": not self.stopped.is_set()}
        if self.kind == "window":
            out["hwnd"] = self.hwnd
        if self.task:
            out["task"] = self.task["state"]
        return out

    def observe(self):
        self.guard.check()
        reply = self.driver.call("observe", 30)
        if "png" not in reply:
            raise safety.Stop("no picture: " + reply.get("reason", ""))
        image = Image.open(io.BytesIO(base64.b64decode(reply["png"]))).convert("RGB")
        if image.size != self.size:
            raise safety.Stop("target size changed")
        self.last = reply
        note = ("Message from the page: " + reply["note"] + "\n") if reply.get("note") else ""
        return image, note + reply.get("elements", "")

    def act(self, action):
        need(not self.stopped.is_set(), "Session has ended")
        if action.get("type") not in self.actions:
            return {"status": "refused", "reason": "this driver offers " + ", ".join(self.actions)}
        missing = [n for n in planner.NEEDS[action["type"]] if action.get(n) is None and not (n in ("x", "y") and action.get("element") is not None)] if action["type"] in planner.NEEDS else []
        if missing:
            return {"status": "refused", "reason": "incomplete action, missing " + ", ".join(missing)}
        if not safety.inside(self.region, action):
            return {"status": "refused", "reason": "outside the authorized region"}
        if self.region and action.get("element") is not None:
            return {"status": "refused", "reason": "use points while a region is set"}
        self.guard.check()
        reply = self.driver.call("act", 60, **{k: v for k, v in action.items() if v is not None})
        return {k: reply[k] for k in ("status", "reason") if k in reply}

    def start(self, args):
        need(args.get("commit") is True, "Explicit authorization and commit=true required")
        need(not self.task or self.task["state"] != "running", "A task is already running")
        goal = str(args.get("instruction", "")).strip()
        need(0 < len(goal) <= 6000, "instruction must have 1..6000 characters")
        seconds = args.get("seconds") or 300
        need(15 <= seconds <= 1800, "Use 15..1800 seconds")
        brain = planner.Planner(args.get("model") or "")
        task = uuid.uuid4().hex
        self.task = {"id": task, "state": "running"}
        folder = RESULTS / task if args.get("record") else None
        if folder:
            folder.mkdir(parents=True)

        def record(step, image, reply):
            image.save(folder / f"{step:02}.jpg", quality=85)
            with (folder / "steps.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(reply, ensure_ascii=False) + "\n")

        def work():
            begun = time.monotonic()
            try:
                outcome, detail, steps = planner.run(brain, self, goal, seconds, self.stopped, record if folder else None)
            except safety.Stop as e:
                outcome, detail, steps = "attention", str(e), None
            except Exception as e:
                outcome, detail, steps = "attention", type(e).__name__, None
            receipt = {"task": task, "session": self.id, "outcome": outcome, "detail": detail, "steps": steps,
                       "driver": self.driver.info["id"], "model": brain.model["id"], "requests": brain.requests,
                       "seconds": round(time.monotonic() - begun, 1), "pictures": str(folder) if folder else None}
            RESULTS.mkdir(parents=True, exist_ok=True)
            temporary = RESULTS / (task + ".tmp")
            temporary.write_text(json.dumps(receipt, ensure_ascii=False), "utf-8")
            temporary.replace(RESULTS / (task + ".json"))
            self.task = {"id": task, "state": "finished", "outcome": outcome}

        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / (task + ".owner")).write_text(str(os.getpid()))
        threading.Thread(target=work, daemon=True).start()
        return {"task": task, "wait": [sys.executable, str(ROOT / "control/wait.py"), task],
                "note": "Run the wait command once in the background. It ends with a single receipt."}

    def close(self, window=False):
        """Release the driver. Only a window opened here may be closed, and never past an unanswered prompt."""
        self.stopped.set()
        end = time.monotonic() + 50
        while self.task and self.task["state"] == "running" and time.monotonic() < end:
            time.sleep(.1)
        self.driver.end()
        if not window:
            return {"closed": False, "released": True}
        need(self.kind == "window" and self.own_window, "Only a window opened here can be closed")
        if not win.user.IsWindow(self.hwnd):
            return {"closed": True, "released": True}
        win.user.PostMessageW(self.hwnd, 0x10, 0, 0)
        for _ in range(25):
            time.sleep(.1)
            if not win.user.IsWindow(self.hwnd):
                return {"closed": True, "released": True}
        return {"closed": False, "released": True, "hwnd": self.hwnd,
                "attention": "The window is still open, usually because changes are not saved. Open it again by hwnd and answer the prompt"}


sessions = {}
own_windows = set()  # Opened by this host, so it may also close them, even after a session was reopened by hwnd.


def handle(method, args):
    if method == "control_drivers":
        return {"drivers": [{k: d[k] for k in ("id", "name", "description", "targets", "actions", "keys", "verified")} for d in drivers().values()],
                "models": [{"id": m["id"], "credential": bool(planner.key_for(m))} for m in planner.models().values()]}
    if method == "control_open":
        need(not any(not s.stopped.is_set() for s in sessions.values()), "Close the current session first")
        s = Session(args)
        sessions.clear()
        sessions[s.id] = s
        return s.info()
    need(args.get("session") in sessions, "Unknown session")
    s = sessions[args["session"]]
    if method == "control_status":
        return s.info()
    if method == "control_close":
        return s.close(bool(args.get("window")))
    if method == "control_stop":
        s.stopped.set()
        return s.info()
    need(not s.task or s.task["state"] != "running", "The visual model is working. Stop it first")
    if method == "control_observe":
        image, text = s.observe()
        width = args.get("width") or 0
        if 0 < width < image.width:
            image = image.resize((width, round(image.height * width / image.width)))
        out = io.BytesIO()
        image.save(out, format="PNG")
        return {"size": s.size, "title": s.last.get("title"), "url": s.last.get("url"), "prompt": s.last.get("prompt"),
                "elements": text[:12000], "image": base64.b64encode(out.getvalue()).decode("ascii")}
    if method == "control_act":
        need(args.get("commit") is True, "commit=true required")
        action = {k: args.get(k) for k in ("type", "x", "y", "to_x", "to_y", "dy", "count", "text", "key", "times", "element")}
        return s.act(action)
    if method == "control_task":
        return s.start(args)
    raise ValueError("Unknown method")


def main():
    win._bind(win.user, "GetSystemMetrics", win.ctypes.c_int, win.ctypes.c_int)
    out = sys.stdout
    sys.stdout = sys.stderr
    try:
        for line in sys.stdin:
            request = json.loads(line)
            try:
                reply = {"result": handle(request["method"], request["args"])}
            except (ValueError, safety.Stop) as e:
                reply = {"error": str(e)}
            except Exception as e:
                reply = {"error": f"{type(e).__name__}: {e}"[:300]}
            out.write(json.dumps(reply) + "\n")
            out.flush()
    finally:
        for s in sessions.values():
            s.stopped.set()
            s.driver.end()


if __name__ == "__main__":
    main()
