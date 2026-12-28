"""Adapter for trycua/cua cua-driver (MIT). Background delivery only; a refusal is passed on, never retried in front."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "control"))
import win
from sdk import Refused, Unknown, serve

EXE = Path(os.environ.get("CUA_DRIVER_EXE") or Path(os.environ["LOCALAPPDATA"]) / "WindowsVisionMcp/tools/cua-driver/cua-driver.exe")


class Driver:
    process = None

    def probe(self, hwnd, pid):
        if not EXE.is_file():
            return {"score": 0, "reason": "cua-driver.exe is not installed"}
        if win.class_of(hwnd).startswith("Chrome_WidgetWin"):
            return {"score": 5, "reason": "browser windows refuse its typing"}
        return {"score": 80, "reason": "desktop program"}

    def rpc(self, method, params):
        self.seq += 1
        self.process.stdin.write(json.dumps(dict(jsonrpc="2.0", id=self.seq, method=method, params=params)) + "\n")
        self.process.stdin.flush()
        for line in self.process.stdout:
            reply = json.loads(line)
            if reply.get("id") == self.seq:
                return reply.get("result") or {"isError": True, "content": [{"type": "text", "text": str(reply.get("error"))}]}
        raise Unknown("cua-driver ended")

    def call(self, tool, **args):
        reply = self.rpc("tools/call", dict(name=tool, arguments=args))
        text = "\n".join(c.get("text", "") for c in reply.get("content", []) if c["type"] == "text")
        data = reply.get("structuredContent") or {}
        if reply.get("isError"):
            if data.get("effect") in ("refused", "none") or data.get("status") == "refused":
                raise Refused(text[:240])
            raise Unknown(text[:240])
        return reply, data, text

    def open(self, hwnd, pid):
        if not EXE.is_file():
            raise Refused("cua-driver.exe is not installed")
        self.window = dict(pid=pid, window_id=hwnd)
        self.hwnd, self.seq = hwnd, 0
        env = dict(os.environ, CUA_DRIVER_RS_TELEMETRY_ENABLED="false", CUA_TELEMETRY_ENABLED="false")
        self.process = subprocess.Popen([str(EXE), "mcp", "--direct", "--legacy-mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, encoding="utf-8", env=env, creationflags=0x08000000)
        self.rpc("initialize", dict(protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="device-bridge", version="1")))
        self.process.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        self.process.stdin.flush()
        self.observe()
        return {"size": self.size}

    def observe(self):
        reply, data, text = self.call("get_window_state", **self.window, max_image_dimension=0)
        image = next((c["data"] for c in reply["content"] if c["type"] == "image"), None)
        if not image:
            raise RuntimeError("No picture")
        from base64 import b64decode
        head = b64decode(image[:64])
        self.size = [int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")]
        self.snapshot = data.get("snapshot_id") or re.search(r"\bs[0-9a-f]{8}\b", text)[0]
        rows = [line.strip() for line in text.splitlines() if re.search(r"\[\d+\]", line)]
        return {"png": image, "title": win.title_of(self.hwnd), "prompt": bool(win.popups(self.hwnd)), "elements": "\n".join(rows)}

    def where(self, element, x, y):
        if element is not None:
            return {"element_token": f"{self.snapshot}:{int(element)}"}
        if x is None or y is None:
            raise Refused("Give an element or a point")
        return dict(self.window, x=x, y=y)

    def act(self, type, element=None, x=None, y=None, **a):
        if type == "click":
            self.call("click", **self.where(element, x, y), count=int(a.get("count", 1)))
        elif type == "type":
            # Without a named field the text could land anywhere in the program.
            self.call("type_text", **self.where(element, x, y), text=a["text"])
        elif type == "key":
            target = self.where(element, x, y) if element is not None or x is not None else self.window
            for _ in range(max(1, min(100, int(a.get("times", 1))))):
                self.call("press_key", **target, key=str(a["key"]).lower())
        elif type == "scroll":
            dy = int(a["dy"])
            self.call("scroll", **self.where(element, x, y), direction="down" if dy > 0 else "up", amount=max(1, min(30, abs(dy) // 100)))
        else:
            raise Refused("Not supported")
        return {}

    def close(self):
        if self.process:
            self.process.stdin.close()
            try:
                self.process.wait(8)
            except subprocess.TimeoutExpired:
                self.process.kill()
        return {}


serve(Driver())
