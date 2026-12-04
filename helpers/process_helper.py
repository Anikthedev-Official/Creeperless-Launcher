import csv
import io
import os
import signal
import subprocess
import threading
import time
from helpers.platform_helper import IS_WINDOWS

_NO_WINDOW = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0


def _child_map():
    """{parent_pid: [child_pids]} for all processes."""
    kids = {}
    if IS_WINDOWS:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId | ConvertTo-Csv -NoTypeInformation"],
            capture_output=True, text=True, creationflags=_NO_WINDOW
        ).stdout
        for row in csv.DictReader(io.StringIO(out)):
            try:
                kids.setdefault(int(row["ParentProcessId"]), []).append(int(row["ProcessId"]))
            except (KeyError, ValueError):
                continue
    else:
        out = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout
        for line in out.splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                kids.setdefault(int(parts[1]), []).append(int(parts[0]))
    return kids


def _descendants(root_pid):
    kids = _child_map()
    out, stack = [], [root_pid]
    while stack:
        for child in kids.get(stack.pop(), []):
            out.append(child)
            stack.append(child)
    return out


def _signal(pids, sig):
    for pid in pids:
        try:
            os.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass


def kill_children(grace=3.0):
    """Stop everything the launcher spawned. Returns False if nothing was running."""
    pids = _descendants(os.getpid())
    if not pids:
        return False

    if IS_WINDOWS:
        for pid in pids:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                           capture_output=True, creationflags=_NO_WINDOW)
        return True

    _signal(pids, signal.SIGTERM)

    def _force():
        time.sleep(grace)
        _signal(pids, signal.SIGKILL)

    threading.Thread(target=_force, daemon=True).start()
    return True