"""Stdio contract tests. Opt in to live subscription use with --sandbox (no desktop)."""
import json, subprocess, sys, time
from pathlib import Path

exe = Path(sys.argv[1]).resolve()
def server():
    return subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,encoding="utf-8")
def rpc(proc, name, fail=False, **args):
    req = dict(jsonrpc="2.0",id=1,method="tools/call",params=dict(name=name,arguments=args))
    proc.stdin.write(json.dumps(req)+"\n")
    proc.stdin.flush()
    reply=json.loads(proc.stdout.readline())["result"]
    assert reply["isError"]==fail,(name,reply)
    if not fail:
        return json.loads(reply["content"][0]["text"])

p=server()
try:
    info=rpc(p,"freefall_status")
    assert info["installed"] and not info["active"],info
    for name in ("app_direct","app_choose_picture","app_action","web_invoke","web_set_value",
                 "web_scroll_element","web_editor_insert","web_click","web_fill","web_scroll","web_reload"):
        rpc(p,name,True)
    start=dict(target="sandbox",commit=True,seconds=35,
               instruction="Click only the Green button once. Read the selection indicator. If it shows Green selected, report GREEN as one word using text1 ink. Otherwise report BLOCKED. Wait.")
    for case in (dict(commit=False),dict(instruction="/quit"),dict(instruction="x\n/quit"),
                 dict(target="web"),dict(target="app"),dict(target="windows"),dict(seconds=0),dict(hwnd=1)):
        rpc(p,"freefall_start",True,**{**start,**case})
    rpc(p,"freefall_stop",True,session="unknown")
    print("Offline input and retired-tool checks OK",flush=True)
    if "--sandbox" in sys.argv:
        state=rpc(p,"freefall_start",**start)
        sid=state["session"]
        try:
            rpc(p,"freefall_start",True,**start)
            rpc(p,"freefall_send",True,session="other",instruction="Skip")
            rpc(p,"freefall_send",True,session=sid,instruction="a\n/quit")
            other=server()
            try:
                rpc(other,"freefall_start",True,**start)
            finally:
                other.stdin.close()
                other.wait(timeout=10)
            end=time.monotonic()+32
            for index,word in enumerate(("green","blue"),1):
                while not state["reply"] and state["state"]!="ended" and time.monotonic()<end:
                    state=rpc(p,"freefall_status",session=sid,after=state["revision"],ms=2000)
                print(state,flush=True)
                assert state["reply"].lower().strip(" .!")==word and state["sent"]==index
                assert state["session"]==sid and state["batches"]>0
                if index==1:
                    state=rpc(p,"freefall_send",session=sid,instruction="Click the Blue button once. Read the indicator. If it shows Blue selected, report BLUE as one word with text1 ink. Otherwise report BLOCKED. Wait.")
        finally:
            state=rpc(p,"freefall_stop",session=sid)
            assert state["state"]=="ended",state
            rpc(p,"freefall_send",True,session=sid,instruction="Skip")
            print("Stopped:",state["reason"])
finally:
    p.stdin.close()
    p.wait(timeout=10)
