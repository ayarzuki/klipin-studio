"""Local-only API for Klipin Studio.

Run with ``python -m uvicorn backend.app:app --host 127.0.0.1 --port 8765``.
Media processing uses uploaded files. Audio-only cloud STT is explicitly opt-in;
local Whisper and SRT remain available. No remote video URLs are fetched by the worker.
"""
from __future__ import annotations

from .privacy import disable_onnx_telemetry
import importlib.util
import base64
import binascii
import zipfile
import io
from .intelligence import configured_model, semantic_rank, crop_keyframes, crop_expression
from .automation import transcript_candidates, signal_candidates, plan_motion
from .editorial import rank_editorial, embedding_supported, director_candidates
from .providers import hermes
from .control import ControlSettings, UsageLedger, AdmissionLimit
from .podcast import opening_duration, hook_title, podcast_options
from .advanced import choose_motion, distinct_candidates, review, safe_zoom
from .speaker import active_speaker_keyframes
from .landmarks import smart_speaker_keyframes, landmark_supported
from .captions import group_words
from .cinematic import cinematic_graphics
from .motion_scene import editorial_graphics
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import time
from .jobs import JobManager, atomic_json, read_json, ID, ACTIVE, RECOVERABLE, capture
from .providers import (CLOUD_PROVIDERS, STTError, configured_provider, default_provider,
                        other_provider, transcribe_external)
from .library import PersonalLibrary, clip_delivery, make_srt
import sys
from functools import lru_cache
from contextlib import asynccontextmanager
from typing import Literal
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path(__file__).resolve().parents[1]
MAX_UPLOAD_BYTES = int(os.environ.get("KLIPIN_MAX_UPLOAD_MB", "1024")) * 1024 * 1024
MAX_SOURCE_SECONDS = 7200
MAX_CLIP_SECONDS = 180
ALLOWED_MEDIA_ID = re.compile(r"^[a-f0-9]{32}$")
ALLOWED_EXPORT = re.compile(r"^[a-f0-9]{32}\.(mp4|zip)$")


