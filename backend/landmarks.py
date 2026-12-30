"""Local neural landmarks + temporal mouth geometry; AV estimate, not diarization."""
from __future__ import annotations

from collections import deque
import hashlib
import importlib.util
import math
import os
from pathlib import Path
import subprocess
from .jobs import capture
import urllib.request

from .speaker import speech_intervals, compress_points, active_speaker_keyframes
from .fusion import SpeakerFusion

MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
MODEL_SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"


def landmark_supported():
    return importlib.util.find_spec("mediapipe") is not None


def verified(path):
    return path.is_file() and path.stat().st_size < 8_000_000 and hashlib.sha256(path.read_bytes()).hexdigest() == MODEL_SHA256


def load_model_path(cache):
    override = os.getenv("KLIPIN_LANDMARK_MODEL_PATH", "").strip()
    if override:
        p=Path(override)
        if not verified(p): raise RuntimeError("File landmark override tidak cocok SHA-256 resmi.")
        return p
    cache=Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    p=cache/"face_landmarker.task"
    if verified(p): return p
    with urllib.request.urlopen(MODEL_URL, timeout=30) as response:
        data=response.read(8_000_001)
    if len(data)>8_000_000 or hashlib.sha256(data).hexdigest()!=MODEL_SHA256:
        raise RuntimeError("Verifikasi model landmark gagal.")
    tmp=p.with_suffix(".tmp")
    tmp.write_bytes(data); tmp.replace(p)
    return p


def iou(a,b):
    x=max(0,min(a[2],b[2])-max(a[0],b[0]))
    y=max(0,min(a[3],b[3])-max(a[1],b[1]))
    return x*y/max(1e-8,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-x*y)


def detect_faces(detector,image):
    import cv2
    import mediapipe as mp
    h,w=image.shape[:2]; regions=[(0,0,w,h)]
    if w/h>.95:
        size=min(w,round(w*.64))
        regions.extend([(0,0,size,h),(w-size,0,w,h)])
    found=[]
    for x,y,x2,y2 in regions:
        roi=image[y:y2,x:x2]
        if roi.size==0: continue
        factor=min(1.,640/max(roi.shape[:2]))
        if factor<1: roi=cv2.resize(roi,None,fx=factor,fy=factor)
        ans=detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(roi,cv2.COLOR_BGR2RGB)))
        for j,points in enumerate(ans.face_landmarks):
            def xy(k):return ((x+points[k].x*(x2-x))/w,(y+points[k].y*(y2-y))/h)
            def dist(a,b):
                p,q=xy(a),xy(b)
                return math.hypot((p[0]-q[0])*w,(p[1]-q[1])*h)
            xs=[(x+p.x*(x2-x))/w for p in points]; ys=[(y+p.y*(y2-y))/h for p in points]
            box=(max(0,min(xs)),max(0,min(ys)),min(1,max(xs)),min(1,max(ys)))
            area=(box[2]-box[0])*(box[3]-box[1])
            if area<.00045:continue
            blend={z.category_name:z.score for z in ans.face_blendshapes[j]} if j<len(ans.face_blendshapes) else {}
            gap=dist(13,14)/max(1,dist(78,308))
            spread=dist(78,308)/max(1,dist(33,263))
            item=dict(box=box,cx=(box[0]+box[2])/2,cy=(box[1]+box[3])/2,area=area,
                lip=(gap,spread,float(blend.get("jawOpen",0)),float(blend.get("mouthFunnel",0)),float(blend.get("mouthPucker",0))),neural=True)
            if not any(iou(box,a["box"])>.36 or math.hypot(item["cx"]-a["cx"],item["cy"]-a["cy"])<.04 for a in found):
                found.append(item)
    return sorted(found,key=lambda q:-q["area"])[:6]


def match_tracks(tracks,faces,t):
    pairs=[]
    for k,tr in tracks.items():
        dt=t-tr["time"]
        if dt>.9:continue
        for j,f in enumerate(faces):
            dx=tr["cx"]+tr.get("vx",0)*min(dt,.25)-f["cx"]
            dy=tr["cy"]+tr.get("vy",0)*min(dt,.25)-f["cy"]
            cost=math.hypot(dx,dy)+.045*abs(math.log(max(1e-6,f["area"]/tr["area"])))+.045*(1-iou(tr["box"],f["box"]))
            if cost<.23:pairs.append((cost,k,j))
    usedk=set(); usedj=set(); result={}
    for cost,k,j in sorted(pairs):
        if k not in usedk and j not in usedj:
            result[j]=k;usedk.add(k);usedj.add(j)
    return result


def lip_activity(a,b):
    if a is None or b is None:return 0.
    return abs(a[0]-b[0])*.65+abs(a[1]-b[1])*.22+abs(a[2]-b[2])*.45+abs(a[3]-b[3])*.1+abs(a[4]-b[4])*.1


