"""Integration checks against real FFmpeg, without a downloaded AI model.

Run: python -m unittest discover -s tests -p backend_test.py -v
"""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

from fastapi.testclient import TestClient
from backend.app import RenderRequest, ass_text, build_ass, create_app


class BackendIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="klipin-test-")
        cls.root = Path(cls.temp.name)
        cls.app = create_app(cls.root / "runtime")
        cls.client = TestClient(cls.app)
        cls.source = cls.root / "silent-source.mp4"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc2=size=640x360:rate=24:duration=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(cls.source)], check=True)
        with cls.source.open("rb") as handle:
            response = cls.client.post("/api/upload", files={"file": ("silent-source.mp4", handle, "video/mp4")})
        if response.status_code != 200:
            raise RuntimeError(response.text)
        cls.media = response.json()

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.temp.cleanup()

    def test_health_detects_optional_model_without_import(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        health = response.json()
        self.assertTrue(health["ffmpeg"])
        self.assertEqual(health["asr_available"], importlib.util.find_spec("faster_whisper") is not None)

    def test_source_byte_range_and_upload_metadata(self):
        self.assertEqual((self.media["width"], self.media["height"]), (640, 360))
        self.assertFalse(self.media["has_audio"])
        response = self.client.get(self.media["url"], headers={"Range": "bytes=0-99"})
        self.assertEqual(response.status_code, 206)
        self.assertEqual(len(response.content), 100)

    def test_silent_video_cannot_be_transcribed(self):
        response = self.client.post(f"/api/transcribe/{self.media['id']}", json={"language": "id", "model": "tiny"})
        self.assertEqual(response.status_code, 400)

    def test_render_real_vertical_mp4_with_subtitles_and_motion(self):
        settings = {"start": .5, "end": 2.5, "aspect": "9:16", "cropX": .7, "width": 360,
                    "captionsEnabled": True, "captions": [{"start": .2, "end": 1.3, "text": "Uji subtitle nyata"},
                                                          {"start": 1.3, "end": 3, "text": "Ada kartu motion"}],
                    "motionEnabled": True, "motionCards": [{"start": 1, "end": 2, "label": "HASIL", "value": "2 detik"}],
                    "title": "Klipin", "brand": "Studio lokal", "normalizeAudio": True, "theme": "bold"}
        response = self.client.post(f"/api/render/{self.media['id']}", json=settings)
        self.assertEqual(response.status_code, 200, response.text)
        job_id = response.json()["job_id"]
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            job = self.client.get(f"/api/jobs/{job_id}").json()
            if job["status"] in {"done", "error"}:
                break
            time.sleep(.1)
        self.assertEqual(job["status"], "done", job)
        result = job["result"]
        video = self.client.get(result["url"])
        self.assertEqual(video.status_code, 200)
        self.assertGreater(len(video.content), 1000)
        output = self.root / "downloaded.mp4"
        output.write_bytes(video.content)
        info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(output)], text=True))
        stream = next(s for s in info["streams"] if s["codec_type"] == "video")
        self.assertEqual((stream["width"], stream["height"], stream["codec_name"]), (360, 640, "h264"))
        self.assertAlmostEqual(float(info["format"]["duration"]), 2, delta=.12)
        self.assertFalse(result["has_audio"])
        generated_ass = (self.root / "runtime" / "jobs" / job_id / "captions.ass").read_text(encoding="utf-8-sig")
        self.assertIn("Uji subtitle", generated_ass)
        self.assertIn("2 detik", generated_ass)
        self.assertIn("0:00:00.50,0:00:01.50", generated_ass)

    def test_crop_y_static_and_keyframes_render_pixels(self):
        source=self.root/"crop-y-test.mp4"
        subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",
            "color=red:s=360x640:r=24:d=3,drawbox=x=0:y=320:w=360:h=320:color=blue:t=fill",
            "-c:v","libx264","-pix_fmt","yuv420p",str(source)],check=True)
        with source.open("rb") as f:
            r=self.client.post("/api/upload",files={"file":("crop-y-test.mp4",f,"video/mp4")})
        self.assertEqual(r.status_code,200,r.text)
        mid=r.json()["id"]
        for label,extra,expected in [
            ("top",{"cropY":0},["red","red"]),("bottom",{"cropY":1},["blue","blue"]),
            ("animated",{"cropKeyframes":[{"time":.25,"x":.5,"y":0},{"time":2.25,"x":.5,"y":1}]},["red","blue"])]:
            r=self.client.post("/api/render/"+mid,json={"start":.25,"end":2.25,"aspect":"16:9","width":360,
                "fit":"cover","captionsEnabled":False,"motionEnabled":False,"brand":"","title":"",**extra})
            self.assertEqual(r.status_code,200,r.text)
            result=self.wait_job(r.json()["job_id"])
            path=self.root/(label+".mp4");path.write_bytes(self.client.get(result["url"]).content)
            for sec,color in zip([.1,1.8],expected):
                pixel=subprocess.check_output(["ffmpeg","-v","error","-ss",str(sec),"-i",str(path),
                    "-vf","crop=2:2:320:180,scale=1:1,format=rgb24","-frames:v","1","-f","rawvideo","-"])
                self.assertEqual(len(pixel),3)
                if color=="red":self.assertGreater(pixel[0],pixel[2]+100)
                else:self.assertGreater(pixel[2],pixel[0]+100)

    def test_zoom_real_render_crops_edge(self):
        source=self.root/"zoom-pixels.mp4"
        subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",
            "color=blue:s=360x640:r=24:d=2,drawbox=x=0:y=0:w=360:h=25:color=red:t=fill",
            "-c:v","libx264","-pix_fmt","yuv420p",str(source)],check=True)
        with source.open("rb") as f:
            mid=self.client.post("/api/upload",files={"file":("zoom.mp4",f,"video/mp4")}).json()["id"]
        for zoom in [1,1.12]:
            result=self.wait_job(self.client.post("/api/render/"+mid,json={"start":0,"end":1,"aspect":"9:16",
                "width":360,"zoom":zoom,"cropX":.5,"cropY":.5,"captionsEnabled":False,"motionEnabled":False,"brand":"","title":""}).json()["job_id"])
            path=self.root/f"zoom-{zoom}.mp4";path.write_bytes(self.client.get(result["url"]).content)
            pixel=subprocess.check_output(["ffmpeg","-v","error","-ss","0.5","-i",str(path),
                "-vf","crop=2:2:180:4,scale=1:1,format=rgb24","-frames:v","1","-f","rawvideo","-"])
            if zoom==1:self.assertGreater(pixel[0],pixel[2]+100)
            else:self.assertGreater(pixel[2],pixel[0]+100)

    def test_invalid_ranges_and_corrupt_media(self):
        route = f"/api/render/{self.media['id']}"
        self.assertEqual(self.client.post(route, json={"start": 3, "end": 2}).status_code, 422)
        self.assertEqual(self.client.post(route, json={"start": 0, "end": 10}).status_code, 400)
        self.assertEqual(self.client.post(route, json={"start": 0, "end": 1, "cropX": 4}).status_code, 422)
        response = self.client.post("/api/upload", files={"file": ("bad.mp4", b"not media", "video/mp4")})
        self.assertEqual(response.status_code, 400)

    def test_landscape_contain_preserves_audio_with_normalization(self):
        audio_source = self.root / "audio-source.mp4"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(self.source),
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "4", "-c:v", "copy", "-c:a", "aac", str(audio_source)], check=True)
        with audio_source.open("rb") as handle:
            media = self.client.post("/api/upload", files={"file": ("audio-source.mp4", handle, "video/mp4")}).json()
        self.assertTrue(media["has_audio"])
        response = self.client.post(f"/api/render/{media['id']}", json={"start": .25, "end": 1.75, "width": 360,
                                    "aspect": "16:9", "fit": "contain", "normalizeAudio": True, "brand": ""})
        self.assertEqual(response.status_code, 200, response.text)
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            job = self.client.get("/api/jobs/" + response.json()["job_id"]).json()
            if job["status"] in {"done", "error"}:
                break
            time.sleep(.1)
        self.assertEqual(job["status"], "done", job)
        result = job["result"]
        self.assertEqual((result["width"], result["height"]), (640, 360))
        self.assertTrue(result["has_audio"])
        self.assertAlmostEqual(result["duration"], 1.5, delta=.15)

    def wait_job(self, job_id):
        deadline=time.monotonic()+40
        while time.monotonic()<deadline:
            job=self.client.get('/api/jobs/'+job_id).json()
            if job['status'] in {'done','error'}: break
            time.sleep(.1)
        self.assertEqual(job['status'],'done',job)
        return job['result']

    def test_broll_keyframes_and_word_timestamps(self):
        import base64,io
        from PIL import Image
        buf=io.BytesIO(); Image.new('RGB',(320,240),(0,200,0)).save(buf,format='JPEG')
        data='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()
        settings={'start':.5,'end':2.5,'aspect':'9:16','width':360,'brand':'','title':'',
                  'captionEnabled':True,'wordHighlight':True,'captions':[{'start':.5,'end':2.5,'text':'Satu dua','words':[{'start':.5,'end':1.5,'word':'Satu'},{'start':1.5,'end':2.5,'word':'dua'}]}],
                  'broll':[{'start':1.1,'end':1.9,'data':data}],
                  'cropKeyframes':[{'time':.5,'x':.1},{'time':2.5,'x':.9}]}
        response=self.client.post('/api/render/'+self.media['id'],json=settings)
        self.assertEqual(response.status_code,200,response.text)
        result=self.wait_job(response.json()['job_id'])
        self.assertEqual(result['framing'],'keyframes'); self.assertEqual(result['caption_timing'],'word')
        output=self.root/'broll.mp4';output.write_bytes(self.client.get(result['url']).content)
        px=subprocess.check_output(['ffmpeg','-v','error','-ss','1.0','-i',str(output),'-frames:v','1','-vf','crop=2:2:20:20','-f','rawvideo','-pix_fmt','rgb24','pipe:1'])
        self.assertGreater(px[1],150);self.assertLess(px[0],45);self.assertLess(px[2],45)

    def test_waveform_is_derived_from_audio_samples(self):
        absent=self.client.get('/api/waveform/'+self.media['id']).json()
        self.assertFalse(absent['has_audio']);self.assertEqual(absent['peaks'],[])
        audio=self.root/'waveform-source.mp4'
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(self.source),'-f','lavfi','-i','sine=frequency=300:duration=2','-c:v','copy','-c:a','aac','-t','2',str(audio)],check=True)
        with audio.open('rb') as handle: media=self.client.post('/api/upload',files={'file':('waveform.mp4',handle,'video/mp4')}).json()
        data=self.client.get('/api/waveform/'+media['id']).json()
        self.assertTrue(data['has_audio']);self.assertEqual(len(data['peaks']),160);self.assertGreater(max(data['peaks']),.02)

    def test_batch_zip_has_multiple_real_mp4(self):
        import zipfile,io
        clips=[{'start':.1,'end':.9,'width':360},{'start':1.1,'end':2.3,'width':360,'aspect':'1:1'}]
        response=self.client.post('/api/batch/'+self.media['id'],json={'clips':clips})
        self.assertEqual(response.status_code,200,response.text)
        result=self.wait_job(response.json()['job_id']);self.assertEqual(result['count'],2)
        content=self.client.get(result['url']);self.assertEqual(content.status_code,200)
        with zipfile.ZipFile(io.BytesIO(content.content)) as archive:
            self.assertEqual(archive.namelist(),['klip-01.mp4','klip-02.mp4'])
            for item in archive.namelist(): self.assertIn(b'ftyp',archive.read(item)[:32])

    def test_plan_motion_grounded_spoken_numbers_and_topic(self):
        from backend.automation import plan_motion,transcript_candidates
        cues=[{'start':0,'end':4,'text':'Dari seratus juta menjadi satu miliar.'},
              {'start':5,'end':9,'text':'Turun sepuluh persen.'},
              {'start':10,'end':14,'text':'Harga saham pada periode ini.'},
              {'start':15,'end':19,'text':'Ada tiga langkah penting.'}]
        cards=plan_motion(cues,0,19)
        self.assertEqual([c['kind'] for c in cards],['comparison','percentage','concept','steps'])
        self.assertEqual((cards[0]['value'],cards[0]['secondary']),('100 juta','1 miliar'))
        self.assertAlmostEqual(cards[1]['metric'],.1)
        self.assertEqual(cards[2]['value'],'Harga saham')
        self.assertEqual(cards[3]['metric'],.3)
        self.assertEqual(plan_motion([],0,19),[])
        self.assertEqual(plan_motion([{'start':0,'end':4,'text':'Turun dua puluh lima persen.'}],0,4)[0]['metric'],.25)
        self.assertEqual(plan_motion([{'start':0,'end':4,'text':'Naik 10.000 persen.'}],0,4)[0]['kind'],'metric')
        candidates=transcript_candidates(cues,19,15,2)
        self.assertTrue(candidates)
        for c in candidates: self.assertIn(c['end'],[4,9,14,19])

    def test_podcast_default_auto_and_frozen_frames(self):
        demo = Path(__file__).resolve().parents[1] / "dist" / "demo.mp4"
        media = self.client.post("/api/upload", files={"file": ("demo.mp4", demo.read_bytes(), "video/mp4")}).json()
        opts = dict(captions=[dict(start=3,end=7,text="Kenapa usaha kecil bisa tumbuh?"),
                              dict(start=7,end=12,text="Pendapatan naik 10 persen."),
                              dict(start=12,end=18,text="Ini penjelasan selengkapnya.")],
                    transcriptMode="provided", rankingMode="editorial", targetDuration=15,
                    maxClips=1, width=360, faceTracking=False, render=False)
        job = self.client.post("/api/auto/"+media["id"], json=opts).json()
        clip = self.wait_job(job["job_id"])["clips"][0]
        self.assertTrue(clip["openingEnabled"])
        self.assertEqual(clip["podcastPreset"],"clean")
        self.assertTrue(clip["overlayTitle"])
        self.assertEqual(clip["motionCards"],[])
        # Moving test pattern. Render an offset excerpt with a short opening.
        params = dict(start=.5,end=3.5,openingEnabled=True,title="Hook",brand="",width=360)
        job = self.client.post("/api/render/"+self.media["id"],json=params).json()
        result = self.wait_job(job["job_id"])
        self.assertAlmostEqual(result["duration"],3,delta=.1)
        mp4 = self.root / "opening.mp4"
        mp4.write_bytes(self.client.get(result["url"]).content)
        def frame(t):
            return subprocess.check_output(["ffmpeg","-v","error","-ss",str(t),"-i",str(mp4),
                "-frames:v","1","-vf","scale=36:64","-pix_fmt","gray","-f","rawvideo","-"])
        first,second,live = map(frame,(.1,.75,1.7))
        self.assertEqual(len(first),36*64)
        def delta(a,b):
            return sum(abs(x-y) for x,y in zip(a,b))/len(a)
        self.assertLess(delta(first,second),2)
        self.assertGreater(delta(second,live),10)

    def test_hybrid_compact_motion_renders_with_opening(self):
        cue = {"start": .5, "end": 3.5, "text": "Harga naik 25 persen."}
        card = {"start": 2., "end": 3.4, "label": "PERSENTASE", "value": "25 persen",
                "kind": "percentage", "metric": .25, "layout": "compact"}
        job = self.client.post("/api/render/"+self.media["id"], json={
            "start": .5, "end": 3.5, "width": 360, "brand": "", "title": "Hook podcast",
            "openingEnabled": True, "captions": [cue], "motionCards": [card],
            "motionEnabled": True, "normalizeAudio": False,
        }).json()
        result = self.wait_job(job["job_id"])
        self.assertEqual((result["width"], result["height"]), (360, 640))
        self.assertAlmostEqual(result["duration"], 3., delta=.1)
        output = self.root / "hybrid-compact.mp4"
        output.write_bytes(self.client.get(result["url"]).content)
        ass = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(output), "-vf",
                                       "select='eq(n,15)',scale=36:64", "-frames:v", "1",
                                       "-pix_fmt", "gray", "-f", "rawvideo", "-"], timeout=15)
        self.assertEqual(len(ass), 36*64)

    def test_one_click_auto_with_transcript_and_real_zip(self):
        import zipfile,io
        demo=Path(__file__).resolve().parents[1]/'dist'/'demo.mp4'
        with demo.open('rb') as handle:
            r=self.client.post('/api/upload',files={'file':('demo.mp4',handle,'video/mp4')})
        self.assertEqual(r.status_code,200,r.text)
        media=r.json()
        cues=[{'start':0,'end':5,'text':'Dari Rp100 juta menjadi Rp1 miliar.'},
              {'start':5,'end':9,'text':'Turun 10 persen.'},
              {'start':14,'end':19,'text':'Tiga langkah untuk laporan keuangan.'},
              {'start':19,'end':23,'text':'Harga saham.'}]
        opts={'podcastPreset':'cinematic','openingEnabled':False,'captions':cues,'transcriptMode':'provided','rankingMode':'editorial','targetDuration':15,'maxClips':2,'width':360,'faceTracking':False,'render':True}
        r=self.client.post('/api/auto/'+media['id'],json=opts)
        self.assertEqual(r.status_code,200,r.text)
        result=self.wait_job(r.json()['job_id'])
        self.assertEqual(result['transcript_method'],'provided')
        self.assertEqual(result['clipping_method'],'editorial')
        self.assertEqual(len(result['clips']),2)
        for clip in result['clips']:
            self.assertTrue(clip['motionCards'])
            self.assertFalse(clip['overlayTitle'])
            self.assertTrue(all(clip['start']<=m['start']<m['end']<=clip['end'] for m in clip['motionCards']))
        self.assertTrue(all(max(a['start'],b['start'])>=min(a['end'],b['end']) for i,a in enumerate(result['clips']) for b in result['clips'][i+1:]))
        z=self.client.get(result['export']['url'])
        self.assertEqual(z.status_code,200)
        with zipfile.ZipFile(io.BytesIO(z.content)) as archive:
            self.assertEqual(len(archive.namelist()),2)
            for i,n in enumerate(archive.namelist()):
                out=self.root/('auto-'+n);out.write_bytes(archive.read(n))
                v=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=width,height,codec_name:format=duration','-of','json',str(out)]))
                self.assertEqual((v['streams'][0]['width'],v['streams'][0]['height'],v['streams'][0]['codec_name']),(360,640,'h264'))
                self.assertAlmostEqual(float(v['format']['duration']),result['clips'][i]['end']-result['clips'][i]['start'],delta=.12)

    def test_auto_strict_and_honest_fallback(self):
        url='/api/auto/'+self.media['id']
        self.assertEqual(self.client.post(url,json={'transcriptMode':'provided'}).status_code,400)
        self.assertEqual(self.client.post(url,json={'captions':[{'start':0,'end':10,'text':'bad'}]}).status_code,400)
        r=self.client.post(url,json={'allowFallback':False,'render':False})
        deadline=time.monotonic()+20
        while time.monotonic()<deadline:
            job=self.client.get('/api/jobs/'+r.json()['job_id']).json()
            if job['status'] in ('done','error'):break
            time.sleep(.1)
        self.assertEqual(job['status'],'error')
        r=self.client.post(url,json={'transcriptMode':'audio','render':False,'faceTracking':False})
        data=self.wait_job(r.json()['job_id'])
        self.assertEqual(data['transcript_method'],'none')
        self.assertEqual(data['clipping_method'],'interval')
        self.assertEqual(data['captions'],[])
        self.assertEqual(data['clips'][0]['motionCards'],[])
        self.assertIsNone(data['export'])
        self.assertTrue(data['warnings'])

    def test_auto_audio_energy_uses_nonzero_source(self):
        audio=self.root/'signal-source.mp4'
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(self.source),'-f','lavfi','-i','sine=frequency=350:duration=4','-c:v','copy','-c:a','aac','-t','4',str(audio)],check=True)
        with audio.open('rb') as f: media=self.client.post('/api/upload',files={'file':(audio.name,f,'video/mp4')}).json()
        r=self.client.post('/api/auto/'+media['id'],json={'transcriptMode':'audio','render':False,'faceTracking':False})
        result=self.wait_job(r.json()['job_id'])
        self.assertEqual(result['clipping_method'],'audio-energy')
        self.assertEqual(result['transcript_method'],'none')
        self.assertFalse(result['clips'][0]['motionCards'])

    def test_cross_origin_write_rejected_and_ass_text_is_literal(self):
        response = self.client.post("/api/upload", headers={"Origin": "https://unrelated.example"}, files={"file": ("a.mp4", b"bad")})
        self.assertEqual(response.status_code, 403)
        text = ass_text(r"{\pos(0,0)} Literal text")
        self.assertNotIn("{", text)
        self.assertNotIn("}", text)
        self.assertNotIn("\\pos", text)


