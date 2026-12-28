"""Block until one delegated task has ended, then print its receipt once."""
import ctypes
import json
import os
from pathlib import Path
import sys
import time

RESULTS = Path(os.environ["LOCALAPPDATA"]) / "WindowsVisionMcp" / "results"


def alive(pid):
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x100000, False, pid)
    if not handle:
        return False
    running = kernel.WaitForSingleObject(ctypes.c_void_p(handle), 0) == 258
    kernel.CloseHandle(ctypes.c_void_p(handle))
    return running


def main(task):
    if len(task) != 32 or set(task) - set("0123456789abcdef"):
        raise SystemExit("Invalid task")
    receipt, owner = RESULTS / (task + ".json"), RESULTS / (task + ".owner")
    pid = int(owner.read_text()) if owner.is_file() else 0
    while not receipt.is_file():
        if not alive(pid) and not receipt.is_file():
            print(json.dumps({"task": task, "outcome": "attention", "detail": "control host ended; look at the target before doing anything again"}))
            return 1
        time.sleep(.2)
    sys.stdout.reconfigure(encoding="utf-8")
    print(receipt.read_text("utf-8"))
    receipt.unlink()
    owner.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
