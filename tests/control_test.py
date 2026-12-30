import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app import create_app
from backend.control import ControlSettings, UsageLedger, AdmissionLimit

JOB="a"*32


class ControlTests(unittest.TestCase):
    def test_ledger_persistent_admissions_rate_snapshot_and_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ledger=UsageLedger(root)
            ledger.set(ControlSettings(audio_daily_minutes=1,hermes_daily_runs=1,deepgram_usd_hour=3.6,
                                       go_input_usd_million=2,go_output_usd_million=1))
            d=ledger.reserve(JOB,"deepgram",45)
            ledger.settle(d,"ok")
            f=ledger.reserve(JOB,"elevenlabs",15)
            ledger.settle(f,"failed")
            h=ledger.reserve(JOB,"hermes")
            ledger.settle(h,"ok","opencode-go",{"input_tokens":1000,"output_tokens":1000,"total_tokens":2000,"raw":"SECRET"})
            ledger.settle(h,"unknown")
            restarted=UsageLedger(root)
            with self.assertRaises(AdmissionLimit):
                restarted.reserve(JOB,"deepgram",1)
            with self.assertRaises(AdmissionLimit):
                restarted.reserve(JOB,"hermes")
            data=restarted.snapshot()
            self.assertEqual(data["today"]["audio_seconds"],60)
            self.assertEqual(data["today"]["hermes_runs"],1)
            self.assertEqual(data["today"]["estimate_unknown_count"],1)
            self.assertAlmostEqual(data["today"]["estimated_usd"],.048)
            self.assertNotIn("SECRET",json.dumps(data))
            self.assertEqual(data["observed"]["opencode-go"]["status"],"ok")
            with patch("backend.control.utc_day",return_value="2099-01-01"):
                restarted.reserve(JOB,"hermes")
                self.assertEqual(restarted.snapshot()["today"]["hermes_runs"],1)

    def test_no_key_read_only_status_defaults_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"DEEPGRAM_API_KEY":"secret-fixture","KLIPIN_HERMES_ENABLED":"0"}):
            with TestClient(create_app(Path(tmp))) as c:
                data=c.get("/api/control").json()
                self.assertTrue(data["providers"]["deepgram"]["configured"])
                self.assertNotIn("secret-fixture",json.dumps(data))
                self.assertIsNone(data["today"]["estimated_usd"])
                self.assertEqual(data["today"]["requests"],0)
                self.assertEqual(c.put("/api/control/settings",json={"audio_daily_minutes":-1}).status_code,422)
                self.assertEqual(c.put("/api/control/settings",json={"api_key":"secret"}).status_code,422)
                self.assertEqual(c.put("/api/control/settings",json={"stt_provider":"local","stt_fallback":True,"audio_daily_minutes":0}).json()["stt_fallback"],False)
                self.assertEqual(c.post("/api/control/hermes-check").status_code,503)
                self.assertEqual(c.put("/api/control/settings",json={},headers={"Origin":"https://outside.example"}).status_code,403)
            with TestClient(create_app(Path(tmp))) as c:
                self.assertEqual(c.get("/api/control").json()["settings"]["audio_daily_minutes"],0)

    def test_pending_and_corrupt_ledger_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger=UsageLedger(Path(tmp))
            ledger.set(ControlSettings(hermes_daily_runs=1))
            event=ledger.reserve(JOB,"hermes")
            self.assertEqual(UsageLedger(Path(tmp)).snapshot()["recent"][0]["status"],"pending")
            with self.assertRaises(AdmissionLimit):
                ledger.reserve(JOB,"hermes")
            (ledger.root/f"event-{event}.json").write_text("broken")
            with self.assertRaises(RuntimeError):
                ledger.reserve(JOB,"deepgram",1)
