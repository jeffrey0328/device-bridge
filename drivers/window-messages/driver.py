"""Chromium windows, driven by messages posted to the window. The system pointer and keyboard are never used."""
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "control"))
import win
from sdk import Refused, png, serve

VK = {"enter": 0x0D, "backspace": 0x08, "delete": 0x2E, "home": 0x24, "end": 0x23, "left": 0x25, "right": 0x27,
      "up": 0x26, "down": 0x28, "pageup": 0x21, "pagedown": 0x22, "escape": 0x1B, "tab": 0x09}
EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2E}


def post(h, message, w, l):
    if not win.user.PostMessageW(h, message, w, l & 0xFFFFFFFF):
        raise Refused("The window did not accept the message")


def pack(x, y):
    return (int(y) & 0xFFFF) << 16 | int(x) & 0xFFFF


class Driver:
    prompt = None, 0

    def probe(self, hwnd, pid):
        chromium = win.class_of(hwnd).startswith("Chrome_WidgetWin")
        return {"score": 90 if chromium else 0, "reason": "browser window" if chromium else "not a browser window"}

    def open(self, hwnd, pid):
        self.hwnd = hwnd
        for _ in range(25):
            if win.children(hwnd, "Chrome_RenderWidgetHostHWND"):
                break
            time.sleep(.2)
        else:
            raise Refused("The page area is not available. Uncover the window first")
        # Input sent while a page is still being drawn is lost without a trace.
        end, before, still = time.monotonic() + 10, None, 0
        while still < 4 and time.monotonic() < end:
            now = win.picture(hwnd).tobytes()
            still = still + 1 if now == before else 0
            before = now
            time.sleep(.25)
        l, t, r, b = win.rect(self.page())
        return {"size": [r - l, b - t]}

    def observe(self):
        prompts = win.popups(self.hwnd)
        if prompts and prompts[0] != self.prompt[0]:
            self.prompt = prompts[0], time.monotonic()
        return {"png": png(self.picture()), "title": win.title_of(self.hwnd), "prompt": bool(prompts)}

    def picture(self):
        # Only the page and its prompts. Tabs, addresses and bookmarks are none of the model's business.
        left, top, *_ = win.rect(self.hwnd)
        l, t, r, b = win.rect(self.page())
        return win.picture(self.hwnd).crop((l - left, t - top, r - left, b - top))

    def page(self):
        found = win.children(self.hwnd, "Chrome_RenderWidgetHostHWND")
        if len(found) != 1:
            raise Refused("The page area is not available")
        return found[0]

    def at(self, x, y):
        """Window under a point of the picture: an open prompt first, otherwise the page. Never the browser's own bars."""
        left, top, *_ = win.rect(self.page())
        sx, sy = left + x, top + y
        for h in win.popups(self.hwnd):
            l, t, r, b = win.rect(h)
            if l <= sx < r and t <= sy < b:
                return h, sx - l, sy - t, sx, sy
        if win.popups(self.hwnd):
            raise Refused("Answer the open prompt first")
        h = self.page()
        l, t, r, b = win.rect(h)
        if not (l <= sx < r and t <= sy < b):
            raise Refused("Only the page area can be used, not the browser's own bars")
        return h, sx - l, sy - t, sx, sy

    def act(self, type, **a):
        return getattr(self, "do_" + type)(**a)

    def do_click(self, x, y, count=1, **_):
        h, cx, cy, *_ = self.at(x, y)
        if h in win.popups(self.hwnd):
            # Browsers ignore clicks on a prompt that has only just appeared.
            if h != self.prompt[0]:
                self.prompt = h, time.monotonic()
            time.sleep(max(0, self.prompt[1] + 1.2 - time.monotonic()))
        if count not in (1, 2, 3):
            raise Refused("count is 1, 2 or 3")
        post(h, 0x200, 0, pack(cx, cy))
        for i in range(count):
            post(h, 0x203 if i == 1 else 0x201, 1, pack(cx, cy))
            post(h, 0x202, 0, pack(cx, cy))
            time.sleep(.04)

    def do_drag(self, x, y, to_x, to_y, **_):
        h, x1, y1, *_ = self.at(x, y)
        h2, x2, y2, *_ = self.at(to_x, to_y)
        if h != h2:
            raise Refused("Both ends must lie in the same area")
        post(h, 0x200, 0, pack(x1, y1))
        post(h, 0x201, 1, pack(x1, y1))
        for i in range(1, 13):
            post(h, 0x200, 1, pack(x1 + (x2 - x1) * i / 12, y1 + (y2 - y1) * i / 12))
            time.sleep(.02)
        post(h, 0x202, 0, pack(x2, y2))

    def do_scroll(self, x, y, dy, **_):
        h, _x, _y, sx, sy = self.at(x, y)
        left = max(-3000, min(3000, int(dy)))
        while left:
            step = max(-120, min(120, left))
            post(h, 0x20A, (-step & 0xFFFF) << 16, pack(sx, sy))
            left -= step
            time.sleep(.02)

    def press(self, h, vk):
        code = win.user.MapVirtualKeyW(vk, 0) << 16 | (1 << 24 if vk in EXTENDED else 0) | 1
        post(h, 0x100, vk, code)
        post(h, 0x101, vk, code | 0xC0000000)
        time.sleep(.025)

    def do_key(self, key, times=1, **_):
        name = str(key).lower().replace("arrow", "").replace("return", "enter").replace(" ", "")
        if name not in VK:
            raise Refused("Not available here: " + str(key)[:40] + ". Key combinations are not supported by this driver")
        if win.popups(self.hwnd):
            raise Refused("Answer the open prompt first")
        for _ in range(max(1, min(200, int(times)))):
            self.press(self.page(), VK[name])

    def do_type(self, text, element=None, **_):
        if not isinstance(text, str) or not 0 < len(text) <= 8000:
            raise Refused("text must have 1..8000 characters")
        if win.popups(self.hwnd):
            raise Refused("Answer the open prompt first")
        h = self.page()
        for c in text.replace("\r\n", "\n"):
            if c == "\n":
                self.press(h, 0x0D)
                continue
            for unit in memoryview(c.encode("utf-16-le")).cast("H"):
                post(h, 0x102, unit, 1)
            time.sleep(.008)

    def close(self):
        return {}


serve(Driver())
