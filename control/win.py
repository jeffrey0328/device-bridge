"""Window facts and pixels shared by the host and by drivers. Sends no input."""
import ctypes
from ctypes import wintypes as wt

from PIL import Image

user = ctypes.WinDLL("user32", use_last_error=True)
gdi = ctypes.WinDLL("gdi32")
ENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def _bind(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = result, args


for spec in (("GetForegroundWindow", wt.HWND), ("IsWindow", wt.BOOL, wt.HWND), ("IsIconic", wt.BOOL, wt.HWND),
             ("IsWindowVisible", wt.BOOL, wt.HWND), ("IsHungAppWindow", wt.BOOL, wt.HWND),
             ("GetWindow", wt.HWND, wt.HWND, wt.UINT), ("GetAncestor", wt.HWND, wt.HWND, wt.UINT),
             ("WindowFromPoint", wt.HWND, wt.POINT), ("GetWindowRect", wt.BOOL, wt.HWND, ctypes.POINTER(wt.RECT)),
             ("GetWindowThreadProcessId", wt.DWORD, wt.HWND, ctypes.POINTER(wt.DWORD)),
             ("GetClassNameW", ctypes.c_int, wt.HWND, wt.LPWSTR, ctypes.c_int),
             ("GetWindowTextW", ctypes.c_int, wt.HWND, wt.LPWSTR, ctypes.c_int),
             ("EnumWindows", wt.BOOL, ENUM, wt.LPARAM), ("EnumChildWindows", wt.BOOL, wt.HWND, ENUM, wt.LPARAM),
             ("GetWindowLongW", wt.LONG, wt.HWND, ctypes.c_int), ("GetDC", wt.HDC, wt.HWND), ("ReleaseDC", ctypes.c_int, wt.HWND, wt.HDC),
             ("PrintWindow", wt.BOOL, wt.HWND, wt.HDC, wt.UINT),
             ("PostMessageW", wt.BOOL, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM),
             ("MapVirtualKeyW", wt.UINT, wt.UINT, wt.UINT), ("ShowWindow", wt.BOOL, wt.HWND, ctypes.c_int),
             ("SetWindowPos", wt.BOOL, wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT),
             ("SetForegroundWindow", wt.BOOL, wt.HWND), ("AttachThreadInput", wt.BOOL, wt.DWORD, wt.DWORD, wt.BOOL),
             ("SetProcessDpiAwarenessContext", wt.BOOL, ctypes.c_void_p)):
    _bind(user, *spec)
for spec in (("CreateCompatibleDC", wt.HDC, wt.HDC), ("CreateCompatibleBitmap", wt.HBITMAP, wt.HDC, ctypes.c_int, ctypes.c_int),
             ("SelectObject", wt.HGDIOBJ, wt.HDC, wt.HGDIOBJ), ("DeleteObject", wt.BOOL, wt.HGDIOBJ), ("DeleteDC", wt.BOOL, wt.HDC),
             ("GetDIBits", ctypes.c_int, wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT)):
    _bind(gdi, *spec)
user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))


def rect(h):
    r = wt.RECT()
    if not user.GetWindowRect(h, ctypes.byref(r)):
        raise RuntimeError("Window unavailable")
    return r.left, r.top, r.right, r.bottom


def pid_of(h):
    pid = wt.DWORD()
    user.GetWindowThreadProcessId(h, ctypes.byref(pid))
    return pid.value


def class_of(h):
    b = ctypes.create_unicode_buffer(256)
    user.GetClassNameW(h, b, 256)
    return b.value


def title_of(h):
    b = ctypes.create_unicode_buffer(512)
    user.GetWindowTextW(h, b, 512)
    return b.value


def top_windows():
    found = []
    user.EnumWindows(ENUM(lambda h, _: found.append(h) or True), 0)
    return [h for h in found if user.IsWindowVisible(h)]


def children(h, cls):
    found = []
    user.EnumChildWindows(h, ENUM(lambda c, _: found.append(c) or True), 0)
    return [c for c in found if user.IsWindowVisible(c) and class_of(c) == cls]


def popups(h):
    """Visible windows owned by h, front first: save prompts, menus, message boxes."""
    out = []
    for w in top_windows():
        # Click-through windows (address hints, tooltips) ask nothing of the user.
        if w != h and user.GetWindow(w, 4) == h and not user.GetWindowLongW(w, -20) & 0x20:
            l, t, r, b = rect(w)
            if r - l > 8 and b - t > 8:
                out.append(w)
    return out


def return_focus(taken_by, owner):
    """Give the foreground back to the window the user was in. Never used to bring a target forward."""
    me, other = ctypes.windll.kernel32.GetCurrentThreadId(), user.GetWindowThreadProcessId(taken_by, None)
    joined = user.AttachThreadInput(me, other, True)
    try:
        user.SetForegroundWindow(owner)
    finally:
        if joined:
            user.AttachThreadInput(me, other, False)
    return user.GetForegroundWindow() == owner


def exposed(h, columns=10, rows=8):
    """Share of the window that is not covered by other windows, sampled on a grid."""
    l, t, r, b = rect(h)
    seen = 0
    for i in range(columns):
        for j in range(rows):
            p = wt.POINT(int(l + (r - l) * (i + .5) / columns), int(t + (b - t) * (j + .5) / rows))
            seen += user.GetAncestor(user.WindowFromPoint(p), 2) == h
    return seen / (columns * rows)


def _print(h):
    l, t, r, b = rect(h)
    w, hh = r - l, b - t
    if w <= 0 or hh <= 0 or w * hh > 32_000_000:
        raise RuntimeError("Window size unavailable")
    screen = user.GetDC(None)
    memory = gdi.CreateCompatibleDC(screen)
    bitmap = gdi.CreateCompatibleBitmap(screen, w, hh)
    try:
        old = gdi.SelectObject(memory, bitmap)
        ok = user.PrintWindow(h, memory, 2)
        gdi.SelectObject(memory, old)
        header = (ctypes.c_int32 * 10)(40, w, -hh, 1 | 32 << 16, 0, 0, 0, 0, 0, 0)
        pixels = ctypes.create_string_buffer(w * hh * 4)
        if not ok or not gdi.GetDIBits(screen, bitmap, 0, hh, pixels, header, 0):
            raise RuntimeError("Window did not render")
        return Image.frombuffer("RGB", (w, hh), pixels, "raw", "BGRX", 0, 1).copy()
    finally:
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(memory)
        user.ReleaseDC(None, screen)


def picture(h):
    """The window plus its own prompts, without any other window that overlaps it."""
    image = _print(h)
    left, top, *_ = rect(h)
    for p in reversed(popups(h)):
        try:
            l, t, *_ = rect(p)
            image.paste(_print(p), (l - left, t - top))
        except RuntimeError:
            continue
    return image
