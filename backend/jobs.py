"""Durable local jobs. Requests and stage checkpoints are immutable/atomic.
One local server process per data directory; native model calls stop cooperatively.
"""
from __future__ import annotations
import json
import os
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

ACTIVE = {"queued", "running", "cancelling"}
RECOVERABLE = {"error", "interrupted", "cancelled"}
ID = re.compile(r"^[a-f0-9]{32}$")
CURRENT_JOB = ContextVar("klipin_job", default=None)


def capture(command, timeout, **kwargs):
    """Cancelable FFmpeg capture used for audio signal/VAD jobs."""
    active = CURRENT_JOB.get()
    if active is None:
        return subprocess.check_output(command, timeout=timeout, **kwargs)
    manager, job_id = active
    manager.check(job_id)
    process = subprocess.Popen(command, stdout=subprocess.PIPE, **kwargs)
    try:
        manager.attach(job_id, process)
        data, _ = process.communicate(timeout=timeout)
        manager.check(job_id)
        if process.returncode:
            raise subprocess.CalledProcessError(process.returncode, command, data)
        return data
    finally:
        if process.poll() is None:
            manager._stop(process)
        process.communicate()
        manager.detach(job_id)



class JobCancelled(BaseException):
    """Not caught by AI fallback handlers that catch Exception."""


class JobInterrupted(BaseException):
    pass


def atomic_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    try:
        with tmp.open("w", encoding="utf-8") as out:
            json.dump(value, out, ensure_ascii=False, allow_nan=False)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