class Word(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    word: str = Field(max_length=100)
    speaker: str | None = Field(default=None, pattern=r"^speaker_[0-9]{1,4}$")


class Caption(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    text: str = Field(max_length=1000)
    speaker: str | None = Field(default=None, pattern=r"^speaker_[0-9]{1,4}$")
    words: list[Word] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def valid_range(self):
        if self.end <= self.start:
            raise ValueError("Akhir subtitle harus setelah awal.")
        return self


class MotionCard(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    label: str = Field(default="SOROTAN", max_length=90)
    value: str = Field(max_length=180)
    kind: Literal["metric", "percentage", "steps", "comparison", "quote", "concept"] = "metric"
    secondary: str = Field(default="", max_length=100)
    motif: Literal["document","market","risk","insight"] = "insight"
    metric: float = Field(default=0, ge=0, le=1)
    layout: Literal["overlay","editorial","cinematic","compact"] = "overlay"

    @model_validator(mode="after")
    def valid_range(self):
        if self.end <= self.start:
            raise ValueError("Akhir kartu harus setelah awal.")
        return self


class CropPoint(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    time: float = Field(ge=0)
    x: float = Field(ge=0, le=1)
    y: float = Field(default=.5, ge=0, le=1)


class Broll(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    data: str = Field(max_length=1_600_000, pattern=r"^data:image/(jpeg|png);base64,")


class RenderRequest(BaseModel):
    openingEnabled: bool = False
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    start: float = Field(default=0, ge=0)
    end: float = Field(gt=0)
    aspect: Literal["9:16", "1:1", "16:9"] = "9:16"
    cropX: float = Field(default=0.5, ge=0, le=1)
    cropY: float = Field(default=0.5, ge=0, le=1)
    zoom: float = Field(default=1.0, ge=1, le=1.25)
    fit: Literal["cover", "contain"] = "cover"
    theme: Literal["studio", "bold", "clean"] = "studio"
    captions: list[Caption] = Field(default_factory=list, max_length=5000)
    captionsEnabled: bool = True
    motionEnabled: bool = True
    motionCards: list[MotionCard] = Field(default_factory=list, max_length=300)
    brand: str = Field(default="Klipin", max_length=50)
    title: str = Field(default="", max_length=120)
    wordHighlight: bool = True
    captionGroup: Literal["standard","punch"] = "standard"
    captionPosition: Literal["standard","safe"] = "standard"
    cropKeyframes: list[CropPoint] = Field(default_factory=list, max_length=60)
    broll: list[Broll] = Field(default_factory=list, max_length=6)
    normalizeAudio: bool = False
    renderProfile: Literal["fast","balanced","quality"] = "balanced"
    clipName: str = Field(default="", max_length=150)
    groundedDelivery: bool = False
    width: Literal[360, 720, 1080] = 720

    @model_validator(mode="after")
    def valid_range(self):
        if self.end <= self.start:
            raise ValueError("Akhir klip harus setelah awal.")
        if self.end - self.start > MAX_CLIP_SECONDS:
            raise ValueError(f"Durasi setiap klip maksimal {MAX_CLIP_SECONDS} detik.")
        return self


class TrackRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    aspect: Literal["9:16", "1:1", "16:9"] = "9:16"
    mode: Literal["speaker","light","face"] = "speaker"


class ClipCandidate(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    id: str = Field(max_length=80)
    start: float = Field(ge=0)
    end: float = Field(gt=0, le=7200)
    title: str = Field(max_length=150)
    text: str = Field(max_length=6000)


class RankRequest(BaseModel):
    candidates: list[ClipCandidate] = Field(min_length=1,max_length=20)


class BatchRequest(BaseModel):
    deliveryPackage: bool = False
    clips: list[RenderRequest] = Field(min_length=1,max_length=8)


class PreferencesRequest(BaseModel):
    export_directory: str = Field(default="", max_length=4096)


class ProjectRequest(BaseModel):
    media_id: str
    project: dict


class TranscribeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    language: str = Field(default="id", pattern=r"^(auto|[a-z]{2,3})$")
    model: Literal["tiny", "base", "small"] = "base"
    provider: Literal["local", "deepgram", "elevenlabs"] = "local"
    providerFallback: bool = False

    @model_validator(mode="after")
    def valid_provider_fallback(self):
        if self.provider == "local" and self.providerFallback:
            raise ValueError("Fallback cloud hanya berlaku untuk Deepgram atau ElevenLabs.")
        return self


class AutoRequest(TranscribeRequest):
    podcastPreset: Literal["clean", "cinematic", "hybrid", "legacy"] = "clean"
    openingEnabled: bool = True
    deliveryPackage: bool = False
    renderProfile: Literal["fast","balanced","quality"] = "balanced"
    targetDuration: Literal[15, 30, 45, 60, 90] = 30
    maxClips: int = Field(default=3, ge=1, le=8)
    aspect: Literal["9:16", "1:1", "16:9"] = "9:16"
    theme: Literal["studio", "bold", "clean"] = "studio"
    width: Literal[360, 720, 1080] = 720
    captions: list[Caption] = Field(default_factory=list, max_length=5000)
    transcriptMode: Literal["auto", "provided", "audio", "fresh"] = "auto"
    allowFallback: bool = True
    render: bool = True
    faceTracking: bool = True
    motionEnabled: bool = True
    captionsEnabled: bool = True
    normalizeAudio: bool = True
    wordHighlight: bool = True
    brand: str = Field(default="", max_length=50)
    titleOverlay: bool = False
    rankingMode: Literal["smart","editorial","ollama","hermes"] = "smart"
    framingMode: Literal["speaker","light","face"] = "speaker"
    graphicsMode: Literal["cinematic","editorial","overlay","compact"] = "cinematic"
    captionGroup: Literal["standard","punch"] = "punch"
    captionPosition: Literal["standard","safe"] = "standard"
    focus: str = Field(default="",max_length=180)
    smartZoom: bool = True

    @model_validator(mode="after")
    def podcast_defaults(self):
        if self.podcastPreset == "clean":
            self.motionEnabled = False
            self.brand = ""
        if self.podcastPreset == "hybrid":
            self.graphicsMode = "compact"
        return self


def probe(path: Path) -> dict:
    """Probe an uploaded file, with a timeout and no shell interpolation."""
    if not shutil.which("ffprobe"):
        raise RuntimeError("FFprobe belum tersedia. Instal FFmpeg dan buka ulang aplikasi.")
    try:
        process = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_streams", "-show_format", "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30, check=True,
        )
        data = json.loads(process.stdout)
        streams = data.get("streams", [])
        video = next(s for s in streams if s.get("codec_type") == "video")
        duration = float(data.get("format", {}).get("duration") or video.get("duration") or 0)
        width, height = int(video.get("width", 0)), int(video.get("height", 0))
        if not math.isfinite(duration) or not 0 < duration <= MAX_SOURCE_SECONDS:
            raise ValueError("Durasi video harus lebih dari 0 dan maksimal 2 jam.")
        if not 0 < width <= 16384 or not 0 < height <= 16384:
            raise ValueError("Dimensi video tidak didukung.")
        return {"duration": duration, "width": width, "height": height,
                "has_audio": any(s.get("codec_type") == "audio" for s in streams)}
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, StopIteration,
            json.JSONDecodeError, TypeError) as exc:
        raise ValueError("File tidak dapat dibaca sebagai video. Coba MP4 atau WebM yang valid.") from exc


def ass_time(value: float) -> str:
    centiseconds = max(0, round(value * 100))
    hours, rem = divmod(centiseconds, 360000)
    minutes, rem = divmod(rem, 6000)
    seconds, cs = divmod(rem, 100)
    return f"{hours}:{minutes:02}:{seconds:02}.{cs:02}"


def ass_text(text: str, line_width: int = 32) -> str:
    """Treat all user text literally; ASS override syntax never passes through."""
    clean = re.sub(r"[\\{}\x00-\x1f]", " ", text)
    words = clean.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if current and len(current) + len(word) + 1 > line_width:
            lines.append(current)
            current = word
        else:
            current = (current + " " + word).strip()
    if current:
        lines.append(current)
    return "\\N".join(lines)


def dimensions(settings: RenderRequest) -> tuple[int, int]:
    short = settings.width
    long = int(round(short * 16 / 9 / 2)) * 2
    return (short, long) if settings.aspect == "9:16" else ((long, short) if settings.aspect == "16:9" else (short, short))


def build_ass(settings: RenderRequest, width: int, height: int) -> str:
    """Caption and graphic templates are deterministic, not generated imagery."""
    font_size = max(20, round(min(width, height) * 0.062))
    colors = {"studio": "&H006795FF&", "bold": "&H0070FAD9&", "clean": "&H004D79FF&"}
    accent = colors[settings.theme]
    safe_margin = int(width * 0.08)
    caption_margin = .22 if settings.captionPosition == "safe" and settings.aspect == "9:16" else .14
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Arial,{font_size},&H00FFFFFF,{accent},&H00121010,&H80000000,-1,0,0,0,100,100,0,0,1,{font_size * .065:.2f},1,2,{safe_margin},{safe_margin},{round(height * caption_margin)},1
Style: Title,Arial,{round(font_size * 1.05)},{accent},&H00FFFFFF,&H00121010,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,8,{safe_margin},{safe_margin},{round(height * .075)},1
Style: Brand,Arial,{round(font_size * .45)},&H00FFFFFF,&H00FFFFFF,&H00121010,&H80000000,0,0,0,0,100,100,1,0,1,1,0,2,{safe_margin},{safe_margin},{round(height * .045)},1
Style: Card,Arial,{round(font_size * 1.25)},{accent},&H00FFFFFF,&H00121010,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    duration = settings.end - settings.start
    events: list[str] = []

    def add(layer: int, start: float, end: float, style: str, text: str):
        if end - start >= .02:
            events.append(f"Dialogue: {layer},{ass_time(start)},{ass_time(end)},{style},,0,0,0,,{text}")

    if settings.openingEnabled and settings.title.strip():
        # Position the hook above the caption safe area, with a bounded font size.
        stop = opening_duration(settings.start, settings.end)
        title = ass_text(settings.title.upper(), 19 if width < height else 30)
        lines = title.split(r"\N")
        longest = max(map(len, lines), default=1)
        fs = max(1, int(min(width * .09, width * 1.25 / max(1, longest),
                            height * .21 / (len(lines) * 1.1))))
        y = int(height * .60 - len(lines) * fs * 1.1)
        for i, line in enumerate(lines):
            colour = "&H52D1FF&" if i == len(lines)-1 else "&HFFFFFF&"
            tag = r"{\an7\pos(%d,%d)\fs%d\1c%s\bord2\shad2\q2}" % (
                safe_margin, y + round(i * fs * 1.1), fs, colour)
            add(4, 0, stop, "Title", tag + line)
    elif settings.title.strip():
        add(4, 0, duration, "Title", "{\\an7\\pos(%d,%d)}" % (safe_margin, round(height*.16)) + ass_text(settings.title, 27))
    if settings.brand.strip():
        add(5, 0, duration, "Brand", "{\\an7\\pos(%d,%d)}" % (safe_margin, round(height*.055)) + ass_text(settings.brand, 60))
    if settings.captionsEnabled:
        for caption in settings.captions:
            start = max(0, caption.start - settings.start)
            end = min(duration, caption.end - settings.start)
            if end <= start:
                continue
            text = ass_text(caption.text, 29 if settings.aspect == "9:16" else 48)
            if settings.wordHighlight and caption.words:
                # Only actual word timings are used. Display the active word group and
                # highlight the current word; do not infer timing from SRT text.
                words = [w for w in caption.words if w.end > w.start and w.word.strip()]
                if not words: add(6,start,end,"Caption",text)
                for group in group_words(words,settings.captionGroup):
                    for i,word in enumerate(group):
                        ws=max(start,word.start-settings.start);we=min(end,word.end-settings.start)
                        styled=' '.join(('{\\1c'+accent+'}'+ass_text(w.word,60)+'{\\r}') if j==i else ass_text(w.word,60) for j,w in enumerate(group))
                        if settings.captionGroup=="punch":styled=r"{\fscx97\fscy97\t(0,100,\fscx100\fscy100)}"+styled
                        add(6,ws,we,"Caption",styled)
            else:
                add(6, start, end, "Caption", text)
    if settings.motionEnabled:
        card_w = round(width * .84)
        card_h = round(min(height * .28, width * .46))
        x = round((width - card_w) / 2)
        y = round(height * .39)
        for card in settings.motionCards:
            start = max(opening_duration(settings.start, settings.end) if settings.openingEnabled else 0,
                        card.start - settings.start)
            end = min(duration, card.end - settings.start)
            if end <= start:
                continue
            def pos(px,py,slide):
                return f"\\move({px+slide},{py},{px},{py},0,230)" if slide else f"\\pos({px},{py})"
            def rect(layer, px, py, rw, rh, color, animated=False, delay=0, slide=0):
                if rw<1 or rh<1:return
                anim=r"\fscx1\t(0,360,\fscx100)" if animated else ""
                add(layer,start+delay,end,"Card",f"{{\\an7{pos(px,py,slide)}\\p1\\1c{color}\\bord0\\shad0\\fad(140,140){anim}}}m 0 0 l {rw} 0 {rw} {rh} 0 {rh}")
            def line(layer, text, px, py, fs, color, max_chars=36, align=5,delay=0,slide=0):
                add(layer,start+delay,end,"Card",f"{{\\an{align}{pos(px,py,slide)}\\fs{fs}\\1c{color}\\bord0\\fad(150,140)\\fscx95\\fscy95\\t(0,200,\\fscx100\\fscy100)}}"+ass_text(text,max_chars))
            def polygon(layer,pts,color,delay=0):
                if not pts:return
                px=min(x for x,y in pts);py=min(y for x,y in pts)
                relative=[(x-px,y-py) for x,y in pts]
                path="m %d %d l "%relative[0]+" ".join(f"{x} {y}" for x,y in relative[1:])
                add(layer,start+delay,end,"Card",f"{{\\an7\\pos({px},{py})\\p1\\1c{color}\\bord0\\shad0\\fad(140,140)}}"+path)
            if card.layout == "compact":
                text = card.value + ("  /  " + card.secondary if card.secondary else "")
                box_h = round(min(width, height) * .115)
                top = round(height * (.12 if settings.brand.strip() else .06))
                fs = round(min(box_h * .58, card_w * 1.38 / max(1,len(text))))
                rect(1, x, top, card_w, box_h, "&H241C17&")
                rect(2, x, top, max(3,round(width*.008)), box_h, accent)
                line(3, text, width//2, top+box_h//2, max(1,fs), "&HFFFFFF&", 300)
                continue
            if card.layout=="cinematic":
                cinematic_graphics(card,width,height,accent,rect,line,polygon)
                continue
            if card.layout=="editorial":
                editorial_graphics(card,width,height,accent,rect,line,polygon)
                continue
            if card.kind=="concept":
                # Classic overlay leaves source visible outside the panel.
                rect(2,round(width*.11),round(height*.30),round(width*.78),round(height*.36),"&H342B23&")
                line(2,card.label.upper(),width//2,round(height*.33),max(14,round(font_size*.47)),"&HC9D1D8&",40)
                symbols={"document":"▤","market":"▥","risk":"!","insight":"✦"}
                line(3,symbols[card.motif],width//2,round(height*.46),round(min(width,height)*.19),accent)
                line(3,card.value.upper(),width//2,round(height*.60),max(16,round(font_size*.85)),"&HFFFFFF&",25)
                rect(3,round(width*.31),round(height*.64),round(width*.38),max(3,round(height*.006)),accent,True)
                continue
            rect(1,x,y,card_w,card_h,"&H241C17&")
            rect(2,x+round(card_w*.065),y+round(card_h*.10),round(card_w*.10),max(2,round(card_h*.025)),accent)
            line(2,card.label.upper(),x+round(card_w*.065),y+round(card_h*.18),max(13,round(font_size*.43)),"&HC9D1D8&",40,7)
            if card.kind=="comparison" and card.secondary:
                fs=max(12,min(round(font_size*.85),round(card_w*.42/max(len(card.value),len(card.secondary),5)*1.55)))
                line(3,card.value,x+round(card_w*.27),y+round(card_h*.58),fs,"&HFFFFFF&",21)
                line(3,"vs",width//2,y+round(card_h*.58),round(font_size*.85),accent)
                line(3,card.secondary,x+round(card_w*.73),y+round(card_h*.58),fs,accent,21)
                rect(2,x+round(card_w*.08),y+round(card_h*.83),round(card_w*.36),max(2,round(card_h*.025)),"&H777777&",True)
                rect(2,x+round(card_w*.56),y+round(card_h*.83),round(card_w*.36),max(2,round(card_h*.025)),accent,True)
            elif card.kind=="quote":
                line(3,card.value,width//2,y+round(card_h*.57),max(15,round(font_size*.66)),"&HFFFFFF&",31)
            else:
                fs=max(14,min(round(font_size*1.12),round(card_w*.85/max(5,len(card.value))*1.55)))
                line(3,card.value,width//2,y+round(card_h*.57),fs,accent,26)
                if card.kind=="percentage":
                    bx=x+round(card_w*.09); by=y+round(card_h*.83); bw=round(card_w*.82); bh=max(3,round(card_h*.045))
                    rect(2,bx,by,bw,bh,"&H635A52&")
                    rect(3,bx,by,round(bw*card.metric),bh,accent,True)
                elif card.kind=="steps":
                    n=max(1,min(10,round(card.metric*10)))
                    for j in range(n):
                        bw=round(card_w*.075); gap=round(card_w*.09)
                        rect(3,x+round((card_w-n*gap)/2)+j*gap,y+round(card_h*.83),bw,max(3,round(card_h*.045)),accent,True)
    return header + "\n".join(events) + "\n"


def default_runtime():
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "KlipinStudio"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "KlipinStudio"
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "klipin-studio"


def create_app(data_dir: Path | None = None, *, stt_transport=None, hermes_transport=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        yield
        manager.shutdown()

    app = FastAPI(title="Klipin Local Worker", version="0.7.4+podcast.1", docs_url="/api/docs", redoc_url=None, lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
    runtime = Path(data_dir or os.environ.get("KLIPIN_DATA_DIR") or default_runtime()).resolve()
    media_dir, export_dir, work_dir = [runtime / name for name in ("media", "exports", "jobs")]
    for directory in (media_dir, export_dir, work_dir):
        directory.mkdir(parents=True, exist_ok=True)
    manager = JobManager(work_dir)
    library = PersonalLibrary(runtime,manager)
    ledger = UsageLedger(runtime)
    app.state.runtime = runtime
    app.state.jobs = manager

    @app.middleware("http")
    async def local_request_guard(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if origin:
                parsed = urlparse(origin)
                # API mutations must originate from this local application's page.
                if parsed.netloc.lower() != request.url.netloc.lower() or parsed.scheme not in {"http", "https"}:
                    return JSONResponse({"detail": "Permintaan harus berasal dari halaman Klipin yang sama."}, 403)
            length = request.headers.get("content-length")
            if length:
                try:
                    if int(length) > MAX_UPLOAD_BYTES + 2 * 1024 * 1024:
                        return JSONResponse({"detail": "Ukuran unggahan melebihi batas."}, 413)
                except ValueError:
                    return JSONResponse({"detail": "Content-Length tidak valid."}, 400)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def get_media(media_id: str) -> tuple[Path, dict]:
        if not ALLOWED_MEDIA_ID.fullmatch(media_id):
            raise HTTPException(404, "Video tidak ditemukan.")
        path, meta = media_dir / (media_id + ".media"), media_dir / (media_id + ".json")
        if not path.is_file() or not meta.is_file():
            raise HTTPException(404, "Video tidak ditemukan. Unggah kembali sumbernya.")
        return path, json.loads(meta.read_text(encoding="utf-8"))

    def update_job(job_id: str, **changes):
        manager.update(job_id, **changes)

    def submit_job(kind, media_id, settings, label=""):
        with manager.lock:
            if media_id: get_media(media_id)
            return manager.submit(kind, media_id, settings.model_dump(), label)

    def stt_status():
        return {"local": {"configured": importlib.util.find_spec("faster_whisper") is not None, "model": "Whisper CPU", "cloud": False},
                "deepgram": {"configured": configured_provider("deepgram"), "model": "nova-3", "cloud": True},
                "elevenlabs": {"configured": configured_provider("elevenlabs"), "model": "scribe_v3", "cloud": True}}

    def validate_external(settings):
        if settings.provider not in CLOUD_PROVIDERS:
            return
        if not configured_provider(settings.provider):
            raise HTTPException(503, f"Provider {settings.provider} belum dikonfigurasi di environment server.")
        if settings.providerFallback and not configured_provider(other_provider(settings.provider)):
            raise HTTPException(503, "Provider cadangan belum dikonfigurasi. Nonaktifkan fallback atau siapkan API key cadangan.")

    @app.get("/api/health")
    def health():
        providers = stt_status()
        return {"ok": True, "ffmpeg": bool(shutil.which("ffmpeg") and shutil.which("ffprobe")),
                "asr_available": providers["local"]["configured"],
                "stt_available": any(p["configured"] for p in providers.values()),
                "stt_providers": providers, "stt_default_provider": default_provider(),
                "hermes": hermes.status(),
                "mode": "local", "version": "0.7.4+podcast.1", "auto_pipeline": True, "embedding_supported": embedding_supported(), "speaker_estimation": True, "landmark_available": landmark_supported(), "personal_local": True, "vision_available": importlib.util.find_spec("cv2") is not None, "semantic_configured": bool(configured_model()), "max_upload_mb": MAX_UPLOAD_BYTES // (1024 * 1024),
                "max_clip_seconds": MAX_CLIP_SECONDS}

    @app.get("/api/control")
    def control_status():
        value = ledger.snapshot()
        value["providers"] = stt_status()
        value["hermes"] = hermes.status()
        value["ollama_configured"] = bool(configured_model())
        records = manager.list()[:100]
        quality = {"recent_jobs":len(records), "failed_jobs":sum(r["status"]=="error" for r in records),
                   "review_clips":0,"reviewed_plans":0,"total_clips":0}
        for record in records:
            if record.get("kind")=="auto" and record.get("status")=="done":
                result = read_json(manager.folder(record["id"])/"result.json", {}) or {}
                q = result.get("quality") or {}
                if q:
                    quality["review_clips"] += q.get("review_count",0)
                    quality["total_clips"] += q.get("clip_count",0)
                    quality["reviewed_plans"] += 1
        value["quality"] = quality
        return value

    @app.put("/api/control/settings")
    def control_settings(settings: ControlSettings):
        return ledger.set(settings)

    @app.post("/api/control/hermes-check")
    def control_preflight():
        try:
            return hermes.check_profile(hermes_transport)
        except hermes.DirectorError as exc:
            raise HTTPException(503, str(exc)) from None

    @app.post("/api/upload")
    async def upload(file: UploadFile = File(...)):
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise HTTPException(503, "FFmpeg belum tersedia. Instal FFmpeg lalu buka ulang aplikasi.")
        media_id = uuid4().hex
        target = media_dir / (media_id + ".media")
        size = 0
        try:
            with target.open("wb") as destination:
                while chunk := await file.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_UPLOAD_BYTES:
                        raise HTTPException(413, f"Ukuran video maksimal {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
                    destination.write(chunk)
            if size == 0:
                raise HTTPException(400, "File video kosong.")
            with target.open('rb') as media_handle: header = media_handle.read(4096)
            if not (b'ftyp' in header[:128] or header.startswith(b'\x1a\x45\xdf\xa3') or header.startswith(b'RIFF') and header[8:12]==b'AVI '):
                raise HTTPException(400, "Gunakan file MP4, MOV atau WebM yang valid, bukan playlist atau tautan.")
            # Blocking probe is small; it runs in a worker thread to preserve UI polling.
            import asyncio
            metadata = await asyncio.to_thread(probe, target)
            raw_name = (file.filename or "video.mp4").replace("\\", "/").split("/")[-1]
            safe_name = re.sub(r"[\x00-\x1f]", "", raw_name)[:200] or "video.mp4"
            metadata.update(id=media_id, name=safe_name, size_bytes=size, url=f"/api/media/{media_id}")
            atomic_json(media_dir / (media_id + ".json"), metadata)
            return metadata
        except HTTPException:
            target.unlink(missing_ok=True)
            raise
        except (ValueError, RuntimeError) as exc:
            target.unlink(missing_ok=True)
            raise HTTPException(400, str(exc)) from exc
        finally:
            await file.close()

    @app.api_route("/api/media/{media_id}", methods=["GET", "HEAD"])
    def source_media(media_id: str):
        path, metadata = get_media(media_id)
        extension = Path(metadata["name"]).suffix.lower()
        mime = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}.get(extension, "video/mp4")
        return FileResponse(path, media_type=mime, headers={"Cache-Control": "private, no-store"})

    @app.get("/api/jobs")
    def list_jobs():
        return {"jobs": manager.list()}

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str):
        return manager.get(job_id)

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: str):
        return manager.cancel(job_id)

    @app.post("/api/jobs/{job_id}/resume")
    @app.post("/api/jobs/{job_id}/retry")
    def resume_job(job_id: str):
        return manager.resume(job_id)

    @lru_cache(maxsize=1)
    def load_whisper(model_name):
        disable_onnx_telemetry()
        from faster_whisper import WhisperModel
        override=os.environ.get('KLIPIN_WHISPER_MODEL_DIR','').strip()
        if override:
            folder=Path(override).expanduser().resolve()
            if not folder.is_dir() or not (folder/'model.bin').is_file():
                raise RuntimeError('KLIPIN_WHISPER_MODEL_DIR harus menunjuk folder model CTranslate2 yang valid.')
            return WhisperModel(str(folder),device='cpu',compute_type='int8',local_files_only=True,cpu_threads=min(4,os.cpu_count() or 4))
        return WhisperModel(model_name,device='cpu',compute_type='int8',download_root=str(runtime/'models'),cpu_threads=min(4,os.cpu_count() or 4))

    def transcribe_task(job_id: str, path: Path, metadata: dict, settings: TranscribeRequest, progress_span=100):
        def report(p, message):
            update_job(job_id, progress=round(p*progress_span/100), message=message)
        cached = manager.load_checkpoint(job_id, "asr")
        if cached is not None:
            if settings.provider in CLOUD_PROVIDERS:
                (manager.folder(job_id) / "asr-audio.partial.flac").unlink(missing_ok=True)
            return cached
        if settings.provider in CLOUD_PROVIDERS:
            # Resolve keys only at runtime; the durable request contains provider
            # choices, never credentials. No implicit cloud requests from old jobs.
            validate_external(settings)
            report(4, "Mengekstrak audio FLAC mono 16 kHz; video tidak dikirim ke STT")
            audio = manager.folder(job_id) / "asr-audio.partial.flac"
            try:
                audio.unlink(missing_ok=True)
                # Preserve initial audio offset relative to source timeline; cap output
                # at probed duration. Temporary disk file, not entire video in memory.
                capture(["ffmpeg", "-v", "error", "-nostdin", "-y",
                         "-protocol_whitelist", "file,pipe", "-i", str(path),
                         "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
                         "-af", "aresample=async=1:first_pts=0", "-t", str(metadata["duration"]),
                         "-c:a", "flac", "-compression_level", "3", str(audio)], timeout=600,
                        stderr=subprocess.DEVNULL)
                manager.check(job_id)
                if not audio.is_file() or audio.stat().st_size < 100:
                    raise RuntimeError("Audio sumber kosong.")
                result = transcribe_external(settings.provider, settings.providerFallback, audio,
                                            metadata["duration"], settings.language,
                                            lambda: manager.check(job_id), report, stt_transport,
                                            reserve=lambda provider, seconds: ledger.reserve(job_id,provider,seconds), settle=ledger.settle)
                # Validate the shared caption schema before committing the paid result.
                result["segments"] = [Caption.model_validate(c).model_dump() for c in result["segments"]]
                manager.checkpoint(job_id, "asr", result)
                return result
            except AdmissionLimit as exc:
                raise STTError(str(exc)) from None
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                raise RuntimeError("Ekstraksi audio untuk STT eksternal gagal.") from None
            finally:
                audio.unlink(missing_ok=True)
        report(4, f"Menyiapkan model {settings.model}; penggunaan pertama mengunduh model")
        try:
            model = load_whisper(settings.model)
        except Exception as exc:
            raise RuntimeError("Model transkripsi tidak dapat disiapkan. Pada pemakaian pertama diperlukan internet untuk mengunduh model.") from exc
        report(8, "Mentranskripsikan audio lokal")
        try:
            # Decode via the already required FFmpeg rather than relying on PyAV's
            # changing container API. Whisper accepts mono 16 kHz float32 samples.
            import numpy as np
            report(8, "Mendekode audio 16 kHz")
            with tempfile.TemporaryFile() as pcm_file:
                process = subprocess.Popen(["ffmpeg","-v","error","-nostdin","-protocol_whitelist","file,pipe","-i",str(path),"-map","0:a:0","-vn","-ac","1","-ar","16000","-f","f32le","pipe:1"],stdout=pcm_file,stderr=subprocess.DEVNULL)
                try:
                    manager.attach(job_id, process)
                    code = process.wait(timeout=600)
                    manager.check(job_id)
                    if code:
                        raise RuntimeError("Decode audio gagal.")
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.wait()
                    manager.detach(job_id)
                pcm_file.seek(0)
                audio = np.fromfile(pcm_file,dtype="<f4")
            if not len(audio): raise RuntimeError("Audio sumber kosong.")
            report(10, "Mentranskripsikan audio lokal")
            segments_iter, info = model.transcribe(audio, language=None if settings.language == "auto" else settings.language,
                                                   word_timestamps=True, vad_filter=True, beam_size=3)
            segments = []
            for segment in segments_iter:
                if segment.start >= metadata["duration"] or segment.end <= segment.start or not segment.text.strip(): continue
                segments.append({"start": round(max(0,segment.start), 3), "end": round(min(metadata["duration"],segment.end), 3), "text": segment.text.strip()[:1000],
                                 "words": [{"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word.strip()}
                                           for w in (segment.words or [])]})
                report(min(95, round(10 + segment.end / metadata["duration"] * 85)), "Mentranskripsikan audio lokal")
            result = {"segments": segments, "language": info.language, "engine": "faster-whisper", "model": "local-directory" if os.environ.get("KLIPIN_WHISPER_MODEL_DIR") else settings.model,
                    "timing": "word", "note": "Transkrip AI perlu diperiksa sebelum publikasi."}
            manager.checkpoint(job_id, "asr", result)
            return result
        except Exception as exc:
            raise RuntimeError("Transkripsi gagal. Coba model tiny atau periksa track audio video.") from exc

    @app.post("/api/transcribe/{media_id}")
    def transcribe(media_id: str, settings: TranscribeRequest):
        path, metadata = get_media(media_id)
        if not metadata["has_audio"]:
            raise HTTPException(400, "Video ini tidak memiliki track audio.")
        validate_external(settings)
        if settings.provider == "local" and importlib.util.find_spec("faster_whisper") is None:
            raise HTTPException(503, "AI lokal belum terpasang. Jalankan .venv\\Scripts\\python -m pip install -r requirements-ai.txt (Windows), lalu buka ulang Klipin. Anda tetap dapat mengimpor SRT.")
        return {"job_id": submit_job("transcribe", media_id, settings, metadata["name"])}

    @app.get("/api/waveform/{media_id}")
    def waveform(media_id: str):
        from array import array
        import sys
        path, metadata = get_media(media_id)
        if not metadata['has_audio']: return {'has_audio':False,'peaks':[]}
        try:
            raw=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-protocol_whitelist','file,pipe','-i',str(path),'-map','0:a:0','-vn','-ac','1','-ar','1500','-f','s16le','pipe:1'], timeout=120)
            samples=array('h'); samples.frombytes(raw)
            if sys.byteorder!='little': samples.byteswap()
            if not samples: return {'has_audio':True,'peaks':[]}
            n=160; peaks=[]
            for i in range(n):
                chunk=samples[len(samples)*i//n:len(samples)*(i+1)//n]
                peaks.append(round(max((abs(x) for x in chunk),default=0)/32768,4))
            return {'has_audio':True,'peaks':peaks}
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
            raise HTTPException(422,'Waveform tidak dapat dibaca dari audio sumber.') from exc

    @app.post("/api/rank")
    def rank(settings: RankRequest):
        if not configured_model(): raise HTTPException(503, "Model Ollama lokal belum dikonfigurasi.")
        return {"job_id": submit_job("rank", None, settings, "Penilaian klip")}

    @app.post("/api/track/{media_id}")
    def track(media_id: str, settings: TrackRequest):
        path, metadata = get_media(media_id)
        if not 0 <= settings.start < settings.end <= metadata["duration"]+.05 or settings.end-settings.start>180:
            raise HTTPException(400, "Rentang tracking tidak valid.")
        if importlib.util.find_spec("cv2") is None: raise HTTPException(503, "Install requirements-vision.txt terlebih dahulu.")
        return {"job_id": submit_job("track", media_id, settings, metadata["name"])}

    def track_task(job_id, path, metadata, settings):
        tracker=crop_keyframes
        updater=lambda progress,message:update_job(job_id,progress=progress,message=message)
        try:
            if settings.mode!='face':
                return smart_speaker_keyframes(path,settings.start,settings.end,settings.aspect,updater,cache=runtime/'models'/'landmark',mode=settings.mode)
            return tracker(path,settings.start,settings.end,settings.aspect,updater)
        except Exception:
            if settings.mode=='face':raise
            result=crop_keyframes(path,settings.start,settings.end,settings.aspect,updater)
            result['note']='Active speaker tidak tersedia; menggunakan kontinuitas wajah.'
            return result

    def render_task(job_id: str, path: Path, metadata: dict, settings: RenderRequest, progress_base=0, progress_span=100, prefix='', output_override=None):
        job_dir = work_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        width, height = dimensions(settings)
        ass_path = job_dir / "captions.ass"
        ass_path.write_text(build_ass(settings, width, height), encoding="utf-8-sig")
        final_output = output_override or (export_dir / (job_id + ".mp4"))
        final_output.parent.mkdir(parents=True, exist_ok=True)
        for stale in job_dir.glob("render.partial-*.mp4"):
            try: stale.unlink()
            except OSError: pass
        output = job_dir / ("render.partial-"+uuid4().hex+".mp4")
        if settings.fit == "cover":
            expr=crop_expression([p.model_dump() for p in settings.cropKeyframes],settings.start,settings.end,settings.cropX)
            expr_y=crop_expression([p.model_dump() for p in settings.cropKeyframes],settings.start,settings.end,settings.cropY,axis="y")
            # Same normalized crop mapping as Canvas; zoom is bounded and static per shot.
            scaled_w=math.ceil(width*settings.zoom/2)*2; scaled_h=math.ceil(height*settings.zoom/2)*2
            filters = f"scale={scaled_w}:{scaled_h}:force_original_aspect_ratio=increase,crop={width}:{height}:x='(in_w-out_w)*({expr})':y='(in_h-out_h)*({expr_y})',setsar=1"
        else:
            filters = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0x11151c,setsar=1"
        duration = settings.end - settings.start
        command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-ss", f"{settings.start:.6f}", "-protocol_whitelist", "file,pipe", "-i", str(path)]
        opening = opening_duration(settings.start, settings.end) if settings.openingEnabled else 0
        image_inputs=[]
        for item in settings.broll:
            a=max(opening,item.start-settings.start); b=min(duration,item.end-settings.start)
            if b<=a: continue
            try:
                from PIL import Image
                raw=base64.b64decode(item.data.split(',',1)[1],validate=True)
                with Image.open(io.BytesIO(raw)) as img:
                    if img.width*img.height>16_000_000: raise ValueError('Gambar terlalu besar.')
                    img.thumbnail((1920,1920)); file=job_dir/f'broll-{len(image_inputs)}.jpg'
                    img.convert('RGB').save(file,quality=88)
            except Exception as exc: raise RuntimeError('Gambar B-roll tidak valid.') from exc
            command += ['-i',str(file)]; image_inputs.append((a,b))
        command += ['-t',f'{duration:.6f}']
        if image_inputs or opening:
            graph=[f'[0:v]{filters}[v0]']; current='v0'
            if opening:
                # Freeze a cropped video frame, leaving source audio and ASS time untouched.
                at = min(.45, opening / 2)
                graph.extend([
                    "[v0]split[play][still]",
                    f"[still]trim=start={at:.6f},trim=end_frame=1,setpts=PTS-STARTPTS,"
                    "drawbox=color=0x08131F@0.37:t=fill[poster]",
                    f"[play][poster]overlay=enable='lt(t,{opening:.6f})':eof_action=repeat[intro]",
                ])
                current = "intro"
            for idx,(a,b) in enumerate(image_inputs,1):
                graph.append(f'[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1[bg{idx}]')
                graph.append(f"[{current}][bg{idx}]overlay=enable='gte(t,{a:.4f})*lt(t,{b:.4f})':eof_action=repeat[v{idx}]"); current=f'v{idx}'
            graph.append(f'[{current}]ass=filename=captions.ass[out]')
            command += ['-filter_complex_threads','1','-filter_complex',';'.join(graph),'-map','[out]']
        else: command += ['-vf',filters+',ass=filename=captions.ass','-map','0:v:0']
        preset, crf = {"fast": ("ultrafast","25"), "balanced": ("veryfast","22"), "quality": ("medium","19")}[settings.renderProfile]
        command += ['-map','0:a:0?','-c:v','libx264','-preset',preset,'-crf',crf,'-pix_fmt','yuv420p','-r','30']
        if metadata["has_audio"]:
            if settings.normalizeAudio:
                command += ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"]
            command += ["-c:a", "aac", "-b:a", "128k", "-ar", "48000"]
        command += ["-movflags", "+faststart", "-progress", "pipe:1", "-nostats", str(output)]
        update_job(job_id, progress=round(progress_base+progress_span*.05), message=prefix+"Merender video, subtitle, dan kartu motion")
        try:
            # stderr goes to a bounded local diagnostic file, never to the API response.
            with (job_dir / "ffmpeg.log").open("w", encoding="utf-8") as error_log:
                process = subprocess.Popen(command, cwd=job_dir, stdout=subprocess.PIPE, stderr=error_log, text=True)
                timed_out = threading.Event()

                def stop_overdue_render():
                    timed_out.set()
                    if process.poll() is None:
                        process.kill()

                watchdog = threading.Timer(1800, stop_overdue_render)
                watchdog.daemon = True
                watchdog.start()
                try:
                    manager.attach(job_id, process)
                    assert process.stdout is not None
                    for line in process.stdout:
                        if line.startswith("out_time_us="):
                            try:
                                seconds = float(line.strip().split("=", 1)[1]) / 1_000_000
                                update_job(job_id, progress=round(progress_base+progress_span*min(.97,max(.05,.05+.92*seconds/duration))))
                            except ValueError:
                                pass
                    return_code = process.wait(timeout=30)
                    manager.check(job_id)
                    if timed_out.is_set():
                        raise RuntimeError("Render melewati batas 30 menit. Coba resolusi atau durasi lebih kecil.")
                finally:
                    watchdog.cancel()
                    manager.detach(job_id)
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=10)
                    if process.stdout is not None:
                        process.stdout.close()
            if return_code != 0 or not output.is_file():
                raise RuntimeError("FFmpeg gagal merender video. Pastikan FFmpeg memiliki encoder libx264 dan filter ass, lalu coba lagi.")
            result_meta = probe(output)
            manager.check(job_id)
            os.replace(output, final_output)
            return {"url": f"/api/exports/{final_output.name}", "filename": final_output.name,
                    "duration": result_meta["duration"], "width": width, "height": height, "has_audio": result_meta["has_audio"],
                    "format": "mp4", "caption_timing": "word" if settings.wordHighlight and any(c.words for c in settings.captions) else "phrase", "framing": "keyframes" if settings.cropKeyframes else "manual"}
        except BaseException:
            output.unlink(missing_ok=True)
            raise

    @app.post("/api/render/{media_id}")
    def render(media_id: str, settings: RenderRequest):
        path, metadata = get_media(media_id)
        if not shutil.which("ffmpeg"):
            raise HTTPException(503, "FFmpeg belum tersedia.")
        if settings.start >= metadata["duration"] or settings.end > metadata["duration"] + .05:
            raise HTTPException(400, "Rentang klip melewati durasi video.")
        return {"job_id": submit_job("render", media_id, settings, metadata["name"])}

    def batch_task(job_id, path, metadata, clips, base=0, span=100, delivery=False):
        output=export_dir/(job_id+'.zip')
        partial=work_dir/job_id/'delivery.partial.zip'
        clip_dir=work_dir/job_id/'clips'
        clip_dir.mkdir(exist_ok=True)
        items=[]
        try:
            with zipfile.ZipFile(partial,'w',compression=zipfile.ZIP_STORED) as archive:
                for i,clip in enumerate(clips,1):
                    manager.check(job_id)
                    name=f'klip-{i:02d}'
                    video=clip_dir/(name+'.mp4')
                    if video.exists():
                        try:
                            info=probe(video)
                            w,h=dimensions(clip)
                            if (info['width'],info['height'])!=(w,h) or abs(info['duration']-(clip.end-clip.start))>.35:
                                raise ValueError("Checkpoint tidak cocok.")
                        except Exception:
                            video.unlink(missing_ok=True)
                    if not video.exists():
                        render_task(job_id,path,metadata,clip,progress_base=base+span*(i-1)/len(clips),progress_span=span/len(clips),prefix=f"Klip {i}/{len(clips)} · ",output_override=video)
                    archive.write(video,name+'.mp4')
                    item=clip_delivery(clip,metadata,name,i)
                    items.append({**item,"url":f"/api/library/clips/{job_id}/{i}","size_bytes":video.stat().st_size})
                    if delivery:
                        archive.writestr(name+'.srt',make_srt(clip))
                        archive.writestr(name+'.txt',f"{item['title']}\n\n{item['caption']}\n\nSumber: {metadata['name']}\nRentang: {clip.start:.3f}–{clip.end:.3f} detik\n")
                    update_job(job_id,progress=round(base+span*i/len(clips)),message=f'Klip {i}/{len(clips)} selesai / dipulihkan')
                if delivery:
                    archive.writestr('manifest.json',json.dumps({"schema":1,"source":metadata['name'],"clips":[{k:v for k,v in item.items() if k!="url"} for item in items]},ensure_ascii=False,indent=2))
            manager.check(job_id)
            os.replace(partial,output)
            return {'url':f'/api/exports/{output.name}','filename':output.name,'count':len(clips),'items':items,'delivery_package':delivery}
        finally:
            partial.unlink(missing_ok=True)

    @app.post("/api/batch/{media_id}")
    def batch(media_id: str, settings: BatchRequest):
        path, metadata = get_media(media_id)
        for clip in settings.clips:
            if clip.start >= metadata['duration'] or clip.end>metadata['duration']+.05: raise HTTPException(400,"Rentang batch melebihi durasi sumber.")
        return {'job_id':submit_job("batch",media_id,settings,metadata["name"])}

    @app.post("/api/auto/{media_id}")
    def auto_pipeline(media_id: str, settings: AutoRequest):
        path, metadata = get_media(media_id)
        if settings.transcriptMode == 'provided' and not settings.captions:
            raise HTTPException(400, 'Impor SRT atau transkrip terlebih dahulu.')
        if settings.captions and any(c.end>metadata['duration']+.05 for c in settings.captions):
            raise HTTPException(400, 'Timestamp transkrip melewati durasi video.')
        if settings.transcriptMode == "fresh" and not metadata["has_audio"]:
            raise HTTPException(400, "Video ini tidak memiliki track audio.")
        if (settings.transcriptMode == "fresh" or (settings.transcriptMode == "auto" and not settings.captions)) and metadata["has_audio"]:
            validate_external(settings)
        if settings.rankingMode == "hermes" and settings.transcriptMode != "audio" and not hermes.configured():
            raise HTTPException(503, "Hermes Director belum dikonfigurasi di server.")
        return {'job_id':submit_job("auto",media_id,settings,metadata["name"])}

    def auto_task(job_id,path,metadata,settings):
        warnings=[]; cues=[]; transcript_method='none'; stt_info=None; director_info=None
        duration=metadata['duration']
        saved=manager.load_checkpoint(job_id,"transcript")
        if saved is not None:
            cues,transcript_method,warnings=saved["cues"],saved["method"],saved["warnings"]
            stt_info=saved.get("stt")
        else:
            if settings.transcriptMode in ('auto','provided') and settings.captions:
                cues=[c.model_dump() for c in settings.captions]
                transcript_method='provided'
            elif settings.transcriptMode in ('auto','fresh') and metadata['has_audio']:
                if settings.provider in CLOUD_PROVIDERS or importlib.util.find_spec('faster_whisper') is not None:
                    try:
                        result=transcribe_task(job_id,path,metadata,settings,progress_span=32)
                        cues=[c.model_dump() for c in (Caption.model_validate(x) for x in result['segments'] if x['end']>x['start'] and x['text'].strip())]
                        cues=[c for c in cues if c['start']<duration and c['end']<=duration+.05]
                        stt_info={k:v for k,v in result.items() if k != "segments"}
                        warnings.extend(result.get("warnings", []))
                        if cues: transcript_method=result.get("engine", "faster-whisper")
                        else: warnings.append(f'{result.get("engine","Whisper")} tidak menemukan ucapan yang dapat ditranskripsikan.')
                    except Exception as exc:
                        # Known errors contain only sanitized provider messages.
                        warnings.append(str(exc)[:220] if isinstance(exc, (STTError, RuntimeError, HTTPException)) else 'Transkripsi gagal.')
                else: warnings.append('Paket Whisper belum terpasang.')
            if not cues and settings.transcriptMode!='audio' and not settings.allowFallback:
                raise RuntimeError('Transkripsi tidak tersedia. '+(' '.join(warnings)+' ' if warnings else '')+'Impor SRT, siapkan provider transkripsi, atau izinkan fallback tanpa transkrip.')
            manager.checkpoint(job_id,"transcript",{"cues":cues,"method":transcript_method,"warnings":warnings,"stt":stt_info})
        update_job(job_id,progress=34,message='Memilih batas dan momen klip')
        saved=manager.load_checkpoint(job_id,"candidates")
        if saved is not None:
            candidates,warnings=saved["candidates"],saved["warnings"]
            director_info=saved.get("director")
        else:
            candidates=[]
            if settings.rankingMode == "hermes":
                # A frozen input pool preserves IDs and evidence across restarts.
                frozen=manager.load_checkpoint(job_id,"director-pool")
                prior_run=manager.load_checkpoint(job_id,"hermes-run")
                pool=frozen["pool"] if frozen else []
                if not frozen and not prior_run and cues:
                    pool=director_candidates(cues,duration,settings.targetDuration,settings.maxClips,settings.focus)
                    if settings.motionEnabled:
                        for item in pool:
                            item["motion_options"]=podcast_options(settings,cues,item["start"],item["end"])
                    manager.checkpoint(job_id,"director-pool",{"schema":2,"pool":pool})
                if prior_run and not frozen:
                    warnings.append("Run Hermes lama tidak memiliki snapshot kandidat yang kompatibel; tidak mengirim ulang.")
                if pool:
                    update_job(job_id,progress=36,message="Hermes Director · memeriksa profil lokal")
                    try:
                        candidates,director_info=hermes.direct(pool,settings.maxClips,settings.focus,settings.targetDuration,job_id,
                            check=lambda:manager.check(job_id),
                            load=lambda name:manager.load_checkpoint(job_id,name),
                            save=lambda name,value:manager.checkpoint(job_id,name,value),
                            progress=lambda message:update_job(job_id,progress=37,message=message),
                            transport=hermes_transport, reserve=lambda:ledger.reserve(job_id,"hermes"), settle=ledger.settle)
                    except AdmissionLimit as exc:
                        director_info=hermes.audit("local_fallback",len(pool),error_code="daily_limit")
                        warnings.append(str(exc)+" Menggunakan editorial lokal.")
                    except hermes.DirectorError as exc:
                        director_info=hermes.audit("local_fallback",len(pool),error_code=exc.code)
                        warnings.append(str(exc)+" Menggunakan editorial lokal; tidak ada retry AI otomatis.")
                else:
                    director_info=hermes.audit("skipped",error_code="no_candidates")
                    warnings.append("Hermes dilewati: tidak ada kandidat berbatas transkrip.")
            if cues and not candidates:
                candidates,rank_method,rank_warnings=rank_editorial(cues,duration,settings.targetDuration,settings.maxClips,"editorial" if settings.rankingMode=="hermes" else settings.rankingMode,runtime/'models'/'embeddings',lambda m:update_job(job_id,progress=35,message=m),settings.focus)
                warnings.extend(rank_warnings)
            if not candidates:
                if cues: warnings.append('Cue terlalu pendek atau tidak sesuai target; memakai pembagian sinyal/waktu.')
                candidates=signal_candidates(path,duration,settings.targetDuration,settings.maxClips,metadata['has_audio'])
                warnings.append('Clipping sinyal/waktu bukan pemahaman isi ucapan.')
            if cues and candidates[0]['method']=='editorial' and settings.rankingMode=='ollama':
                if configured_model():
                    update_job(job_id,progress=36,message='Ollama lokal menilai kandidat editorial')
                    try:
                        ranked=semantic_rank(candidates)
                        mapping={c['id']:c for c in candidates}
                        candidates=[{**mapping[c['id']],**c} for c in ranked]+[c for c in candidates if c['id'] not in {r['id'] for r in ranked}]
                    except RuntimeError as exc: warnings.append(str(exc))
                else:warnings.append('Ollama tidak dikonfigurasi; menggunakan editorial berbasis teks.')
            original_count=len(candidates)
            candidates=distinct_candidates(candidates,settings.maxClips)
            if len(candidates)<original_count:
                warnings.append("Kandidat berulang/bertumpang tindih disaring; jumlah klip adalah maksimum.")
            manager.checkpoint(job_id,"candidates",{"candidates":candidates,"warnings":warnings,"director":director_info})
        has_vision=importlib.util.find_spec('cv2') is not None
        if settings.faceTracking and not has_vision: warnings.append('OpenCV belum terpasang; framing tengah otomatis.')
        clips=[]; render_requests=[]
        for i,c in enumerate(candidates):
            base=40+26*i/len(candidates); span=26/len(candidates)
            update_job(job_id,progress=round(base),message=f"Klip {i+1}/{len(candidates)} · framing")
            saved=manager.load_checkpoint(job_id,f"framing-{i+1:02d}")
            if saved is not None:
                clip=saved["clip"]; warnings.extend(saved["warnings"])
                keyframes=clip["cropKeyframes"]; scene=clip["motionCards"]
            else:
                warning_start=len(warnings)
                track={'keyframes':[], 'detections':0,'samples':0,'method':'center'}
                if settings.faceTracking and has_vision:
                    try:
                        updater=lambda p,m:update_job(job_id,progress=round(base+span*p*.8/100),message=f"Klip {i+1}/{len(candidates)} · {m}")
                        if settings.framingMode!='face':
                            track=smart_speaker_keyframes(path,c['start'],c['end'],settings.aspect,updater,cues,cache=runtime/'models'/'landmark',mode=settings.framingMode)
                            if track.get('landmark_fallback'):warnings.append(f'Klip {i+1}: model landmark tidak tersedia; memakai mouth motion klasik.')
                        else:track=crop_keyframes(path,c['start'],c['end'],settings.aspect,updater)
                    except Exception:
                        warnings.append(f'Klip {i+1}: speaker tracker tidak berhasil, mencoba deteksi wajah.')
                        try:track=crop_keyframes(path,c['start'],c['end'],settings.aspect,updater)
                        except Exception:warnings.append(f'Klip {i+1}: tracking wajah gagal, crop tengah.')
                keyframes=track['keyframes'] if track['detections'] else []
                options=c.get("motion_options",None)
                if options is None:options=podcast_options(settings,cues,c["start"],c["end"])
                scene=choose_motion(options,c.get("motion_ids")) if settings.motionEnabled else []
                for card in scene:card['layout']=settings.graphicsMode if card['kind']!='quote' or settings.graphicsMode=='cinematic' else 'overlay'
                zoom=safe_zoom(track) if settings.smartZoom and settings.faceTracking else 1.
                # Normalize old crop centers into the new, smaller window.
                if zoom>1 and keyframes:
                    vw,vh=metadata["width"],metadata["height"];r={"9:16":9/16,"1:1":1,"16:9":16/9}[settings.aspect]
                    old_w=min(vw,vh*r);old_h=min(vh,vw/r)
                    def shift(v,dim,old):
                        new=old/zoom
                        return max(0,min(1,(v*(dim-old)+(old-new)/2)/max(.001,dim-new)))
                    keyframes=[dict(p,x=round(shift(p["x"],vw,old_w),4),y=round(shift(p.get("y",.5),vh,old_h),4)) for p in keyframes]
                quality=review(c,cues,track,scene,settings.motionEnabled and settings.podcastPreset != "hybrid",settings.faceTracking)
                title = c["title"][:120] if settings.titleOverlay else ""
                if settings.openingEnabled:
                    title = hook_title(cues,c["start"],c["end"])
                    if not title:
                        warnings.append(f"Klip {i+1} tidak memiliki kutipan utuh untuk hook. Foto pembuka tanpa judul.")
                clip=dict(c,quality=quality,zoom=zoom,overlayTitle=title,openingEnabled=settings.openingEnabled,podcastPreset=settings.podcastPreset,cropKeyframes=keyframes,cropX=.5,cropY=.5,tracking={k:v for k,v in track.items() if k!='keyframes'},motionCards=scene,aspect=settings.aspect)
                clip.pop('text',None);clip.pop('motion_options',None)
                manager.checkpoint(job_id,f"framing-{i+1:02d}",{"clip":clip,"warnings":warnings[warning_start:]})
            clips.append(clip)
            render_requests.append(RenderRequest(start=c['start'],end=c['end'],title=clip["overlayTitle"],openingEnabled=clip.get("openingEnabled",False),clipName=c["title"][:150],groundedDelivery=True,renderProfile=settings.renderProfile,aspect=settings.aspect,width=settings.width,theme=settings.theme,cropKeyframes=keyframes,zoom=clip.get("zoom",1.0),captions=cues,captionsEnabled=settings.captionsEnabled,wordHighlight=settings.wordHighlight,captionGroup=settings.captionGroup,captionPosition=settings.captionPosition,motionEnabled=settings.motionEnabled,motionCards=scene,brand=settings.brand,normalizeAudio=settings.normalizeAudio))
        update_job(job_id,progress=67,message='Rencana edit selesai · menyiapkan hasil')
        export=None
        if settings.render:
            export=batch_task(job_id,path,metadata,render_requests,base=68,span=30,delivery=settings.deliveryPackage)
        return {'clips':clips,'captions':cues,'transcript_method':transcript_method,'stt':stt_info,'director':director_info,'quality':{'review_count':sum(bool(c.get('quality',{}).get('flags')) for c in clips),'clip_count':len(clips)},'clipping_method':clips[0]['method'] if clips else 'none','warnings':list(dict.fromkeys(warnings)),'export':export}

    def dispatch(job_id, request):
        kind=request["kind"]; values=request["settings"]
        if kind=="rank":
            update_job(job_id, progress=10, message="Model lokal menilai konteks dan hook")
            return {"clips": semantic_rank([c.model_dump() for c in RankRequest.model_validate(values).candidates])}
        path,metadata=get_media(request["media_id"])
        if kind=="transcribe": result=transcribe_task(job_id,path,metadata,TranscribeRequest.model_validate(values))
        elif kind=="track": result=track_task(job_id,path,metadata,TrackRequest.model_validate(values))
        elif kind=="render": result=render_task(job_id,path,metadata,RenderRequest.model_validate(values))
        elif kind=="batch":
            settings=BatchRequest.model_validate(values)
            result=batch_task(job_id,path,metadata,settings.clips,delivery=settings.deliveryPackage)
        elif kind=="auto":
            # Only queued requests from before podcast presets lack a persisted mode.
            if "podcastPreset" not in values:
                values = dict(values, podcastPreset="legacy", openingEnabled=False)
            result=auto_task(job_id,path,metadata,AutoRequest.model_validate(values))
        else: raise RuntimeError("Jenis proses tidak didukung.")
        export=result.get("export") if kind=="auto" else result if kind in ("render","batch") else None
        if export and library.preferences().get("export_directory"):
            manager.check(job_id)
            try:
                export["copy_path"]=library.copy_output(export_dir/export["filename"],job_id)
            except OSError:
                export["copy_warning"]="Salinan ke folder pilihan gagal. Hasil lokal tetap aman."
        return result

    manager.handler=dispatch

    @app.get("/api/library")
    def library_summary():
        return {"sources":library.list_sources(),"projects":library.list_projects(),"outputs":library.list_outputs(),
                "storage":library.storage(),"preferences":library.preferences()}

    @app.delete("/api/jobs/{job_id}")
    def forget_job(job_id: str,confirm: bool=False):
        if not confirm: raise HTTPException(400,"Konfirmasi penghapusan diperlukan.")
        with manager.lock:
            rec=manager.get(job_id)
            if rec["status"] in ACTIVE:
                raise HTTPException(409,"Batalkan dan tunggu proses berhenti dahulu.")
            if rec["status"]=="done" and not rec.get("output_deleted"):
                try: library.output(job_id)
                except HTTPException: pass
                else: raise HTTPException(409,"Hapus hasil di Pustaka terlebih dahulu.")
            shutil.rmtree(work_dir/job_id)
            for suffix in (".mp4",".zip"): (export_dir/(job_id+suffix)).unlink(missing_ok=True)
            del manager.records[job_id]
        return {"deleted":True}

    @app.get("/api/preferences")
    def preferences():
        return library.preferences()

    @app.put("/api/preferences")
    def set_preferences(settings: PreferencesRequest):
        return library.set_preferences(settings.export_directory.strip())

    @app.post("/api/library/projects")
    def save_project(settings: ProjectRequest):
        get_media(settings.media_id)
        if len(json.dumps(settings.project,ensure_ascii=False)) > 15_000_000:
            raise HTTPException(413,"Draft proyek terlalu besar.")
        return library.save_project(settings.media_id,settings.project)

    @app.get("/api/library/projects/{project_id}")
    def load_project(project_id: str):
        result=library.get_project(project_id)
        _, result["media"]=get_media(result["media_id"])
        return result

    @app.api_route("/api/library/clips/{job_id}/{index}",methods=["GET","HEAD"])
    def download_clip(job_id: str,index: int):
        _,export,_=library.output(job_id)
        if not 1<=index<=len(export.get("items",[])):
            raise HTTPException(404,"Klip tidak ditemukan.")
        file=work_dir/job_id/"clips"/f"klip-{index:02d}.mp4"
        if not file.is_file():
            raise HTTPException(404,"Klip tidak ditemukan.")
        return FileResponse(file,media_type="video/mp4",filename=f"klipin-{job_id[:8]}-{index:02d}.mp4")

    @app.post("/api/library/outputs/{job_id}/copy")
    def copy_output(job_id: str):
        with manager.lock:
            path,_,_=library.output(job_id)
            try: copied=library.copy_output(path,job_id)
            except OSError: raise HTTPException(400,"Folder pilihan tidak tersedia atau tidak dapat ditulisi.")
            if not copied: raise HTTPException(400,"Tentukan folder ekspor terlebih dahulu.")
            manager._set(job_id,copy_path=copied)
            return {"copy_path":copied}

    @app.delete("/api/library/outputs/{job_id}")
    def delete_output(job_id: str,confirm: bool=False):
        if not confirm: raise HTTPException(400,"Konfirmasi penghapusan diperlukan.")
        library.delete_output(job_id)
        return {"deleted":True}

    @app.delete("/api/library/projects/{project_id}")
    def delete_project(project_id: str,confirm: bool=False):
        if not confirm: raise HTTPException(400,"Konfirmasi penghapusan diperlukan.")
        library.get_project(project_id)
        (library.projects/(project_id+".json")).unlink()
        return {"deleted":True}

    @app.delete("/api/library/sources/{media_id}")
    def delete_source(media_id: str,confirm: bool=False):
        if not confirm: raise HTTPException(400,"Konfirmasi penghapusan diperlukan.")
        path,_=get_media(media_id)
        with manager.lock:
            if any(r["media_id"]==media_id and r["status"] in ACTIVE|RECOVERABLE for r in manager.list()):
                raise HTTPException(409,"Sumber masih diperlukan oleh proses yang belum selesai.")
            if any(p["media_id"]==media_id for p in library.list_projects()):
                raise HTTPException(409,"Hapus draft yang terkait sebelum menghapus sumber.")
            path.unlink()
            (media_dir/(media_id+".json")).unlink(missing_ok=True)
        return {"deleted":True}

    @app.api_route("/api/exports/{filename}", methods=["GET", "HEAD"])
    def exported_media(filename: str):
        if not ALLOWED_EXPORT.fullmatch(filename):
            raise HTTPException(404, "Hasil ekspor tidak ditemukan.")
        path = export_dir / filename
        job = manager.records.get(Path(filename).stem)
        if job and (job["status"] != "done" or job.get("output_deleted")):
            raise HTTPException(409, "Video masih dirender atau belum selesai.")
        if not path.is_file():
            raise HTTPException(404, "Hasil ekspor tidak ditemukan.")
        return FileResponse(path, media_type="application/zip" if path.suffix==".zip" else "video/mp4", filename="klipin-" + filename[:8] + path.suffix, headers={"Cache-Control": "private, no-store"})

    # Local frontend and API share the same origin; no permissive CORS is needed.
    if (ROOT / "dist").is_dir():
        app.mount("/", StaticFiles(directory=ROOT / "dist", html=True), name="studio")
    return app


app = create_app()
