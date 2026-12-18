"""Stage 1 as a child process: output to a UTF-8 log, polled by the menu's modal operator, cancelled as a tree."""
import os
import subprocess

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def stage1_env() -> dict:
    env = dict(os.environ)
    env.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8", HF_HUB_DISABLE_SYMLINKS_WARNING="1")
    return env


class Stage1:
    def __init__(self):
        self.proc = None
        self.log_path = None
        self._log = None

    @property
    def pid(self) -> int | None:
        return self.proc.pid if self.proc else None

    def start(self, args: list, cwd: str, log_path: str) -> None:
        self.log_path = log_path
        self._log = open(log_path, "w", encoding="utf-8")
        self.proc = subprocess.Popen(args, cwd=cwd, stdout=self._log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     env=stage1_env(), creationflags=NO_WINDOW)

    def poll(self) -> int | None:
        code = self.proc.poll()
        if code is not None:
            self._close()
        return code

    def last_line(self) -> str:
        lines = tail(self.log_path, 1)
        return lines[-1] if lines else ""

    def cancel(self) -> None:
        """The whole process tree: a stray child must not keep the GPU."""
        if self.proc and self.proc.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.proc.pid)], capture_output=True,
                           creationflags=NO_WINDOW)
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                pass
        self._close()

    def _close(self):
        if self._log and not self._log.closed:
            self._log.close()


def tail(path: str | None, n: int) -> list[str]:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return [line.rstrip("\n") for line in fh.readlines() if line.strip()][-n:]
    except OSError:
        return []


def run_quick(args: list, cwd: str, timeout: float = 60) -> tuple[bool, str]:
    """A short stage-1 command (the cover): True when it exits 0; its output either way."""
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=stage1_env(), timeout=timeout, creationflags=NO_WINDOW)
        return p.returncode == 0, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
