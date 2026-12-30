"""Run a real private end-to-end QA against an explicitly supplied local video.

Install requirements-dev and optional AI/vision dependencies for selected modes. Models download from the official
repository on first run unless already cached or KLIPIN_WHISPER_MODEL_DIR is set.
No transcript or media is printed; runtime gets removed after the check. Cloud STT
requires explicit --provider and a real API key and may incur charges.
"""
import argparse
import json
import tempfile
import subprocess
import time
from pathlib import Path
from zipfile import ZipFile
from backend.app import create_app
from fastapi.testclient import TestClient

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('--model',default='base',choices=['tiny','base','small'])
    parser.add_argument('--provider',choices=['local','deepgram','elevenlabs'],default='local',
                        help='Cloud providers send extracted audio and may incur real charges')
    parser.add_argument('--provider-fallback',action='store_true',help='Explicitly allow a second cloud request on eligible failure')
    parser.add_argument('--language',default='id')
    parser.add_argument('--target',type=int,default=15,choices=[15,30,45,60,90])
    parser.add_argument('--count',type=int,default=2,choices=range(1,9))
    parser.add_argument('--framing',choices=['speaker','light','face'],default='speaker')
    parser.add_argument('--focus',default='')
    parser.add_argument('--ranking',choices=['smart','editorial','ollama','hermes'],default='smart')
    parser.add_argument('--width',type=int,choices=[360,720,1080],default=360)
    parser.add_argument('--delivery',action='store_true',help='Verify MP4/SRT/TXT/manifest package')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='klipin-auto-qa-') as temp:
        runtime=Path(temp)
        with TestClient(create_app(runtime)) as client:
            with args.video.open('rb') as f:
                r=client.post('/api/upload',files={'file':(args.video.name,f,'video/mp4')})
            r.raise_for_status()
            mid=r.json()['id']
            r=client.post('/api/auto/'+mid,json={'language':args.language,'model':args.model,'provider':args.provider,'providerFallback':args.provider_fallback,'targetDuration':args.target,'maxClips':args.count,'allowFallback':False,'width':args.width,'render':True,'framingMode':args.framing,'focus':args.focus,'rankingMode':args.ranking,'deliveryPackage':args.delivery})
            r.raise_for_status()
            path='/api/jobs/'+r.json()['job_id']
            deadline=time.monotonic()+3600
            while time.monotonic()<deadline:
                job=client.get(path).json()
                if job['status'] in ('done','error','interrupted','cancelled'): break
                time.sleep(.5)
            if job['status']!='done': raise RuntimeError(job['message'])
            result=job['result']
            if args.ranking=='hermes' and (result.get('director') or {}).get('status')!='ok': raise RuntimeError('Hermes tidak menyelesaikan seleksi; periksa konfigurasi dan audit lokal.')
            if not result['export']: raise RuntimeError('Render gagal: '+' '.join(result['warnings']))
            with ZipFile(runtime/'exports'/result['export']['filename']) as archive:
                names=[n for n in archive.namelist() if n.endswith(".mp4")]
                assert len(names)==len(result['clips'])
                if args.delivery:
                    assert len(archive.namelist())==3*len(names)+1
                    manifest=json.loads(archive.read("manifest.json"))
                    assert len(manifest["clips"])==len(names)
                assert archive.testzip() is None
                for i,name in enumerate(names):
                    path=runtime/f"verify-{i}.mp4";path.write_bytes(archive.read(name))
                    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=width,height,codec_name:format=duration","-of","json",str(path)]))
                    stream=probe["streams"][0];assert stream["codec_name"]=="h264" and stream["width"]==args.width
                    c=result["clips"][i];assert abs(float(probe["format"]["duration"])-(c["end"]-c["start"]))<.18
            print(json.dumps({'transcript_method':result['transcript_method'],'stt_provider':(result.get('stt') or {}).get('provider'),'director':result.get('director'),'clipping_method':result['clipping_method'],'caption_count':len(result['captions']),'word_count':sum(len(c['words']) for c in result['captions']),'clips':[{'seconds':round(c['end']-c['start'],2),'face_samples':c['tracking']['detections'],'samples':c['tracking']['samples'],'speaker_samples':c['tracking'].get('active_speaker_samples',0),'speaker_switches':c['tracking'].get('speaker_switches',0),'multi_face_samples':c['tracking'].get('multi_face_samples',0),'speech_method':c['tracking'].get('speech_method'),'vision_method':c['tracking'].get('vision_method'),'landmark_frames':c['tracking'].get('landmark_frames'),'haar_fallback_frames':c['tracking'].get('haar_fallback_frames'),'fallback_samples':c['tracking'].get('fallback_samples'),'switch_times':c['tracking'].get('switch_times',[]),'keyframes':len(c['cropKeyframes']),'editorial_score':c.get('score'),'layouts':[m.get('layout') for m in c['motionCards']],'motion_types':[m['kind'] for m in c['motionCards']]} for c in result['clips']],'mp4_count':result['export']['count'],'delivery_package':result['export'].get('delivery_package'),'checkpoints':job.get('checkpoints'),'warnings':result['warnings']},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
