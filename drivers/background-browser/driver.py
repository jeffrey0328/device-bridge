"""Pages in a windowless Edge with a dedicated profile. Confined to the origin that was opened."""
import base64
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "control"))
from playwright.sync_api import sync_playwright
from sdk import Refused, Unknown, serve

PROFILE = Path(os.environ.get("DEVICE_BRIDGE_PROFILE") or Path(os.environ["LOCALAPPDATA"]) / "WindowsVisionMcp" / "background-browser")
SIZE = {"width": 1400, "height": 900}
KEYS = {"left": "ArrowLeft", "right": "ArrowRight", "up": "ArrowUp", "down": "ArrowDown", "pageup": "PageUp", "pagedown": "PageDown",
        "enter": "Enter", "backspace": "Backspace", "delete": "Delete", "home": "Home", "end": "End", "escape": "Escape", "tab": "Tab"}
COMBOS = {"ctrl+a": "Control+a", "ctrl+z": "Control+z", "ctrl+home": "Control+Home", "ctrl+end": "Control+End"}


def origin(url):
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
        raise Refused("Use an http(s) address without credentials")
    return u.scheme, u.hostname, u.port


class Driver:
    play = context = page = None

    def probe(self, url):
        origin(url)
        return {"score": 90, "reason": "page without a window"}

    def open(self, url, login=False):
        self.home = origin(url)
        self.play = sync_playwright().start()
        PROFILE.mkdir(parents=True, exist_ok=True)
        # A window appears only when the user has to sign in personally.
        self.context = self.play.chromium.launch_persistent_context(
            str(PROFILE), channel="msedge", headless=not login, chromium_sandbox=True, accept_downloads=False,
            viewport=SIZE, args=["--disable-sync"])
        self.page = self.context.pages[0]
        self.context.on("page", lambda p: p.close() if p != self.page else None)
        self.messages = []
        self.page.on("dialog", self.dialog)
        self.page.goto(url, wait_until="load", timeout=45000)
        return {"size": [SIZE["width"], SIZE["height"]], "url": self.page.url}

    def dialog(self, d):
        # Never confirm on the page's behalf. Dismissing keeps the work; the text is reported with the next picture.
        self.messages.append(f"{d.type}: {d.message}"[:200])
        d.dismiss()

    def check(self):
        if origin(self.page.url) != self.home:
            raise Refused("The page left the address that was opened")

    def observe(self):
        said, self.messages = self.messages, []
        return {"png": base64.b64encode(self.page.screenshot(timeout=15000, caret="initial")).decode("ascii"), "title": self.page.title(),
                "url": self.page.url, "prompt": False, "note": "; ".join(said)}

    def act(self, type, **a):
        self.check()
        getattr(self, "do_" + type)(**a)
        self.page.wait_for_timeout(60)
        try:
            self.check()
        except Refused as e:
            raise Unknown(str(e)) from None
        return {}

    def do_click(self, x, y, count=1, **_):
        if count not in (1, 2, 3):
            raise Refused("count is 1, 2 or 3")
        self.page.mouse.click(x, y, click_count=count)

    def do_drag(self, x, y, to_x, to_y, **_):
        self.page.mouse.move(x, y)
        self.page.mouse.down()
        try:
            self.page.mouse.move(to_x, to_y, steps=12)
        finally:
            self.page.mouse.up()

    def do_scroll(self, x, y, dy, **_):
        self.page.mouse.move(x, y)
        self.page.mouse.wheel(0, max(-3000, min(3000, int(dy))))

    def do_key(self, key, times=1, **_):
        name = str(key).lower().replace("arrow", "").replace("return", "enter").replace("control", "ctrl").replace(" ", "")
        combo = COMBOS.get(name) or KEYS.get(name)
        if not combo:
            raise Refused("Not available here: " + str(key)[:40])
        for _ in range(max(1, min(200, int(times)))):
            self.page.keyboard.press(combo)

    def do_type(self, text, element=None, **_):
        if not isinstance(text, str) or not 0 < len(text) <= 8000:
            raise Refused("text must have 1..8000 characters")
        self.page.keyboard.type(text.replace("\r\n", "\n"))

    def close(self):
        try:
            if self.context:
                self.context.close()
        finally:
            if self.play:
                self.play.stop()
        return {}


serve(Driver())