class PersonalStudioTests(unittest.TestCase):
    def test_landmark_motion_and_votes(self):
        from backend.landmarks import lip_activity,select_landmark_speaker
        self.assertEqual(lip_activity((0,0,0,0,0),(0,0,0,0,0)),0)
        self.assertGreater(lip_activity((0,0,0,0,0),(.2,0,.5,0,0)),.1)
        self.assertEqual(select_landmark_speaker({1:.3},None,None,0,False),(None,None,0,False))
        a=select_landmark_speaker({1:.3,2:.01},None,None,0,True)
        self.assertEqual(a,(None,1,1,False))
        self.assertEqual(select_landmark_speaker({1:.3,2:.01},*a[:3],True),(1,None,0,True))
        self.assertFalse(select_landmark_speaker({1:.3,2:.29},1,None,0,True)[-1])
    def test_landmark_hash_rejects_bad_override(self):
        from backend.landmarks import load_model_path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.task";p.write_bytes(b"invalid")
            with patch.dict(os.environ,{"KLIPIN_LANDMARK_MODEL_PATH":str(p)}):
                with self.assertRaises(RuntimeError):load_model_path(Path(d))
    def test_landmark_unavailable_fallback_is_labelled(self):
        from backend.landmarks import smart_speaker_keyframes
        from unittest.mock import patch
        with patch("backend.landmarks.landmark_keyframes",side_effect=RuntimeError),patch("backend.landmarks.active_speaker_keyframes",return_value={"keyframes":[]}):
            result=smart_speaker_keyframes(Path("none"),0,2,"9:16",lambda *_:None)
        self.assertTrue(result["landmark_fallback"])
        self.assertEqual(result["vision_method"],"haar-mouth-motion")
    def test_landmark_track_matching(self):
        from backend.landmarks import match_tracks
        a={"box":(.1,.1,.3,.3),"cx":.2,"cy":.2,"area":.04,"time":0}
        b={"box":(.7,.1,.9,.3),"cx":.8,"cy":.2,"area":.04,"time":0}
        self.assertEqual(match_tracks({1:a,2:b},[b,a],.08),{0:2,1:1})
    def test_group_caption_words(self):
        from backend.captions import group_words
        from backend.app import Word
        words=[Word(start=i*.2,end=i*.2+.18,word="uji") for i in range(7)]
        self.assertEqual([len(x) for x in group_words(words,"punch")],[4,3])
        self.assertEqual([len(x) for x in group_words(words,"standard")],[6,1])
    def test_cinematic_scene_real_ring_ass(self):
        a=build_ass(RenderRequest(start=0,end=4,motionCards=[{"start":0,"end":4,"kind":"percentage","label":"PERSENTASE","value":"25 persen","layout":"cinematic"}]),720,1280)
        self.assertIn("25%",a);self.assertIn("0 — 100%",a)
        self.assertGreater(a.count("Dialogue:"),40)
        self.assertIn(r"\move(",a)
    def test_focus_editorial_lexical(self):
        from backend.editorial import rank_editorial
        cues=[{"start":i*4,"end":i*4+3.8,"text":t} for i,t in enumerate(["Kenapa investasi saham penting?","Investasi saham punya risiko.","Pelajari saham dengan sabar.","Memasak nasi perlu air.","Resep memasak yang mudah.","Masak nasi hingga matang."])]
        with tempfile.TemporaryDirectory() as d:
            ranked,mode,_=rank_editorial(cues,24,15,1,"editorial",Path(d),focus="investasi saham")
        self.assertTrue(ranked)
        self.assertGreater(ranked[0]["editorial"]["focus"],0)
        self.assertEqual(mode,"editorial")

