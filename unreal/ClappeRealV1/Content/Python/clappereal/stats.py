"""Run measurements: how long each step took and on which machine. No Unreal imports, so it can be tested alone."""
import ctypes
import os
import platform
import subprocess
import time


class StepClock:
    """Measures the time between laps; each lap is one pipeline step."""

    def __init__(self, now=time.monotonic):
        self._now = now
        self._start = self._last = now()
        self.timings = {}

    def lap(self, step: str):
        t = self._now()
        self.timings[step] = round(t - self._last, 1)
        self._last = t

    @property
    def total(self) -> float:
        return round(self._last - self._start, 1)


def parse_nvidia_smi(text: str) -> list:
    """Parses `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits`."""
    gpus = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 3 and parts[1].isdigit():
            gpus.append({"name": parts[0], "vram_mb": int(parts[1]), "driver": parts[2]})
    return gpus


def _cpu_name() -> str:
    try:
        import winreg

        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    except Exception:  # not Windows, or the key is missing
        return platform.processor()


def _ram_gb() -> int:
    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong)
            for n in ("total", "avail", "total_page", "avail_page", "total_virtual", "avail_virtual", "avail_ext")
        ]

    try:
        status = MemoryStatus()
        status.length = ctypes.sizeof(MemoryStatus)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return round(status.total / 2**30)
    except Exception:
        return 0


def _gpus() -> list:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
        return parse_nvidia_smi(out)
    except Exception:  # no NVIDIA driver
        return []


def machine_info(engine_version: str = "") -> dict:
    return {
        "cpu": _cpu_name(),
        "threads": os.cpu_count(),
        "ram_gb": _ram_gb(),
        "gpus": _gpus(),
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "engine": engine_version,
    }


def _clock(seconds) -> str:
    seconds = int(round(seconds or 0))
    return f"{seconds // 60}:{seconds % 60:02d}"


def markdown_row(run: dict) -> str:
    """One table row for docs/performance.md."""
    clip = run.get("clip", {})
    steps = run.get("timings_s", {})
    machine = run.get("machine", {})
    gpu = ", ".join(f"{g['name']} {round(g['vram_mb'] / 1024)} GB" for g in machine.get("gpus", [])) or "?"
    target = run.get("target", "").rsplit("/", 1)[-1].split(".")[0]
    cells = [
        run.get("take", ""),
        target,
        f"{clip.get('seconds', 0):.1f} s",
        f"{run.get('body_frames', '?')}/{clip.get('frames', '?')}",
        _clock(steps.get("ingest")),
        _clock(steps.get("body_solve")),
        _clock(steps.get("export", 0) + steps.get("scene", 0)),
        _clock(run.get("total_s")),
        f"{machine.get('cpu', '?')}, {machine.get('ram_gb', '?')} GB RAM, {gpu}",
    ]
    return "| " + " | ".join(cells) + " |"


TABLE_HEADER = (
    "| Run | Character | Clip | Body frames | Ingest | Body solve | Export + scene | Total | Machine |\n"
    "|---|---|---|---|---|---|---|---|---|"
)

if __name__ == "__main__":
    # python clappereal/stats.py Saved/ClappeReal/runs.jsonl  -> table rows for docs/performance.md
    import json
    import sys

    print(TABLE_HEADER)
    with open(sys.argv[1], encoding="utf-8") as fh:
        for line in fh:
            run = json.loads(line)
            if run.get("ok"):
                print(markdown_row(run))
