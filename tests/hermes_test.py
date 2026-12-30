"""Hermes API contract, deterministic fallback and real FFmpeg pipeline.

Mock gateway only; no provider account or network traffic is used.
"""
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import httpx
from fastapi.testclient import TestClient

from backend import app
from backend.editorial import director_candidates
from backend.jobs import atomic_json
from backend.providers import hermes

CUES = [
    {"start": i*4, "end": i*4+3.8, "text": txt}
    for i, txt in enumerate([
        "Bagaimana memulai usaha kecil?", "Catat pengeluaran dan kebutuhan modal.",
        "Intinya, pisahkan uang usaha dari uang pribadi.", "Berikut contoh tiga langkah.",
        "Pertama, susun daftar barang.", "Kedua, hitung biaya pembelian.",
        "Ketiga, evaluasi hasil penjualan.", "Kesimpulannya, lakukan evaluasi berkala."
    ])
]
KEY = "fixture-director-secret"
CAP = {"platform":"hermes-agent","model":"klipin-director","auth":{"required":True},
       "features":{"run_submission":True,"run_status":True,"run_stop":True}}
TOOLS = {"platform":"api_server","data":[{"name":"terminal","enabled":False},{"name":"mcp","enabled":False}]}


class HermesFixture:
    def __init__(self):
        self.calls = []
        self.payload = None
        self.provider = "opencode-go"
        self.model = "deepseek-v4.1-flash"
        self.cap = CAP
        self.tools = TOOLS
        self.output = None
        self.state = "completed"
        self.post_status = 202
        self.post_error = None
        self.entered_poll = threading.Event()

    def request(self, request):
        assert request.url.host == "127.0.0.1" and request.url.port == 8642
        assert request.headers["authorization"] == "Bearer "+KEY
        method, path = request.method, request.url.path
        self.calls.append((method,path))
        if path == "/v1/capabilities":
            return httpx.Response(200,json=self.cap)
        if path == "/v1/toolsets":
            return httpx.Response(200,json=self.tools)
        if method == "POST" and path == "/v1/runs":
            assert request.headers["idempotency-key"].startswith("klipin-director-")
            self.payload = json.loads(request.content)
            assert self.payload["model"] == "klipin-director"
            assert set(self.payload) == {"model","session_id","input","instructions"}
            assert "untrusted source material" in self.payload["instructions"]
            assert KEY not in request.content.decode()
            if self.post_error:
                raise self.post_error("raw fixture-director-secret",request=request)
            return httpx.Response(self.post_status,json={"run_id":"run_fixture","status":"started"})
        if path == "/v1/runs/run_fixture/stop":
            return httpx.Response(200,json={"status":"stopping"})
        if path == "/v1/runs/run_fixture":
            self.entered_poll.set()
            result = {"run_id":"run_fixture","status":self.state,
                      "runtime":{"provider": self.provider,"model":self.model},
                      "usage":{"input_tokens":45,"output_tokens":10,"total_tokens":55,"raw":"never persist"}}
            if self.state == "completed":
                ident=json.loads(self.payload["input"])["candidates"][0]["id"]
                result["output"] = self.output if self.output is not None else json.dumps(
                    {"selections":[{"id":ident,"score":84,"reason":"context"}]})
            return httpx.Response(200,json=result)
        raise AssertionError((method,path))

    @property
    def posts(self):
        return self.calls.count(("POST","/v1/runs"))


class HermesContractTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ,{"KLIPIN_HERMES_ENABLED":"1","KLIPIN_HERMES_API_KEY":KEY})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.fixture = HermesFixture()
        self.pool = director_candidates(CUES,32,15,3,"usaha")
        self.saved = {}

    def direct(self, check=lambda:None):
        return hermes.direct(self.pool,3,"usaha",15,"abc123",
            check=check,load=self.saved.get,save=lambda k,v:self.saved.update({k:v}),
            transport=httpx.MockTransport(self.fixture.request))

    def test_pool_has_alternatives_and_source_bounds(self):
        self.assertGreater(len(self.pool),3)
        self.assertLessEqual(len(self.pool),24)
        self.assertEqual(len({c["id"] for c in self.pool}),len(self.pool))
        self.assertTrue(all(0<=c["start"]<c["end"]<=32 for c in self.pool))

    def test_primary_and_real_runtime_audit(self):
        selected, info = self.direct()
        self.assertEqual(selected[0]["method"],"hermes")
        original=next(c for c in self.pool if c["id"]==selected[0]["id"])
        self.assertEqual((selected[0]["start"],selected[0]["end"],selected[0]["title"]),
                         (original["start"],original["end"],original["title"]))
        self.assertEqual(info["provider"],"opencode-go")
        self.assertFalse(info["fallback_used"])
        self.assertEqual(info["usage"]["total_tokens"],55)
        self.assertNotIn("raw",info["usage"])
        self.assertEqual(self.fixture.posts,1)
        # Known run recovery polls, not another admission.
        self.direct()
        self.assertEqual(self.fixture.posts,1)
        self.assertEqual(self.saved["hermes-run"]["run_id"],"run_fixture")

    def test_vercel_runtime_not_inferred_from_requested_alias(self):
        self.fixture.provider="ai-gateway"
        self.fixture.model="deepseek/deepseek-v4.1-flash-1214"
        _, info=self.direct()
        self.assertTrue(info["fallback_used"])
        self.assertEqual(info["model"],self.fixture.model)

    def test_unexpected_runtime_rejected(self):
        self.fixture.provider="other"
        with self.assertRaises(hermes.DirectorError) as cm:
            self.direct()
        self.assertEqual(cm.exception.code,"unverified_route")

    def test_preflight_tools_and_profile_fail_closed(self):
        self.fixture.tools={"platform":"api_server","data":[{"name":"terminal","enabled":True}]}
        with self.assertRaises(hermes.DirectorError) as cm:
            self.direct()
        self.assertEqual(cm.exception.code,"unsafe_tools")
        self.fixture.cap={**CAP,"model":"personal-agent"}
        with self.assertRaises(hermes.DirectorError) as cm:
            self.direct()
        self.assertEqual(cm.exception.code,"profile")
        self.assertEqual(self.fixture.posts,0)
        self.assertEqual(self.saved,{})

    def test_invalid_plan_rejects_unknown_duplicate_overlap_and_extra_fields(self):
        c=self.pool[0]
        overlap=next(x for x in self.pool if x["id"]!=c["id"] and max(x["start"],c["start"])<min(x["end"],c["end"]))
        row={"id":c["id"],"score":80,"reason":"hook"}
        plans=[
            {"selections":[{**row,"id":"forged"}]},
            {"selections":[row,row]},
            {"selections":[row,{**row,"id":overlap["id"]}]},
            {"selections":[{**row,"start":0}]},
            {"selections":[{**row,"score":True}]},
            {"selections":[{**row,"score":101}]},
            {"selections":[{**row,"reason":"shell"}]},
            {"selections":[]},
        ]
        for plan in plans:
            with self.subTest(plan=plan), self.assertRaises(hermes.DirectorError):
                hermes.parse_selection(json.dumps(plan),self.pool,3)
        for raw in ('{"selections": [],"selections":[]}', 'sure! {}', 'x'*16001):
            with self.assertRaises(hermes.DirectorError):
                hermes.parse_selection(raw,self.pool,3)

    def test_unknown_admission_not_reposted(self):
        self.fixture.post_error=httpx.ReadTimeout
        with self.assertRaises(hermes.DirectorError) as cm:
            self.direct()
        self.assertEqual(cm.exception.code,"timeout")
        self.assertNotIn(KEY,str(cm.exception))
        self.assertIsNone(self.saved["hermes-run"]["run_id"])
        with self.assertRaises(hermes.DirectorError) as cm:
            self.direct()
        self.assertEqual(cm.exception.code,"unknown_admission")
        self.assertEqual(self.fixture.posts,1)

    def test_timeout_stops_known_run(self):
        self.fixture.state="running"
        with patch.object(hermes,"MAX_WAIT",.03), patch.object(hermes,"POLL_INTERVAL",.005):
            with self.assertRaises(hermes.DirectorError) as cm:
                self.direct()
        self.assertEqual(cm.exception.code,"timeout")
        self.assertIn(("POST","/v1/runs/run_fixture/stop"),self.fixture.calls)

    def test_cancel_cooperative_stops_run(self):
        class Cancel(BaseException): pass
        self.fixture.state="running"
        def check():
            if self.fixture.entered_poll.is_set():
                raise Cancel()
        with self.assertRaises(Cancel):
            self.direct(check)
        self.assertIn(("POST","/v1/runs/run_fixture/stop"),self.fixture.calls)


class HermesWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.runtime=Path(self.tmp.name)/"data"
        self.video=Path(self.tmp.name)/"synthetic.mp4"
        subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-f","lavfi","-i",
                        "color=c=0x31333b:s=320x180:r=12:d=32","-c:v","libx264","-pix_fmt","yuv420p",str(self.video)],check=True)
        self.fixture=HermesFixture()
        self.env=patch.dict(os.environ,{"KLIPIN_HERMES_ENABLED":"1","KLIPIN_HERMES_API_KEY":KEY})
        self.env.start()
        self.addCleanup(self.env.stop)

    def client(self):
        return TestClient(app.create_app(self.runtime,hermes_transport=httpx.MockTransport(self.fixture.request)))

    def upload(self,c):
        with self.video.open("rb") as f:
            r=c.post("/api/upload",files={"file":("private-fixture.mp4",f,"video/mp4")})
        self.assertEqual(r.status_code,200,r.text)
        return r.json()["id"]

    def start(self,c,mid,**overrides):
        options={"rankingMode":"hermes","transcriptMode":"provided","captions":CUES,
                 "maxClips":2,"targetDuration":15,"faceTracking":False,"width":360,
                 "render":False,"deliveryPackage":True,**overrides}
        r=c.post("/api/auto/"+mid,json=options)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()["job_id"]

    def wait(self,c,jid):
        end=time.monotonic()+40
        while time.monotonic()<end:
            j=c.get("/api/jobs/"+jid).json()
            if j["status"] in ("done","error","cancelled","interrupted"):
                self.assertNotIn(KEY,json.dumps(j))
                return j
            time.sleep(.04)
        self.fail("timeout")

    def test_hermes_render_delivery_and_resume_checkpoint(self):
        with self.client() as c:
            h=c.get("/api/health").json()
            self.assertTrue(h["hermes"]["configured"])
            self.assertFalse(h["hermes"]["verified"])
            self.assertNotIn(KEY,json.dumps(h))
            self.assertEqual(self.fixture.calls,[])
            jid=self.start(c,self.upload(c),render=True)
            job=self.wait(c,jid)
            self.assertEqual(job["status"],"done",job)
            result=job["result"]
            self.assertEqual(result["director"]["status"],"ok")
            self.assertEqual(result["clipping_method"],"hermes")
            self.assertIn("candidates",job["checkpoints"])
            self.assertIn("hermes-run",job["checkpoints"])
            usage=c.get("/api/control").json()
            self.assertEqual(usage["today"]["hermes_runs"],1)
            self.assertEqual(usage["today"]["reported_tokens"],55)
            self.assertEqual(usage["quality"]["reviewed_plans"],1)
            self.assertNotIn("private-fixture",self.fixture.payload["input"])
            with ZipFile(self.runtime/"exports"/result["export"]["filename"]) as z:
                self.assertIsNone(z.testzip())
                self.assertIn("klip-01.mp4",z.namelist())
                self.assertIn("klip-01.srt",z.namelist())
                self.assertIn("manifest.json",z.namelist())
        journal=self.runtime/"jobs"/jid
        rec=json.loads((journal/"record.json").read_text())
        rec.update(status="running",progress=38)
        atomic_json(journal/"record.json",rec)
        with patch.dict(os.environ,{"KLIPIN_HERMES_API_KEY":""}):
            with self.client() as c:
                self.assertEqual(c.post("/api/jobs/"+jid+"/resume").status_code,200)
                job=self.wait(c,jid)
                self.assertEqual(job["status"],"done",job)
                self.assertEqual(job["result"]["director"]["provider"],"opencode-go")
                self.assertEqual(c.get("/api/control").json()["today"]["hermes_runs"],1)
        self.assertEqual(self.fixture.posts,1)
        self.assertNotIn(KEY,(journal/"request.json").read_text())

    def test_invalid_model_plan_falls_back_to_local_without_second_post(self):
        self.fixture.output='{"selections":[{"id":"invented","score":99,"reason":"hook"}]}'
        with self.client() as c:
            jid=self.start(c,self.upload(c))
            job=self.wait(c,jid)
            self.assertEqual(job["status"],"done",job)
            self.assertEqual(job["result"]["clipping_method"],"editorial")
            self.assertEqual(job["result"]["director"]["status"],"local_fallback")
            self.assertEqual(job["result"]["director"]["error_code"],"invalid_plan")
            self.assertEqual(self.fixture.posts,1)

    def test_no_opt_in_or_transcript_means_no_gateway(self):
        with self.client() as c:
            mid=self.upload(c)
            with patch.dict(os.environ,{"KLIPIN_HERMES_ENABLED":"0"}):
                self.assertEqual(c.post("/api/auto/"+mid,json={"rankingMode":"hermes",
                      "transcriptMode":"provided","captions":CUES}).status_code,503)
            local=self.wait(c,self.start(c,mid,rankingMode="editorial"))
            self.assertEqual(local["status"],"done")
            signal=self.wait(c,self.start(c,mid,transcriptMode="audio",captions=[]))
            self.assertEqual(signal["status"],"done")
            self.assertEqual(signal["result"]["director"]["status"],"skipped")
            self.assertEqual(self.fixture.calls,[])


if __name__ == "__main__":
    unittest.main()