if __name__ == "__main__":
    unittest.main()

class SmartEngineTests(unittest.TestCase):
    def test_comparable_scale_only(self):
        from backend.motion_scene import comparison_scale,percentage_value
        self.assertEqual(comparison_scale('100 juta','1 miliar'),(.1,1.))
        self.assertIsNone(comparison_scale('Rp100 juta','1 miliar'))
        self.assertIsNone(comparison_scale('10.000 juta','2 juta'))
        self.assertEqual(percentage_value('25,5 persen'),.255)
        self.assertIsNone(percentage_value('150%'))
        self.assertIsNone(percentage_value('10.000%'))

    def test_speaker_requires_speech_dominance_and_two_votes(self):
        from backend.speaker import select_speaker
        self.assertEqual(select_speaker({1:.08,2:.01},None,None,0,False),(None,None,0,False))
        self.assertEqual(select_speaker({1:.08,2:.079},1,None,0,True),(1,None,0,False))
        self.assertEqual(select_speaker({1:.01,2:.08},1,None,0,True),(1,2,1,False))
        self.assertEqual(select_speaker({1:.01,2:.08},1,2,1,True),(2,None,0,True))

    def test_keyframe_compression_preserves_switch(self):
        from backend.speaker import compress_points
        pts=[{'time':i/8,'x':.1 if i<90 else .9,'y':.5} for i in range(180)]
        kept=compress_points(pts)
        self.assertLessEqual(len(kept),60)
        self.assertEqual(kept[0],pts[0]);self.assertEqual(kept[-1],pts[-1])
        self.assertIn(pts[89],kept);self.assertIn(pts[90],kept)

    def test_editorial_ranking_with_honest_fallback(self):
        from backend.editorial import rank_editorial
        from unittest.mock import patch
        cues=[{'start':0,'end':4,'text':'Halo semuanya, selamat datang.'},
              {'start':4,'end':9,'text':'Kenapa laporan berubah? Pendapatan naik 10 persen.'},
              {'start':9,'end':14,'text':'Artinya strategi ini perlu dievaluasi.'},
              {'start':16,'end':22,'text':'Tiga langkah mengatur waktu belajar.'},
              {'start':22,'end':29,'text':'Mulai dengan rencana dan evaluasi. Itulah kesimpulannya.'}]
        with patch('backend.editorial.embed_texts',side_effect=RuntimeError('offline')):
            ranked,method,warnings=rank_editorial(cues,30,15,2,'smart',Path('/tmp'),lambda _:None)
        self.assertEqual(method,'editorial');self.assertTrue(warnings);self.assertTrue(ranked)
        for c in ranked:
            self.assertTrue(0<=c['score']<=100)
            self.assertTrue(all(0<=v<=100 for v in c['editorial'].values() if v is not None))
        self.assertTrue(all(max(a['start'],b['start'])>=min(a['end'],b['end']) for i,a in enumerate(ranked) for b in ranked[i+1:]))

if __name__ == '__main__':
    unittest.main()
