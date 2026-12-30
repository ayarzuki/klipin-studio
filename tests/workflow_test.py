"""Local persistence, cancellation, library and actual delivery-package integration."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
import zipfile
from fastapi.testclient import TestClient
from backend.app import create_app, RenderRequest, build_ass
from backend.jobs import JobManager, capture, atomic_json


def wait_until(fn, seconds=45):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        value=fn()
        if value: return value
        time.sleep(.045)
    raise AssertionError("Timeout waiting for expected state")


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="klipin-v07-")
        self.root=Path(self.temp.name)
        self.runtime=self.root/"runtime"
        self.source=self.root/"synthetic.mp4"
        subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","testsrc2=size=320x180:rate=24:duration=8","-c:v","libx264","-pix_fmt","yuv420p",str(self.source)],check=True)
    def tearDown(self): self.temp.cleanup()

    def upload(self,c):
        with self.source.open("rb") as f:
            r=c.post("/api/upload",files={"file":("synthetic.mp4",f,"video/mp4")})
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def job(self,c,jid):
        r=c.get("/api/jobs/"+jid);self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def wait(self,c,jid):
        def completed():
            j=self.job(c,jid)
            return j if j["status"] in {"done","error","cancelled","interrupted"} else None
        return wait_until(completed,90)

    def test_delivery_library_preferences_draft_reopen_cleanup(self):
        export=self.root/"my-exports";export.mkdir()
        with TestClient(create_app(self.runtime)) as c:
            m=self.upload(c);mid=m["id"]
            self.assertEqual(c.put("/api/preferences",json={"export_directory":"relative"}).status_code,400)
            self.assertEqual(c.put("/api/preferences",json={"export_directory":str(export)}).status_code,200)
            p={"id":"01234567-89ab-cdef-0123-456789abcdef","schema":7,"name":"Draft asli","source":{"name":m["name"]},"state":{"captions":[]}}
            self.assertEqual(c.post("/api/library/projects",json={"media_id":mid,"project":p}).status_code,200)
            self.assertEqual(c.get("/api/library/projects/"+p["id"]).json()["media"]["id"],mid)
            clips=[{"start":1.5,"end":3.5,"width":360,"clipName":"Topik pertama","captionPosition":"safe","renderProfile":"fast",
                    "captions":[{"start":1,"end":2.75,"text":"Kalimat asli"}]},
                   {"start":4,"end":6,"width":360,"clipName":"Topik kedua","renderProfile":"balanced"}]
            r=c.post("/api/batch/"+mid,json={"clips":clips,"deliveryPackage":True});self.assertEqual(r.status_code,200,r.text)
            jid=r.json()["job_id"];j=self.wait(c,jid);self.assertEqual(j["status"],"done",j)
            z=self.runtime/"exports"/(jid+".zip")
            with zipfile.ZipFile(z) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(len(archive.namelist()),7)
                self.assertIn(b"00:00:00,000 --> 00:00:01,250",archive.read("klip-01.srt"))
                self.assertEqual(archive.read("klip-02.srt"),b"")
                self.assertIn("Kalimat asli",archive.read("klip-01.txt").decode())
                manifest=json.loads(archive.read("manifest.json"));self.assertEqual(manifest["clips"][0]["title"],"Topik pertama")
                self.assertNotIn("url",manifest["clips"][0])
            copied=Path(j["result"]["copy_path"]);self.assertEqual(z.read_bytes(),copied.read_bytes())
            self.assertEqual(c.get("/api/library/clips/"+jid+"/1").status_code,200)
            self.assertEqual(c.get("/api/library/clips/"+jid+"/99").status_code,404)
            self.assertEqual(c.delete("/api/library/sources/"+mid+"?confirm=true").status_code,409)
            self.assertEqual(c.delete("/api/library/outputs/"+jid).status_code,400)
            self.assertEqual(c.delete("/api/jobs/"+jid+"?confirm=true").status_code,409)
            self.assertEqual(c.put("/api/preferences",json={"export_directory":str(export)},headers={"Origin":"https://untrusted.example"}).status_code,403)
        with TestClient(create_app(self.runtime)) as c:
            data=c.get("/api/library").json()
            self.assertEqual(len(data["outputs"]),1);self.assertEqual(len(data["projects"]),1)
            self.assertGreater(data["storage"]["managed_bytes"],z.stat().st_size)
            self.assertEqual(self.job(c,jid)["status"],"done")
            self.assertEqual(c.get("/api/library/projects/"+p["id"]).json()["project"],p)
            # A user copy (even modified) must never be overwritten.
            copied.write_bytes(b"preserve this external file")
            r=c.post("/api/library/outputs/"+jid+"/copy");self.assertEqual(r.status_code,200,r.text)
            self.assertNotEqual(r.json()["copy_path"],str(copied))
            self.assertEqual(copied.read_bytes(),b"preserve this external file")
            self.assertEqual(c.delete("/api/library/outputs/"+jid+"?confirm=true").status_code,200)
            self.assertFalse(z.exists());self.assertTrue(copied.exists())
            self.assertEqual(c.get("/api/library/clips/"+jid+"/1").status_code,404)
            self.assertEqual(c.delete("/api/jobs/"+jid+"?confirm=true").status_code,200)
            self.assertEqual(c.delete("/api/library/projects/"+p["id"]+"?confirm=true").status_code,200)
            self.assertEqual(c.delete("/api/library/sources/"+mid+"?confirm=true").status_code,200)
            self.assertTrue(self.source.exists())

    def test_real_ffmpeg_cancellation_queue_and_retry(self):
        directory=self.runtime/"jobs";directory.mkdir(parents=True)
        manager=JobManager(directory)
        def handler(jid,request):
            done=manager.load_checkpoint(jid,"step")
            if not done:
                manager.checkpoint(jid,"step",{"committed":True})
                capture(["ffmpeg","-v","error","-re","-f","lavfi","-i","testsrc2=duration=30:size=160x90:rate=10","-f","null","-"],timeout=40)
            return {"reused":bool(done)}
        manager.handler=handler
        try:
            jid=manager.submit("test",None,{})
            wait_until(lambda: manager.processes.get(jid))
            proc=manager.processes[jid]
            queued=manager.submit("test",None,{})
            self.assertEqual(manager.cancel(queued)["status"],"cancelled")
            manager.cancel(jid)
            wait_until(lambda: manager.get(jid)["status"]=="cancelled")
            self.assertIsNotNone(proc.poll())
            self.assertEqual(manager.get(jid)["checkpoints"],["step"])
            manager.resume(jid)
            wait_until(lambda: manager.get(jid)["status"]=="done")
            self.assertEqual(manager.get(jid)["result"],{"reused":True})
            self.assertEqual(manager.get(jid)["attempt"],2)
            self.assertEqual(manager.get(queued)["status"],"cancelled")
        finally: manager.shutdown()

    def test_hard_restart_reuses_real_render_and_auto_plan(self):
        # Prepare a genuine first MP4 checkpoint using the same API, then mark the
        # record as interrupted at the commit boundary. A separate real process kill
        # is tested below; this fixture proves MP4 reuse deterministically.
        with TestClient(create_app(self.runtime)) as c:
            m=self.upload(c)
            opts={"transcriptMode":"provided","captions":[{"start":0,"end":3,"text":"Ada dua hal penting."},{"start":3,"end":7,"text":"Pertama kita perlu memulai kerja."}],
                  "targetDuration":15,"maxClips":1,"faceTracking":False,"rankingMode":"editorial","width":360,"render":True,"deliveryPackage":True}
            jid=c.post("/api/auto/"+m["id"],json=opts).json()["job_id"]
            j=self.wait(c,jid);self.assertEqual(j["status"],"done",j)
            self.assertIn("transcript",j["checkpoints"]);self.assertIn("candidates",j["checkpoints"]);self.assertIn("framing-01",j["checkpoints"])
        journal=self.runtime/"jobs"/jid
        video=journal/"clips"/"klip-01.mp4"
        mtime=video.stat().st_mtime_ns;data=video.read_bytes()
        rec=json.loads((journal/"record.json").read_text());rec.update(status="running",progress=85)
        atomic_json(journal/"record.json",rec)
        (self.runtime/"exports"/(jid+".zip")).unlink()
        with TestClient(create_app(self.runtime)) as c:
            self.assertEqual(self.job(c,jid)["status"],"interrupted")
            self.assertEqual(c.get("/api/library/clips/"+jid+"/1").status_code,404)
            r=c.post("/api/jobs/"+jid+"/resume");self.assertEqual(r.status_code,200,r.text)
            j=self.wait(c,jid);self.assertEqual(j["status"],"done",j)
            self.assertEqual(j["attempt"],2)
            self.assertEqual(video.stat().st_mtime_ns,mtime)
            self.assertEqual(video.read_bytes(),data)

    def test_real_server_kill_mid_batch(self):
        # Start a real API subprocess and terminate it while FFmpeg renders clip 2.
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        base=f"http://127.0.0.1:{port}"
        env={**os.environ,"KLIPIN_DATA_DIR":str(self.runtime)}
        def start():
            p=subprocess.Popen([sys.executable,"-m","uvicorn","backend.app:app","--host","127.0.0.1","--port",str(port),"--log-level","error"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            def ready():
                try: return urllib.request.urlopen(base+"/api/health",timeout=.5).status==200
                except OSError: return False
            wait_until(ready,20)
            return p
        import httpx
        p=start()
        try:
            with self.source.open("rb") as f:
                r=httpx.post(base+"/api/upload",files={"file":("source.mp4",f,"video/mp4")},timeout=10,trust_env=False)
            self.assertEqual(r.status_code,200,r.text);mid=r.json()["id"]
            clips=[{"start":0,"end":1,"width":360,"renderProfile":"fast"},{"start":0,"end":8,"width":1080,"renderProfile":"quality"}]
            r=httpx.post(base+"/api/batch/"+mid,json={"clips":clips,"deliveryPackage":True},trust_env=False);r.raise_for_status();jid=r.json()["job_id"]
            folder=self.runtime/"jobs"/jid
            first=folder/"clips"/"klip-01.mp4"
            wait_until(lambda:first.exists() and bool(list(folder.glob("render.partial-*.mp4"))),30)
            before=first.stat().st_mtime_ns
            p.kill();p.wait(timeout=10)
            p=start()
            j=httpx.get(base+"/api/jobs/"+jid,trust_env=False).json();self.assertEqual(j["status"],"interrupted",j)
            self.assertEqual(httpx.get(base+"/api/exports/"+jid+".zip",trust_env=False).status_code,409)
            r=httpx.post(base+"/api/jobs/"+jid+"/resume",trust_env=False);r.raise_for_status()
            def terminal():
                j=httpx.get(base+"/api/jobs/"+jid,trust_env=False).json()
                return j if j["status"] in ("done","error") else None
            j=wait_until(terminal,100);self.assertEqual(j["status"],"done",j)
            self.assertEqual(first.stat().st_mtime_ns,before)
            self.assertEqual(j["completed_clips"],2)
            self.assertEqual(j["attempt"],2)
        finally:
            if p.poll() is None:p.terminate()
            try:p.wait(timeout=10)
            except subprocess.TimeoutExpired:p.kill();p.wait()

    def test_safe_area_ass_uses_higher_bottom_margin(self):
        normal=build_ass(RenderRequest(start=0,end=2),360,640)
        safe=build_ass(RenderRequest(start=0,end=2,captionPosition="safe"),360,640)
        self.assertIn(",90,1",normal.split("Style: Caption,")[1].splitlines()[0])
        self.assertIn(",141,1",safe.split("Style: Caption,")[1].splitlines()[0])

if __name__=="__main__":unittest.main()
