import os
import time
import hashlib
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

CANCEL = threading.Event()


class DownloadCancelled(Exception):
    pass


def _sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def download_file(url, dest, sha1=None, retries=6, timeout=15, log_cb=None):
    """Download with retries + backoff. Skips files already on disk (and matching sha1)."""
    if os.path.isfile(dest) and (not sha1 or _sha1(dest) == sha1):
        return "skipped"

    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    last = None
    for attempt in range(retries):
        if CANCEL.is_set():
            raise DownloadCancelled()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "CreeperLess/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
                while True:
                    if CANCEL.is_set():
                        raise DownloadCancelled()
                    chunk = r.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
            if sha1 and _sha1(tmp) != sha1:
                raise IOError("sha1 mismatch")
            os.replace(tmp, dest)
            return "ok"
        except DownloadCancelled:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        except Exception as e:
            last = e
            if log_cb:
                log_cb(f"[Retry {attempt + 1}/{retries}] {os.path.basename(dest)}: {e}")
            if CANCEL.wait(min(2 ** attempt, 15)):  # sleep, but wake instantly on cancel
                raise DownloadCancelled()
    raise RuntimeError(f"{url}: {last}")


def download_many(tasks, workers=12, progress_cb=None, log_cb=None):
    """tasks = [(url, dest, sha1_or_None), ...]. Keeps going past failures, retries the
    failed ones once at the end, raises if some still fail or if cancelled."""
    total = len(tasks)
    done = 0

    def run(batch):
        nonlocal done
        bad = []
        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            futs = {pool.submit(download_file, u, d, s, 6, 15, log_cb): (u, d, s) for u, d, s in batch}
            for fut in as_completed(futs):
                try:
                    fut.result()
                    done += 1
                    if progress_cb:
                        progress_cb(done, total)
                except DownloadCancelled:
                    pass
                except Exception as e:
                    bad.append(futs[fut])
                    if log_cb:
                        log_cb(f"[Retry later] {e}")
                if CANCEL.is_set():
                    break
        finally:
            pool.shutdown(wait=True, cancel_futures=CANCEL.is_set())
        return bad

    failed = run(tasks)
    if CANCEL.is_set():
        raise DownloadCancelled("Install cancelled")
    if failed:
        if log_cb:
            log_cb(f"Retrying {len(failed)} failed files...")
        failed = run(failed)
        if CANCEL.is_set():
            raise DownloadCancelled("Install cancelled")
    if failed:
        raise RuntimeError(f"{len(failed)} files failed to download. Click INSTALL again to resume.")