def select_landmark_speaker(scores,previous,pending,votes,speech):
    if not speech or not scores:return previous,None,0,False
    ranked=sorted(scores.items(),key=lambda x:-x[1]); best,value=ranked[0]; rival=ranked[1][1] if len(ranked)>1 else 0
    if value<.018 or len(ranked)>1 and (value<rival*1.32 or value-rival<.009):
        return previous,None,0,False
    if previous==best:return best,None,0,True
    votes=votes+1 if pending==best else 1
    return (best,None,0,True) if votes>=2 else (previous,best,votes,False)


def audio_envelope(path,start,end):
    import numpy as np
    try:
        data=capture(["ffmpeg","-v","error","-nostdin","-ss",str(start),"-i",str(path),"-t",str(end-start),"-map","0:a:0","-vn","-ac","1","-ar","16000","-f","f32le","-"],stderr=subprocess.DEVNULL,timeout=90)
        audio=np.frombuffer(data,dtype="<f4")
        return [float(np.sqrt(np.mean(v*v))) for v in np.array_split(audio,max(1,round((end-start)*12))) if len(v)]
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired):return []


def landmark_keyframes(path,start,end,aspect,update,cues=(),cache=None):
    import cv2
    import mediapipe as mp
    import numpy as np
    from mediapipe.tasks.python import BaseOptions, vision
    model=load_model_path(cache or Path.home()/".cache"/"klipin"/"landmark")
    cap=cv2.VideoCapture(str(path))
    if not cap.isOpened():raise RuntimeError("Video tidak dapat dibuka.")
    opts=vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(model)),
        running_mode=vision.RunningMode.IMAGE,num_faces=6, min_face_detection_confidence=.38,
        min_face_presence_confidence=.42,output_face_blendshapes=True)
    haar=cv2.CascadeClassifier(str(Path(cv2.data.haarcascades)/"haarcascade_frontalface_default.xml"))
    spans,speech_method=speech_intervals(path,start,end,cues)
    envelope=audio_envelope(path,start,end) if spans else []
    fusion=SpeakerFusion(cues,start,end,.018); face_heights=[]
    fps=cap.get(cv2.CAP_PROP_FPS) or 25
    target=min(12.,1080/max(.25,end-start))
    stride=max(1,round(fps/target));count=min(1080,max(1,math.ceil((end-start)*fps/stride)))
    cap.set(cv2.CAP_PROP_POS_MSEC,start*1000)
    ratio={"9:16":9/16,"1:1":1.,"16:9":16/9}[aspect]
    tracks={};next_id=1;chosen=pending=fallback_subject=None;votes=0
    points=[];segments=[];switch_times=[];prior=None;last_evidence=None;prev_x=prev_y=.5;lost=0
    n=detections=multi=shots=active=switches=fallback=speech_samples=landmark_frames=haar_frames=0
    update(2,"Menganalisis face landmarks + speech")
    try:
        with vision.FaceLandmarker.create_from_options(opts) as detector:
            for i in range(count):
                ok,frame=cap.read()
                if not ok:break
                t=min(end,start+i*stride/fps);h,w=frame.shape[:2]
                gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
                thumb=cv2.resize(gray,(32,18)).astype("float32")
                shot=prior is not None and float(np.abs(thumb-prior).mean())>48
                prior=thumb
                if shot:tracks.clear();chosen=pending=fallback_subject=last_evidence=None; votes=0;shots+=1;fusion.reset()
                faces=detect_faces(detector,frame)
                if faces:landmark_frames+=1
                elif not haar.empty():
                    factor=min(1,640/w); small=cv2.resize(gray,None,fx=factor,fy=factor)
                    for x,y,bw,bh in haar.detectMultiScale(cv2.equalizeHist(small),1.1,5,minSize=(24,24)):
                        x=x/small.shape[1]; y=y/small.shape[0];bw=bw/small.shape[1];bh=bh/small.shape[0]
                        faces.append(dict(box=(x,y,x+bw,y+bh),cx=x+bw/2,cy=y+bh/2,area=bw*bh,lip=None,neural=False))
                    if faces:haar_frames+=1
                if faces:detections+=1
                if len(faces)>1:multi+=1
                assigned=match_tracks(tracks,faces,t);visible=[]
                for j,f in enumerate(faces[:6]):
                    k=assigned.get(j)
                    if k is None:k=next_id;next_id+=1
                    tr=tracks.get(k,dict(history=deque(maxlen=5),lip=None))
                    dt=max(.01,t-tr.get("time",t))
                    vx=(f["cx"]-tr.get("cx",f["cx"]))/dt;vy=(f["cy"]-tr.get("cy",f["cy"]))/dt
                    activity=lip_activity(tr.get("lip"),f["lip"]) if f["neural"] else 0.
                    if not f["neural"]:tr["history"].clear()
                    else:tr["history"].append((activity,f["lip"][0],envelope[min(len(envelope)-1,round((t-start)*12))] if envelope else 0))
                    tr.update(f,time=t,vx=vx,vy=vy)
                    tracks[k]=tr;visible.append(k)
                tracks={k:v for k,v in tracks.items() if t-v["time"]<1.2}
                speech=any(a-.10<=t<=b+.10 for a,b in spans)
                speech_samples+=speech
                scores={}
                for k in visible:
                    tr=tracks[k]; hist=tr["history"]
                    if not tr["neural"] or len(hist)<2:continue
                    acts=[p[0] for p in hist]
                    signal=.68*sum(acts)/len(acts)+.32*max(acts)
                    if len(hist)>=4:
                        a=np.array([p[1] for p in hist]);b=np.array([p[2] for p in hist])
                        if a.std()>.002 and b.std()>.001:
                            signal*=1+.12*max(0,float(np.corrcoef(a,b)[0,1]))
                    scores[k]=signal
                old=chosen
                if chosen not in tracks:chosen=None
                chosen,pending,votes,evidence=select_landmark_speaker(scores,chosen,pending,votes,speech)
                chosen,pending,votes,evidence,fused=fusion.step(t,scores,visible,chosen,evidence,speech,pending,votes)
                subject=None
                if (evidence or fused) and chosen in visible and tracks[chosen]["neural"]:
                    subject=chosen;active+=int(evidence)
                    if last_evidence is not None and last_evidence!=chosen:
                        switches+=1;switch_times.append(round(t,3))
                    last_evidence=chosen
                    if segments and segments[-1]["speaker"]==chosen and segments[-1].get("evidence")==("fusion" if fused else "visual") and t-segments[-1]["end"]<=.25:
                        segments[-1]["end"]=round(min(end,t+stride/fps),3);segments[-1]["samples"]+=1
                    else:segments.append(dict(speaker=chosen,start=round(t,3),end=round(min(end,t+stride/fps),3),samples=1,evidence="fusion" if fused else "visual"))
                else:
                    fallback+=1
                    if chosen in tracks and t-tracks[chosen]["time"]<.8:subject=chosen
                    elif visible:subject=max(visible,key=lambda k:tracks[k]["area"]*(1.8 if k==fallback_subject else 1))
                if subject is not None:
                    tr=tracks[subject];cw=min(w,h*ratio);ch=min(h,w/ratio)
                    if len(visible)==1 and evidence:face_heights.append(tr["box"][3]-tr["box"][1])
                    gx=max(0,min(1,(tr["cx"]*w-cw*.5)/max(1,w-cw))) if w>cw+1 else .5
                    gy=max(0,min(1,(tr["cy"]*h-ch*.38)/max(1,h-ch))) if h>ch+1 else .5
                    if not points or shot or (evidence or fused) and old!=chosen or lost>4:prev_x,prev_y=gx,gy
                    else:
                        if abs(gx-prev_x)>.025:prev_x=.58*prev_x+.42*gx
                        if abs(gy-prev_y)>.025:prev_y=.58*prev_y+.42*gy
                    fallback_subject=subject;lost=0
                else:
                    lost+=1
                    if lost>5:prev_x=.9*prev_x+.05;prev_y=.9*prev_y+.05
                points.append(dict(time=round(t,3),x=round(prev_x,4),y=round(prev_y,4)));n+=1
                if i%max(1,count//25)==0:update(round(4+90*(i+1)/count),"Face landmark, lip geometry & speech")
                for _ in range(stride-1):
                    if not cap.grab():break
    finally:cap.release()
    if points and points[-1]["time"]<end:points.append({**points[-1],"time":round(end,3)})
    return dict(keyframes=compress_points(points),samples=n,detections=detections,multi_face_samples=multi,
        shot_changes=shots,speech_samples=speech_samples,landmark_frames=landmark_frames,haar_fallback_frames=haar_frames,
        active_speaker_samples=active,speaker_switches=switches,switch_times=switch_times[:160],speaker_segments=segments[:220],
        fallback_samples=fallback,speech_method=speech_method,vision_method="mediapipe-landmark",
        median_face_height=float(np.median(face_heights)) if face_heights else None,**fusion.summary(),
        method="landmark-speaker" if active else ("face-continuity" if detections else "center"),
        note="Estimasi geometri mulut + speech; Haar hanya kontinuitas pada frame tanpa landmark. Bukan identifikasi pembicara.")


def smart_speaker_keyframes(path,start,end,aspect,update,cues=(),cache=None,mode="speaker"):
    if mode=="speaker":
        try:return landmark_keyframes(path,start,end,aspect,update,cues,cache)
        except Exception: update(2,"Landmark gagal, menjalankan mouth motion ringan")
    result=active_speaker_keyframes(path,start,end,aspect,update,cues)
    result.update(vision_method="haar-mouth-motion",landmark_frames=0,haar_fallback_frames=0,landmark_fallback=mode=="speaker")
    if mode=="speaker":result["note"]="Landmark tidak tersedia; fallback Haar + mouth motion."
    return result
