"""Checks applied by the host before every action, whichever driver carries it out."""
import win


class Stop(Exception):
    """End control of this target. The caller must look before going on."""


class WindowGuard:
    def __init__(self, hwnd, pid, title=None, needs_visible=False):
        self.hwnd, self.pid, self.title, self.needs_visible = hwnd, pid, title, needs_visible
        self.box = None
        self.check()
        l, t, r, b = win.rect(hwnd)
        self.box = r - l, b - t

    def check(self):
        h = self.hwnd
        if not win.user.IsWindow(h) or win.pid_of(h) != self.pid or not win.user.IsWindowVisible(h):
            raise Stop("target window is gone")
        if win.user.IsIconic(h):
            raise Stop("target window is minimized")
        if win.user.IsHungAppWindow(h):
            raise Stop("target application is not responding")
        front = win.user.GetForegroundWindow()
        if front and (front == h or win.user.GetAncestor(front, 3) == h):
            raise Stop("user took over the target window")
        if self.title and self.title not in win.title_of(h):
            raise Stop("target window shows something else")
        l, t, r, b = win.rect(h)
        if self.box and self.box != (r - l, b - t):
            raise Stop("target window was resized")
        # Browsers suspend a page that is completely covered and silently drop its input.
        if self.needs_visible and win.exposed(h) < .03:
            raise Stop("target window is completely covered")


class PageGuard:
    """Windowless pages have no user focus to protect. The driver confines them to one origin."""

    def check(self):
        pass


def region(value, size):
    """Parse 'x,y,width,height', several joined by ';'. Pointer actions outside them are refused."""
    if not value:
        return None
    boxes = []
    for part in value.split(";"):
        try:
            x, y, w, h = (int(v) for v in part.split(","))
        except ValueError:
            raise ValueError("region is x,y,width,height, several joined by ;") from None
        if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > size[0] or y + h > size[1]:
            raise ValueError("region lies outside the target")
        boxes.append((x, y, w, h))
    return boxes


def inside(boxes, action):
    if not boxes:
        return True
    points = [(action.get("x"), action.get("y")), (action.get("to_x"), action.get("to_y"))]
    return all(px is None or any(x <= px < x + w and y <= py < y + h for x, y, w, h in boxes) for px, py in points)
