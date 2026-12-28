"""Live check: a visual model does a whole journal task alone, through the installed MCP server. Uses model credit.
Run: python tests/task.py visible|background MODEL [server.exe]. The page is synthetic; visible mode opens a window of the everyday browser."""
import http.server
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parent.parent
MODE, MODEL = sys.argv[1:3]
SERVER = sys.argv[3] if len(sys.argv) > 3 else str(ROOT / "bin/WindowsVision.exe")
HARNESS = ROOT / "tests/harness/bin/run/BgHarness.exe"
OLD = "# 2026/12/25\n- 整理测试资料\n- 核对示例文档"
LINE = "- 视觉模型写入测试"
GOAL = (f"在左侧编辑框最顶部新增两行：第一行“# 2026/12/28”，第二行“{LINE}”，原有内容保持不变并排在下面。点“保存”，确认右侧保存记录出现第 1 次。"
        "然后只删除刚才新增的两行，让编辑框恢复为原来的内容，再点“保存”，确认右侧出现第 2 次，然后结束。不要改动其他文字。")
PAGE = """<!doctype html><meta charset=utf-8><title>Device Bridge journal test</title><style>body{margin:0;font:18px sans-serif;background:#f4f6f8}
main{display:flex;gap:24px;padding:24px}section{background:#fff;padding:18px;border-radius:8px}h2{margin:0 0 12px}
#note{width:640px;height:340px;font:18px/28px monospace;padding:8px;display:block}button{font-size:18px;padding:8px 26px;margin-top:14px}
#log div{border-bottom:1px solid #ddd;padding:8px 0;white-space:pre-wrap;width:330px;font-size:15px}</style><main><section><h2>工作日志</h2>
<textarea id=note spellcheck=false></textarea><button id=save>保存</button> <span id=state>已保存</span></section><section><h2>保存记录</h2><div id=log>暂无</div></section></main>
<script>note.value=%s;let n=0;note.oninput=()=>state.textContent='有未保存的修改';
save.onclick=async()=>{await fetch('/save',{method:'POST',body:JSON.stringify(note.value)});if(!n++)log.textContent='';
const d=document.createElement('div');d.textContent='第 '+n+' 次保存成功\\n'+note.value.slice(0,60);log.prepend(d);state.textContent='已保存'}</script>""" % json.dumps(OLD)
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


site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=site.serve_forever, daemon=True).start()
server = subprocess.Popen([SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")


def tool(name, **args):
    server.stdin.write(json.dumps(dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name=name, arguments=args))) + "\n")
    server.stdin.flush()
    reply = json.loads(server.stdout.readline())["result"]
    text = reply["content"][0]["text"]
    if reply["isError"]:
        raise RuntimeError(text)
    return json.loads(text)


log = Path(tempfile.mkdtemp()) / "monitor.jsonl"
monitor = subprocess.Popen([str(HARNESS), "monitor", str(log), "900"])
time.sleep(1.2)
session = None
tick = __import__("ctypes").windll.kernel32.GetTickCount64
tick.restype = __import__("ctypes").c_uint64
began = tick()
try:
    session = tool("control_open", commit=True, url=f"http://127.0.0.1:{site.server_port}/", mode=MODE, title="Device Bridge journal test")
    print("opened", {k: session.get(k) for k in ("driver", "size", "hwnd")})
    task = tool("control_task", session=session["session"], instruction=GOAL, model=MODEL, seconds=420, commit=True, record=True)
    receipt = subprocess.run(task["wait"], capture_output=True, encoding="utf-8", timeout=520).stdout.strip()
    print("receipt", receipt)
finally:
    ended = tick()
    if session:
        print("closed", tool("control_close", session=session["session"], window=MODE == "visible"))
    server.stdin.close()
    server.wait(30)
    Path(str(log) + ".stop").write_text("")
    monitor.wait(10)
    site.shutdown()
good = [f"# 2026/12/28\n{LINE}\n{OLD}", OLD]
flat = [[line for line in s.split("\n") if line.strip()] for s in saves]
print("saves:", json.dumps(saves, ensure_ascii=False))
print("exact:", saves == good, "| same lines ignoring blank ones:", flat == [g.split("\n") for g in good])
events = [json.loads(line) for line in log.read_text("utf-8").splitlines()]
tasked = [e for e in events if e["ev"] in ("injectedMouse", "injectedKey")]
print("injected events (kind, code, ms since start):", [(e["ev"], e["v"], e["t"] - events[0]["t"]) for e in tasked][:12], "| control began at", began - events[0]["t"], "ended at", ended - events[0]["t"])
print("system input used:", sum(e["ev"] in ("injectedMouse", "injectedKey") for e in events),
      "| foreground sequence:", [e["v"] for e in events if e["ev"] == "foreground"])
