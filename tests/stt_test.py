"""Cloud STT contract and actual FFmpeg/API workflow tests (no network or billing)."""
import json
import os
import subprocess
import tempfile
import time
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import httpx
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.jobs import atomic_json
from backend.providers.stt import STTError, _normalize


DG = {"results": {"channels": [{"detected_language": "id", "alternatives": [{
    "transcript": "Ini tiga langkah. Mulai sekarang.",
    "words": [
        {"word": "ini", "punctuated_word": "Ini", "start": .3, "end": .65, "speaker": 0},
        {"word": "tiga", "start": .68, "end": .98, "speaker": 0},
        {"word": "langkah", "punctuated_word": "langkah.", "start": 1.1, "end": 1.8, "speaker": 0},
        {"word": "mulai", "punctuated_word": "Mulai", "start": 2, "end": 2.45, "speaker": 1},
        {"word": "sekarang", "punctuated_word": "sekarang.", "start": 2.48, "end": 3.2, "speaker": 1}
    ]
}]}]}}
EL = {"language_code": "ind", "text": "Ada dua ide. Mari coba.", "words": [
    {"text": "Ada", "start": .2, "end": .5, "type": "word", "speaker_id": "speaker_0"},
    {"text": " ", "type": "spacing", "start": .5, "end": .51},
    {"text": "dua", "start": .51, "end": .9, "type": "word", "speaker_id": "speaker_0"},
    {"text": "ide.", "start": .91, "end": 1.3, "type": "word", "speaker_id": "speaker_0"},
    {"text": "(music)", "start": 1.35, "end": 1.6, "type": "audio_event"},
    {"text": "Mari", "start": 1.7, "end": 2.1, "type": "word", "speaker_id": "speaker_1"},
    {"text": "coba.", "start": 2.2, "end": 2.8, "type": "word", "speaker_id": "speaker_1"}
]}


class NormalizeTests(unittest.TestCase):
    def test_speaker_grouping_and_original_timestamps(self):
        result = _normalize("deepgram", DG, 8., "id")
        self.assertEqual([s["speaker"] for s in result["segments"]], ["speaker_0", "speaker_1"])
        self.assertEqual(result["segments"][0]["text"], "Ini tiga langkah.")
        self.assertEqual(result["segments"][0]["words"][0]["start"], .3)
        self.assertEqual(result["speaker_segments"][1]["end"], 3.2)
        self.assertEqual(_normalize("elevenlabs", EL, 8., "id")["segments"][0]["text"], "Ada dua ide.")
        self.assertEqual(len(_normalize("elevenlabs", EL, 8., "id")["segments"]), 2)

    def test_invalid_timestamps_are_not_invented(self):
        bad = {"text": "rusak", "words": [{"type": "word", "text": "rusak", "start": 9, "end": 10}]}
        with self.assertRaises(STTError): _normalize("elevenlabs", bad, 8, "id")
        with self.assertRaises(STTError): _normalize("deepgram", {"error": "test"}, 8, "id")
        partial = {"text": "A z", "words": [{"text": "A", "start": 0, "end": .5, "type": "word"},
            {"text": "z", "start": float("nan"), "end": 8, "type": "word"}]}
        result = _normalize("elevenlabs", partial, 8, "id")
        self.assertEqual(result["segments"][0]["text"], "A")
        self.assertTrue(result["warnings"])
        self.assertEqual(_normalize("elevenlabs", {"text": "", "words": []}, 8, "id")["segments"], [])


class ExternalSTTTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="klipin-cloud-stt-test-")
        cls.source = Path(cls.temp.name) / "synthetic-audio.mp4"
        # Original test tone, not a recording or externally fetched music.
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
            "testsrc2=size=320x180:rate=24:duration=8", "-f", "lavfi", "-i",
            "sine=frequency=350:sample_rate=16000:duration=8", "-c:v", "libx264",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(cls.source)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.runtime = Path(tempfile.mkdtemp(dir=self.temp.name))
        self.keys = {"DEEPGRAM_API_KEY": "fixture-deepgram-secret", "ELEVENLABS_API_KEY": "fixture-eleven-secret", "KLIPIN_STT_PRIMARY": "deepgram"}
        self.env = patch.dict(os.environ, self.keys)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.calls = []
        self.dg_status = 200
        self.el_status = 200
        self.error = None
        self.block = None
        self.dg_payload = DG
        self.el_payload = EL

    def handler(self, request):
        self.calls.append(request.url.host)
        body = request.read()
        if request.url.host == "api.deepgram.com":
            self.assertEqual(request.url.path, "/v1/listen")
            self.assertEqual(request.headers["Authorization"], "Token " + self.keys["DEEPGRAM_API_KEY"])
            self.assertEqual(request.url.params["model"], "nova-3")
            self.assertEqual(request.url.params["diarize_model"], "latest")
            self.assertEqual(request.headers["Content-Type"], "audio/flac")
            self.assertEqual(int(request.headers["Content-Length"]), len(body))
            self.assertTrue(body.startswith(b"fLaC"))
            if self.block:
                self.block[0].set()
                if not self.block[1].wait(10):
                    raise AssertionError("Mock provider did not receive release")
            if self.error: raise self.error("fixture secret must not leak", request=request)
            return httpx.Response(self.dg_status, json=self.dg_payload if self.dg_status == 200 else {"message": "fixture-deepgram-secret"})
        self.assertEqual(request.url.host, "api.elevenlabs.io")
        self.assertEqual(request.url.path, "/v1/speech-to-text")
        self.assertEqual(request.headers["xi-api-key"], self.keys["ELEVENLABS_API_KEY"])
        self.assertIn(b"scribe_v3", body)
        self.assertIn(b"timestamps_granularity", body)
        self.assertIn(b"fLaC", body)
        self.assertNotIn(b"synthetic-audio.mp4", body)
        return httpx.Response(self.el_status, json=self.el_payload if self.el_status == 200 else {"message": "fixture-eleven-secret"})

    def client(self):
        return TestClient(create_app(self.runtime, stt_transport=httpx.MockTransport(self.handler)))

    def upload(self, client):
        with self.source.open("rb") as file:
            r = client.post("/api/upload", files={"file": ("synthetic-audio.mp4", file, "video/mp4")})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def wait(self, client, job_id):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            r = client.get("/api/jobs/"+job_id).json()
            if r["status"] in ("done", "error", "cancelled", "interrupted"):
                self.assertNotIn("-secret", json.dumps(r))
                self.assertFalse((self.runtime/"jobs"/job_id/"asr-audio.partial.flac").exists())
                return r
            time.sleep(.04)
        self.fail("Job timeout")

    def start(self, client, mid, options, mode="transcribe"):
        r = client.post(f"/api/{mode}/{mid}", json=options)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["job_id"]

    def test_health_keys_not_exposed_or_cloud_on_legacy(self):
        with self.client() as c:
            h = c.get("/api/health").json()
            self.assertEqual(h["version"], "0.7.4+podcast.1")
            self.assertTrue(h["stt_providers"]["deepgram"]["configured"])
            self.assertTrue(h["stt_providers"]["elevenlabs"]["configured"])
            self.assertEqual(h["stt_default_provider"], "deepgram")
            self.assertNotIn("-secret", json.dumps(h))
            mid = self.upload(c)
            # SRT / signal modes never make cloud requests even with a selected provider.
            for mode, caps in [("provided", [{"start": 0, "end": 4, "text": "Tiga langkah penting."}]), ("audio", [])]:
                jid = self.start(c, mid, {"provider": "deepgram", "transcriptMode": mode, "captions": caps,
                    "rankingMode": "editorial", "faceTracking": False, "render": False, "maxClips": 1, "targetDuration": 15}, "auto")
                self.assertEqual(self.wait(c, jid)["status"], "done")
            self.assertEqual(self.calls, [])

    def test_deepgram_manual_and_elevenlabs_manual(self):
        with self.client() as c:
            mid = self.upload(c)
            for p in ("deepgram", "elevenlabs"):
                j = self.wait(c, self.start(c, mid, {"provider": p, "language": "id"}))
                self.assertEqual(j["status"], "done", j)
                self.assertEqual(j["result"]["provider"], p)
                self.assertEqual(j["result"]["segments"][1]["speaker"], "speaker_1")
                self.assertEqual(j["result"]["attempts"][0]["status"], "ok")
                self.assertEqual(j["checkpoints"], ["asr"])
                self.assertNotIn("-secret", (self.runtime/"jobs"/j["id"]/"request.json").read_text())
            self.assertEqual(self.calls, ["api.deepgram.com", "api.elevenlabs.io"])
            usage=c.get("/api/control").json()
            self.assertEqual(usage["today"]["requests"],2)
            self.assertEqual(usage["observed"]["deepgram"]["status"],"ok")
            self.assertEqual(c.put("/api/control/settings",json={"audio_daily_minutes":0}).status_code,200)
            denied=self.wait(c,self.start(c,mid,{"provider":"deepgram","language":"id"}))
            self.assertEqual(denied["status"],"error")
            self.assertEqual(len(self.calls),2)

    def test_auto_provider_fallback_render_and_checkpoint_reuse(self):
        self.dg_status = 429
        with self.client() as c:
            mid = self.upload(c)
            jid = self.start(c, mid, {"provider": "deepgram", "providerFallback": True, "transcriptMode": "fresh",
                "captions":[{"start":0,"end":1,"text":"Teks lama"}], "language": "id",
                "rankingMode": "editorial", "faceTracking": False, "render": True,
                "width": 360, "maxClips": 1, "targetDuration": 15, "allowFallback": False, "deliveryPackage": True}, "auto")
            j = self.wait(c, jid)
            self.assertEqual(j["status"], "done", j)
            result = j["result"]
            self.assertEqual(result["transcript_method"], "elevenlabs")
            self.assertEqual(result["stt"]["requested_provider"], "deepgram")
            self.assertEqual(result["stt"]["attempts"][0]["status"], "failed")
            self.assertIn("HTTP 429", " ".join(result["warnings"]))
            self.assertEqual(result["captions"][0]["speaker"], "speaker_0")
            self.assertEqual(j["checkpoints"][:2], ["asr", "candidates"])
            with ZipFile(self.runtime/"exports"/result["export"]["filename"]) as zipf:
                self.assertIsNone(zipf.testzip())
                self.assertTrue(any(name.endswith(".mp4") for name in zipf.namelist()))
                self.assertIn("Ada dua ide.", zipf.read("klip-01.srt").decode())
        # Simulate process interruption after committed ASR; remaining stages
        # reuse ASR even with provider temporarily unavailable.
        journal = self.runtime/"jobs"/jid
        for name in ("transcript", "candidates", "framing-01"):
            (journal/"checkpoints"/(name+".json")).unlink(missing_ok=True)
        rec = json.loads((journal/"record.json").read_text())
        rec.update(status="running", progress=33)
        atomic_json(journal/"record.json", rec)
        with patch.dict(os.environ, {"DEEPGRAM_API_KEY": "", "ELEVENLABS_API_KEY": ""}):
            with self.client() as c:
                self.assertEqual(c.post("/api/jobs/"+jid+"/resume").status_code, 200)
                j = self.wait(c, jid)
                self.assertEqual(j["status"], "done", j)
                self.assertEqual(j["result"]["transcript_method"], "elevenlabs")
                self.assertEqual(c.get("/api/control").json()["today"]["requests"],2)
        self.assertEqual(self.calls, ["api.deepgram.com", "api.elevenlabs.io"])

    def test_reject_missing_credentials_and_unknown_provider(self):
        with self.client() as c:
            mid = self.upload(c)
            with patch.dict(os.environ, {"ELEVENLABS_API_KEY": ""}):
                r = c.post("/api/transcribe/"+mid, json={"provider": "elevenlabs"})
                self.assertEqual(r.status_code, 503)
                r = c.post("/api/transcribe/"+mid, json={"provider": "deepgram", "providerFallback": True})
                self.assertEqual(r.status_code, 503)
            self.assertEqual(c.post("/api/transcribe/"+mid, json={"provider": "https://untrusted.example"}).status_code, 422)
            self.assertEqual(self.calls, [])

    def test_no_automatic_retry_or_fallback_for_timeout_auth_and_silence(self):
        with self.client() as c:
            mid = self.upload(c)
            self.error = httpx.ReadTimeout
            j = self.wait(c, self.start(c, mid, {"provider": "deepgram", "providerFallback": True}))
            self.assertEqual(j["status"], "error")
            self.assertIn("tagihan tidak pasti", j["message"])
            self.error = None
            self.dg_status = 401
            j = self.wait(c, self.start(c, mid, {"provider": "deepgram", "providerFallback": True}))
            self.assertEqual(j["status"], "error")
            self.assertIn("HTTP 401", j["message"])
            self.dg_status = 200
            self.dg_payload = {"results": {"channels": [{"alternatives": [{"transcript": "", "words": []}]}]}}
            j = self.wait(c, self.start(c, mid, {"provider": "deepgram", "providerFallback": True}))
            self.assertEqual(j["status"], "done")
            self.assertEqual(j["result"]["segments"], [])
            self.assertEqual(self.calls, ["api.deepgram.com"] * 3)

    def test_cancel_waiting_cloud_request_no_fallback_or_checkpoint(self):
        self.block = (threading.Event(), threading.Event())
        self.dg_status = 429
        with self.client() as c:
            mid = self.upload(c)
            jid = self.start(c, mid, {"provider": "deepgram", "providerFallback": True})
            try:
                self.assertTrue(self.block[0].wait(10))
                r = c.post("/api/jobs/"+jid+"/cancel")
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.json()["status"], "cancelling")
            finally:
                self.block[1].set()
            j = self.wait(c, jid)
            self.assertEqual(j["status"], "cancelled", j)
            self.assertNotIn("asr", j["checkpoints"])
            self.assertEqual(self.calls, ["api.deepgram.com"])

    def test_connect_failure_allows_one_opt_in_fallback(self):
        self.error = httpx.ConnectError
        with self.client() as c:
            mid = self.upload(c)
            jid = self.start(c, mid, {"provider": "deepgram", "providerFallback": True})
            j = self.wait(c, jid)
            self.assertEqual(j["status"], "done", j)
            self.assertEqual(j["result"]["provider"], "elevenlabs")
            self.assertEqual(self.calls, ["api.deepgram.com", "api.elevenlabs.io"])

    def test_fallback_is_opt_in(self):
        with self.client() as c:
            mid = self.upload(c)
            self.dg_status = 503
            j = self.wait(c, self.start(c, mid, {"provider": "deepgram"}))
            self.assertEqual(j["status"], "error")
            self.assertEqual(self.calls, ["api.deepgram.com"])
            self.el_status = 429
            j = self.wait(c, self.start(c, mid, {"provider": "elevenlabs", "providerFallback": True}))
            self.assertEqual(j["status"], "error")
            self.assertEqual(self.calls, ["api.deepgram.com", "api.elevenlabs.io", "api.deepgram.com"])


if __name__ == "__main__":
    unittest.main()
