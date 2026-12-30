"""Budget-friendly, audio-only batch STT adapters and a shared timed-word contract.

Provider payloads are untrusted. Do not expose response bodies, keys, media paths
or HTTP exception objects in job messages. No automatic same-provider retries.
"""
from __future__ import annotations

import math
import os
import re
import time
from pathlib import Path
from typing import Callable

import httpx

CLOUD_PROVIDERS = ("deepgram", "elevenlabs")
MODELS = {"deepgram": "nova-3", "elevenlabs": "scribe_v3"}
KEYS = {"deepgram": "DEEPGRAM_API_KEY", "elevenlabs": "ELEVENLABS_API_KEY"}
LABELS = {"deepgram": "Deepgram", "elevenlabs": "ElevenLabs"}
MAX_RESPONSE_BYTES = 32 * 1024 * 1024
MAX_WORDS = 100_000
MAX_SEGMENTS = 5000


class STTError(RuntimeError):
    def __init__(self, message: str, fallback_ok: bool = False):
        super().__init__(message)
        self.fallback_ok = fallback_ok


def configured_provider(provider: str) -> bool:
    return provider in KEYS and bool(os.environ.get(KEYS[provider], "").strip())


def default_provider() -> str:
    # UI recommendation only. Legacy API requests explicitly default to local.
    configured = os.environ.get("KLIPIN_STT_PRIMARY", "").strip().lower()
    if configured in ("local", *CLOUD_PROVIDERS):
        return configured
    return next((p for p in CLOUD_PROVIDERS if configured_provider(p)), "local")


def other_provider(provider: str) -> str | None:
    if provider in CLOUD_PROVIDERS:
        return CLOUD_PROVIDERS[1 - CLOUD_PROVIDERS.index(provider)]
    return None


def _speaker(value):
    if type(value) is int and 0 <= value <= 9999:
        return f"speaker_{value}"
    if isinstance(value, str) and re.fullmatch(r"(?:speaker_)?[0-9]{1,4}", value):
        return f"speaker_{int(value.removeprefix('speaker_'))}"
    return None


def _number(value):
    # JSON bools, strings, null, and non-finite floats are not timestamps.
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:
        return False


def _text(words):
    # Punctuation is supplied by STT, never generated. Preserve numeric text.
    return re.sub(r"\s+([,.;:!?%…])", r"\1", " ".join(w["word"] for w in words))