class JobManager:
    def __init__(self, directory: Path):
        self.directory = directory
        self.lock = threading.RLock()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="klipin-worker")
        self.records = {}
        self.processes = {}
        self.handler = None
        self.closing = False
        for file in directory.glob("*/record.json"):
            if not ID.fullmatch(file.parent.name):
                continue
            record = read_json(file)
            if not isinstance(record, dict) or record.get("id") != file.parent.name:
                continue
            self.records[record["id"]] = record
            if record["status"] in ACTIVE:
                self._set(record["id"], status="interrupted", message="Server berhenti. Lanjutkan dari checkpoint terakhir.")

    def folder(self, job_id):
        return self.directory / job_id

    def _record(self, job_id):
        if job_id not in self.records:
            raise HTTPException(404, "Proses tidak ditemukan.")
        return self.records[job_id]

    def _set(self, job_id, **values):
        record = self._record(job_id)
        record.update(values, updated_at=time.time())
        atomic_json(self.folder(job_id) / "record.json", record)

    def get(self, job_id, detail=True):
        with self.lock:
            result = dict(self._record(job_id))
            if detail:
                directory = self.folder(job_id)
                result["request"] = read_json(directory / "request.json", {})
                result["result"] = read_json(directory / "result.json") if result["status"] == "done" else None
                result["checkpoints"] = sorted(p.stem for p in (directory / "checkpoints").glob("*.json"))
                result["completed_clips"] = len(list((directory / "clips").glob("klip-*.mp4")))
            return result

    def list(self):
        with self.lock:
            return sorted((dict(r) for r in self.records.values()), key=lambda r: r["updated_at"], reverse=True)

    def _capacity(self):
        if self.closing:
            raise HTTPException(503, "Server sedang berhenti.")
        if sum(r["status"] in ACTIVE for r in self.records.values()) >= 8:
            raise HTTPException(429, "Antrean penuh. Tunggu proses yang sedang berjalan.")

    def submit(self, kind, media_id, settings, label=""):
        with self.lock:
            self._capacity()
            job_id = uuid4().hex
            atomic_json(self.folder(job_id) / "request.json", {"kind": kind, "media_id": media_id, "settings": settings})
            self.records[job_id] = dict(id=job_id, kind=kind, media_id=media_id, label=label,
                                        created_at=time.time(), attempt=1)
            self._set(job_id, status="queued", progress=0, message="Menunggu antrean")
            self.pool.submit(self._execute, job_id, 1)
            return job_id

    def resume(self, job_id):
        with self.lock:
            record = self._record(job_id)
            if record["status"] not in RECOVERABLE:
                raise HTTPException(409, "Hanya proses terhenti, batal, atau gagal yang dapat dilanjutkan.")
            if not read_json(self.folder(job_id) / "request.json"):
                raise HTTPException(409, "Request lama tidak tersedia.")
            self._capacity()
            attempt = record["attempt"] + 1
            self._set(job_id, status="queued", message="Menunggu untuk melanjutkan checkpoint", attempt=attempt)
            self.pool.submit(self._execute, job_id, attempt)
            return self.get(job_id)

    def check(self, job_id):
        with self.lock:
            if self.closing:
                raise JobInterrupted()
            if self._record(job_id)["status"] in {"cancelling", "cancelled"}:
                raise JobCancelled()

    def update(self, job_id, **changes):
        with self.lock:
            self.check(job_id)
            record = self._record(job_id)
            if "progress" in changes:
                changes["progress"] = min(99, max(0, int(changes["progress"])))
            if any(record.get(k) != v for k, v in changes.items()):
                self._set(job_id, **changes)

    def checkpoint(self, job_id, name, value):
        with self.lock:
            self.check(job_id)
            atomic_json(self.folder(job_id) / "checkpoints" / (name + ".json"), value)

    def load_checkpoint(self, job_id, name):
        self.check(job_id)
        return read_json(self.folder(job_id) / "checkpoints" / (name + ".json"))

    def attach(self, job_id, process):
        with self.lock:
            self.processes[job_id] = process
            try:
                self.check(job_id)
            except BaseException:
                self._stop(process)
                self.processes.pop(job_id, None)
                raise

    def detach(self, job_id):
        with self.lock:
            self.processes.pop(job_id, None)

    @staticmethod
    def _stop(process):
        try:
            if process.poll() is None:
                process.kill()
        except OSError:
            pass

    def cancel(self, job_id):
        with self.lock:
            record = self._record(job_id)
            if record["status"] not in ACTIVE:
                raise HTTPException(409, "Proses tidak sedang berjalan.")
            if record["status"] == "queued":
                self._set(job_id, status="cancelled", message="Dibatalkan sebelum mulai")
            else:
                self._set(job_id, status="cancelling", message="Membatalkan; menunggu tahap aktif berhenti...")
                process = self.processes.get(job_id)
                if process:
                    self._stop(process)
            return self.get(job_id)

    def _execute(self, job_id, attempt):
        with self.lock:
            record = self._record(job_id)
            if self.closing or record["attempt"] != attempt or record["status"] != "queued":
                return
            self._set(job_id, status="running", message="Memulai / memulihkan proses", progress=2)
        context_token = CURRENT_JOB.set((self, job_id))
        try:
            request = read_json(self.folder(job_id) / "request.json")
            if not request:
                raise RuntimeError("Request tersimpan rusak.")
            result = self.handler(job_id, request)
            with self.lock:
                self.check(job_id)
                atomic_json(self.folder(job_id) / "result.json", result)
                self._set(job_id, status="done", progress=100, message="Selesai")
        except (JobCancelled, JobInterrupted, Exception) as exc:
            with self.lock:
                if self.closing or isinstance(exc, JobInterrupted):
                    self._set(job_id, status="interrupted", message="Server berhenti. Lanjutkan dari checkpoint terakhir.")
                elif isinstance(exc, JobCancelled) or self._record(job_id)["status"] == "cancelling":
                    self._set(job_id, status="cancelled", message="Dibatalkan; checkpoint yang selesai disimpan")
                else:
                    message = str(exc) if isinstance(exc, (ValueError, RuntimeError, HTTPException)) else "Pemrosesan gagal. Periksa video, ruang penyimpanan dan instalasi."
                    self._set(job_id, status="error", message=message[:500])
        finally:
            CURRENT_JOB.reset(context_token)
            self.detach(job_id)

    def shutdown(self):
        with self.lock:
            self.closing = True
            for job_id, record in self.records.items():
                if record["status"] in ACTIVE:
                    self._set(job_id, status="interrupted", message="Server berhenti. Lanjutkan dari checkpoint terakhir.")
            for process in self.processes.values():
                self._stop(process)
        self.pool.shutdown(wait=False, cancel_futures=True)
