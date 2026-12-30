"""Personal provider controls and conservative, durable admission accounting.

One worker/process per data directory. UTC day, no provider balance queries.
No secrets, transcripts, URLs, or file paths are stored in usage events.
"""
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Literal
from uuid import uuid4
import math
import time

from pydantic import BaseModel, ConfigDict, Field
from .jobs import atomic_json, read_json, ID


class ControlSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    stt_provider: Literal["local", "deepgram", "elevenlabs"] = "local"
    stt_fallback: bool = False
    ranking_mode: Literal["smart", "editorial", "ollama", "hermes"] = "smart"
    render_profile: Literal["fast", "balanced", "quality"] = "balanced"
    width: Literal[360, 720, 1080] = 720
    review_first: bool = True
    audio_daily_minutes: float = Field(default=120, ge=0, le=1440)
    hermes_daily_runs: int = Field(default=20, ge=0, le=1000)
    deepgram_usd_hour: float | None = Field(default=None, ge=0, le=10000)
    elevenlabs_usd_hour: float | None = Field(default=None, ge=0, le=10000)
    go_input_usd_million: float | None = Field(default=None, ge=0, le=10000)
    go_output_usd_million: float | None = Field(default=None, ge=0, le=10000)
    vercel_input_usd_million: float | None = Field(default=None, ge=0, le=10000)
    vercel_output_usd_million: float | None = Field(default=None, ge=0, le=10000)


class AdmissionLimit(RuntimeError):
    pass


def utc_day(timestamp=None):
    return datetime.fromtimestamp(time.time() if timestamp is None else timestamp, timezone.utc).date().isoformat()


class UsageLedger:
    def __init__(self, runtime: Path):
        self.root = runtime / "ai-control"
        self.root.mkdir(exist_ok=True, parents=True)
        self.settings_file = self.root / "settings.json"
        self.lock = RLock()

    def settings(self):
        with self.lock:
            # A corrupt settings file must not silently reset spending limits.
            value = read_json(self.settings_file)
            if value is None and self.settings_file.exists():
                raise RuntimeError("Pengaturan AI rusak. Periksa file settings.json sebelum melanjutkan.")
            return ControlSettings.model_validate(value or {}).model_dump()

    def set(self, settings):
        with self.lock:
            values = settings.model_dump()
            if values["stt_provider"] == "local":
                values["stt_fallback"] = False
            atomic_json(self.settings_file, values)
            return values

    def _events(self):
        events = []
        for p in self.root.glob("event-*.json"):
            value = read_json(p)
            if not isinstance(value, dict):
                raise RuntimeError("Jurnal penggunaan AI rusak; pemanggilan berbayar diblokir.")
            events.append(value)
        return sorted(events, key=lambda event: event["created_at"], reverse=True)

    def reserve(self, job_id, provider, seconds=0.):
        if provider not in {"deepgram", "elevenlabs", "hermes"} or not ID.fullmatch(job_id):
            raise ValueError("Invalid usage admission.")
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Invalid audio duration.")
        with self.lock:
            settings = self.settings()
            day = utc_day()
            events = [e for e in self._events() if e["day"] == day]
            audio = sum(e["audio_seconds"] for e in events)
            runs = sum(e["provider"] == "hermes" for e in events)
            if provider == "hermes":
                if runs >= settings["hermes_daily_runs"]:
                    raise AdmissionLimit("Batas run Hermes harian tercapai (UTC).")
            elif audio + seconds > settings["audio_daily_minutes"] * 60 + 1e-6 or settings["audio_daily_minutes"] == 0:
                raise AdmissionLimit("Batas durasi STT eksternal harian tercapai (UTC).")
            event_id = uuid4().hex
            atomic_json(self.root / f"event-{event_id}.json", {
                "id": event_id, "job_id": job_id, "provider": provider,
                "day": day, "created_at": time.time(), "status": "pending",
                "audio_seconds": round(seconds, 3), "usage": {}, "route": None,
                "rates": {k: v for k, v in settings.items() if "_usd_" in k},
            })
            return event_id

    def settle(self, event_id, status, route=None, usage=None):
        if not event_id or not ID.fullmatch(event_id):
            return
        if status not in {"ok","failed","unknown"}:
            raise ValueError("Invalid usage status.")
        path = self.root / f"event-{event_id}.json"
        with self.lock:
            event = read_json(path)
            if not event:
                return
            # A prior completed run may be polled again after a worker crash.
            if event["status"] == "ok" and status != "ok":
                return
            event.update(status=status, updated_at=time.time())
            if route in {"opencode-go","ai-gateway"}:
                event["route"] = route
            if usage:
                event["usage"] = {k: v for k, v in usage.items()
                                  if k in {"input_tokens","output_tokens","total_tokens","cache_read_tokens","cache_write_tokens"}
                                  and type(v) is int and 0 <= v <= 10**9}
            atomic_json(path, event)

    @staticmethod
    def estimate(event):
        # Failed or pending requests may still be billed, never present a zero
        # as an observed cost. Rates are user-entered estimates at admission.
        if event["status"] != "ok":
            return None
        rates = event["rates"]
        provider = event["provider"]
        if provider != "hermes":
            rate = rates.get(provider + "_usd_hour")
            return None if rate is None else event["audio_seconds"] / 3600 * rate
        route = {"opencode-go":"go", "ai-gateway":"vercel"}.get(event["route"])
        if not route:
            return None
        i, o = rates.get(route+"_input_usd_million"), rates.get(route+"_output_usd_million")
        u = event["usage"]
        if i is None or o is None or "input_tokens" not in u or "output_tokens" not in u:
            return None
        return (u["input_tokens"]*i + u["output_tokens"]*o)/1_000_000

    def snapshot(self):
        with self.lock:
            settings = self.settings()
            events = self._events()
            day = utc_day()
            today = [e for e in events if e["day"] == day]
            estimates = [self.estimate(e) for e in today]
            observed = {}
            for e in events:
                observed.setdefault(e["provider"], {"status": e["status"], "at": e["created_at"], "route": e["route"]})
                if e["route"]:
                    observed.setdefault(e["route"], {"status": e["status"], "at": e["created_at"]})
            return {"settings": settings, "day": day, "timezone": "UTC",
                    "today": {"audio_seconds": round(sum(e["audio_seconds"] for e in today),3),
                              "hermes_runs": sum(e["provider"]=="hermes" for e in today),
                              "requests":len(today),
                              "reported_tokens":sum(e["usage"].get("total_tokens",0) for e in today),
                              "unknown_token_runs":sum(e["provider"]=="hermes" and "total_tokens" not in e["usage"] for e in today),
                              "estimated_usd":round(sum(x for x in estimates if x is not None),6) if any(x is not None for x in estimates) else None,
                              "estimate_unknown_count":sum(x is None for x in estimates)},
                    "observed":observed, "recent":[{**{k:v for k,v in e.items() if k!="rates"}, "estimated_usd":self.estimate(e)} for e in events[:50]]}