def _normalize(provider: str, payload: dict, duration: float, requested_language: str) -> dict:
    try:
        if not isinstance(payload, dict):
            raise ValueError
        if provider == "deepgram":
            channel = payload["results"]["channels"][0]
            alt = channel["alternatives"][0]
            raw_words = alt["words"]
            transcript = alt.get("transcript", "")
            language = channel.get("detected_language") or (alt.get("languages") or [None])[0]
        else:
            raw_words = payload["words"]
            transcript = payload.get("text", "")
            language = payload.get("language_code")
        if not isinstance(raw_words, list) or len(raw_words) > MAX_WORDS or not isinstance(transcript, str):
            raise ValueError
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        raise STTError(f"{LABELS[provider]} mengembalikan format transkrip yang tidak valid. Periksa provider sebelum mencoba lagi.") from None

    words = []
    dropped = 0
    for item in raw_words:
        if not isinstance(item, dict):
            dropped += 1
            continue
        if provider == "elevenlabs" and item.get("type") in ("spacing", "audio_event"):
            continue
        if provider == "elevenlabs" and item.get("type") not in (None, "word"):
            dropped += 1
            continue
        token = (item.get("punctuated_word") or item.get("word")) if provider == "deepgram" else item.get("text")
        start, end = item.get("start"), item.get("end")
        if not isinstance(token, str) or not token.strip() or len(token.strip()) > 100 or not _number(start) or not _number(end):
            dropped += 1
            continue
        # Tolerate only minor rounding at media edges; no invented timings.
        if start < -.05 or end > duration + .15 or start >= duration or end <= start:
            dropped += 1
            continue
        start, end = round(max(0., start), 3), round(min(duration, end), 3)
        if start >= end:
            dropped += 1
            continue
        speaker = _speaker(item.get("speaker") if provider == "deepgram" else item.get("speaker_id"))
        words.append({"start": start, "end": end, "word": " ".join(token.split()), "speaker": speaker})
    if not words and (transcript.strip() or dropped):
        raise STTError(f"{LABELS[provider]} tidak mengembalikan timestamp kata yang valid; subtitle tidak dibuat.")
    # Same-speaker grouping, limited cue length, source times preserved.
    words.sort(key=lambda w: (w["start"], w["end"]))
    segments = []
    group = []

    def flush():
        if not group:
            return
        segments.append({"start": group[0]["start"], "end": max(w["end"] for w in group),
                         "text": _text(group), "speaker": group[0]["speaker"], "words": group[:]})
        group.clear()

    for word in words:
        if group and (word["speaker"] != group[-1]["speaker"] or word["start"] - group[-1]["end"] > .7
                      or len(group) >= 8 or len(_text(group)) + len(word["word"]) > 88
                      or word["end"] - group[0]["start"] > 8
                      or group[-1]["word"].endswith((".", "?", "!"))):
            flush()
        group.append(word)
    flush()
    if len(segments) > MAX_SEGMENTS:
        raise STTError("Transkrip melebihi batas 5000 cue. Bagi video menjadi bagian yang lebih pendek.")
    # Do not confuse speech diarization with face identity.
    speaker_segments = []
    for seg in segments:
        if not seg["speaker"]:
            continue
        if speaker_segments and speaker_segments[-1]["speaker"] == seg["speaker"] and seg["start"] - speaker_segments[-1]["end"] <= .7:
            speaker_segments[-1]["end"] = max(speaker_segments[-1]["end"], seg["end"])
        else:
            speaker_segments.append({"speaker": seg["speaker"], "start": seg["start"], "end": seg["end"]})
    warnings = [f"{LABELS[provider]}: {dropped} entri kata tidak valid dilewati. Periksa subtitle."] if dropped else []
    if words and not speaker_segments:
        warnings.append(f"{LABELS[provider]} tidak memberikan label pembicara; framing visual tetap estimasi.")
    if not isinstance(language, str) or not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})?", language):
        language = requested_language if requested_language != "auto" else "und"
    return {"segments": segments, "speaker_segments": speaker_segments, "language": language,
            "engine": provider, "provider": provider, "model": MODELS[provider], "timing": "word",
            "warnings": warnings, "note": "Transkrip dan diarization AI perlu diperiksa sebelum publikasi."}


def _read_response(response: httpx.Response, provider: str, check: Callable[[], None]) -> dict:
    status = response.status_code
    label = LABELS[provider]
    if status != 200:
        reason = {
            400: "permintaan tidak valid", 401: "API key tidak valid", 402: "kuota/kredit tidak tersedia",
            403: "akses ditolak", 413: "audio terlalu besar", 429: "rate limit atau kuota tercapai",
        }.get(status, "layanan bermasalah" if status >= 500 else "request ditolak")
        raise STTError(f"{label}: {reason} (HTTP {status}).",
                       fallback_ok=status in (402, 429, 500, 502, 503, 504))
    body = bytearray()
    for chunk in response.iter_bytes():
        check()
        if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
            raise STTError(f"{label}: respons melebihi batas aman.")
        body.extend(chunk)
    try:
        import json
        parsed = json.loads(body)
    except (ValueError, UnicodeError):
        raise STTError(f"{label}: respons JSON tidak valid.") from None
    return parsed


