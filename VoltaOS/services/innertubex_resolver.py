"""Local InnerTubeX worker. The caller retains the normal yt-dlp fallback."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError
import json
import os
from pathlib import Path
import re
import select
import subprocess
import threading
import time
from urllib.parse import urlsplit


class InnerTubeResolver:
    def __init__(self):
        self.launcher = Path.home() / ".local/lib/volta-innertubex/run"
        self._worker = None
        self._next_start = 0
        self.has_stream = False
        self._starting = threading.Lock()
        self._busy = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="innertubex")

    @property
    def installed(self):
        return os.name == "posix" and os.access(self.launcher, os.X_OK)

    def start(self):
        if not self.installed or not self._starting.acquire(blocking=False):
            return
        worker = self._worker
        if (worker is not None and worker.poll() is None) or time.monotonic() < self._next_start:
            self._starting.release()
            return
        try:
            future = self._executor.submit(self._prepare)
        except RuntimeError:
            self._starting.release()
            return
        future.add_done_callback(lambda _: self._starting.release())

    @property
    def preparing(self):
        return self._starting.locked()

    def request(self, video_id, validate):
        if not self.installed or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            return None
        self.start()
        return self._submit(self._resolve, video_id, validate)

    def _submit(self, task, *args):
        if not self._busy.acquire(blocking=False):
            return None
        try:
            future = self._executor.submit(task, *args)
        except RuntimeError:
            self._busy.release()
            return None
        future.add_done_callback(lambda _: self._busy.release())
        return future

    def _prepare(self):
        self._next_start = time.monotonic() + 30
        self.has_stream = False
        try:
            self._worker = subprocess.Popen(
                [str(self.launcher), "--volta-stream-probe"], stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
            )
            self._exchange("prepare", 28)
        except (OSError, ValueError):
            self._stop()

    def _resolve(self, video_id, validate):
        worker = self._worker
        if worker is None or worker.poll() is not None:
            return None
        try:
            result = self._exchange(video_id, 16)
            if not isinstance(result, dict) or not isinstance(result.get("url"), str):
                return None
            address = urlsplit(result["url"])
            if address.scheme != "https" or not (address.hostname or "").endswith(".googlevideo.com"):
                return None
        except (OSError, ValueError):
            self._stop()
            return None
        try:
            entry = validate(result)
            if entry is not None:
                self.has_stream = True
            return entry
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def _exchange(self, request, seconds):
        worker = self._worker
        worker.stdin.write(request + "\n")
        worker.stdin.flush()
        if not select.select([worker.stdout], [], [], seconds)[0]:
            raise TimeoutError
        return json.loads(worker.stdout.readline())

    def _stop(self):
        worker, self._worker = self._worker, None
        if worker is None:
            return
        if worker.poll() is None:
            try:
                worker.terminate()
                worker.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait()
            except ProcessLookupError:
                worker.wait()
        worker.stdin.close()
        worker.stdout.close()