def _request(provider: str, audio: Path, language: str, check, transport=None) -> dict:
    key = os.environ.get(KEYS[provider], "").strip()
    if not key:
        raise STTError(f"{LABELS[provider]} belum dikonfigurasi di environment server.")
    # Timeouts cover socket inactivity. No redirect or hidden retry; a timeout
    # after submission is ambiguous and must not automatically incur another bill.
    timeout = httpx.Timeout(connect=15, read=900, write=120, pool=15)
    try:
        with httpx.Client(timeout=timeout, transport=transport, follow_redirects=False) as client, audio.open("rb") as file:
            check()
            if provider == "deepgram":
                params = {"model": MODELS[provider], "language": "multi" if language == "auto" else language,
                          "punctuate": "true", "smart_format": "true", "diarize_model": "latest"}
                headers = {"Authorization": f"Token {key}", "Content-Type": "audio/flac",
                           "Content-Length": str(audio.stat().st_size)}

                def chunks():
                    while (chunk := file.read(128 * 1024)):
                        check()
                        yield chunk

                with client.stream("POST", "https://api.deepgram.com/v1/listen", params=params, headers=headers, content=chunks()) as response:
                    data = _read_response(response, provider, check)
            else:
                data_form = {"model_id": MODELS[provider], "diarize": "true", "timestamps_granularity": "word",
                             "tag_audio_events": "false"}
                if language != "auto":
                    data_form["language_code"] = language
                with client.stream("POST", "https://api.elevenlabs.io/v1/speech-to-text",
                                   headers={"xi-api-key": key}, data=data_form,
                                   files={"file": ("audio.flac", file, "audio/flac")}) as response:
                    data = _read_response(response, provider, check)
            check()
            return data
    except STTError:
        raise
    except (httpx.ConnectError, httpx.ConnectTimeout):
        raise STTError(f"{LABELS[provider]} tidak dapat dihubungi.", fallback_ok=True) from None
    except (httpx.TimeoutException, httpx.TransportError):
        raise STTError(f"{LABELS[provider]}: koneksi terputus atau timeout. Status tagihan tidak pasti; periksa provider sebelum retry.") from None
    except (httpx.HTTPError, ValueError, ImportError):
        raise STTError(f"{LABELS[provider]}: permintaan tidak dapat diproses.") from None


def transcribe_external(provider: str, use_fallback: bool, audio: Path, duration: float,
                        language: str, check, report, transport=None, reserve=None, settle=None) -> dict:
    """Run only an explicitly selected provider; optional bounded cross-provider failover."""
    if provider not in CLOUD_PROVIDERS:
        raise STTError("Provider STT tidak valid.")
    attempts = []
    warnings = []
    route = [provider]
    backup = other_provider(provider)
    if use_fallback:
        if not configured_provider(backup):
            raise STTError("Provider cadangan belum dikonfigurasi.")
        route.append(backup)
    for i, selected in enumerate(route):
        check()
        started = time.monotonic()
        report(12 if i == 0 else 62, f"Mengirim audio saja ke {LABELS[selected]} · menunggu respons STT")
        event = reserve(selected, duration) if reserve else None
        try:
            payload = _request(selected, audio, language, check, transport)
            result = _normalize(selected, payload, duration, language)
        except STTError as exc:
            if settle: settle(event, "failed")
            attempts.append({"provider": selected, "status": "failed", "elapsed_seconds": round(time.monotonic() - started, 2)})
            if i + 1 < len(route) and exc.fallback_ok:
                warnings.append(f"{exc} Mencoba provider cadangan.")
                continue
            if warnings:
                raise STTError(" ".join(warnings + [str(exc)])) from None
            raise
        except BaseException:
            if settle: settle(event, "unknown")
            raise
        if settle: settle(event, "ok")
        attempts.append({"provider": selected, "status": "ok", "elapsed_seconds": round(time.monotonic() - started, 2)})
        result.update(requested_provider=provider, attempts=attempts, source_duration_seconds=round(duration, 3), audio_bytes=audio.stat().st_size,
                      warnings=warnings + result["warnings"])
        # No automatic retry if the provider returns a valid empty transcript.
        report(95, f"Transkrip diterima dari {LABELS[selected]}")
        return result
    raise STTError("Transkripsi gagal.")
