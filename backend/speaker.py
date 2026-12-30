"""Audio-visual active-speaker *estimate* with transparent fallback.

Silero VAD (when installed) gates normalized mouth motion across anonymous
within-shot face tracks. This is not biometric identification or diarization.
"""
from __future__ import annotations
from collections import deque
import math
from pathlib import Path
import subprocess
from .jobs import capture
from .fusion import SpeakerFusion


def speech_intervals(path,start,end,cues=()):
    import numpy as np
    try:
        raw=capture(['ffmpeg','-v','error','-nostdin','-ss',str(max(0,start)),'-protocol_whitelist','file,pipe','-i',str(path),'-t',str(end-start),'-map','0:a:0','-vn','-ac','1','-ar','16000','-f','f32le','pipe:1'],stderr=subprocess.DEVNULL,timeout=90)
        audio=np.frombuffer(raw,dtype='<f4').copy()
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
        return [],'none'
    if len(audio)<100 or float(np.max(np.abs(audio)))<.002:return [],'none'
    # ASR/VAD model included in faster-whisper; no additional model download.
    try:
        from .privacy import disable_onnx_telemetry
        disable_onnx_telemetry()
        from faster_whisper.vad import get_speech_timestamps, VadOptions
        spans=get_speech_timestamps(audio,VadOptions(min_speech_duration_ms=140,min_silence_duration_ms=260,speech_pad_ms=100))
        return [(start+s['start']/16000,start+s['end']/16000) for s in spans],'silero-vad'
    except Exception:
        # Actual source timed speech cues are still stronger than ungated audio.
        spans=[(max(start,q['start']),min(end,q['end'])) for q in cues if q['end']>start and q['start']<end]
        if spans:return spans,'subtitle-gate'
        # No VAD available: don't infer speech from music or noise. Keep face fallback.
        return [],'none'


def mouth_activity(previous,current):
    """Registration on upper face then relative lower-face changes."""
    import cv2
    import numpy as np
    if previous is None:return 0.
    # Small integer shift tracks box jitter by eyes/nose. Restrict template to upper face.
    template=previous[13:35,15:49]; search=current[9:39,11:53]
    if template.std()<3:return 0.
    result=cv2.matchTemplate(search,template,cv2.TM_CCOEFF_NORMED)
    _,quality,_,loc=cv2.minMaxLoc(result)
    if quality<.40:return 0.
    dx,dy=loc[0]-4,loc[1]-4
    aligned=cv2.warpAffine(current,np.float32([[1,0,-dx],[0,1,-dy]]),(64,64),borderMode=cv2.BORDER_REPLICATE)
    diff=cv2.absdiff(previous,aligned).astype('float32')/255
    upper=float(diff[14:36,17:47].mean()); lower=float(diff[36:56,19:45].mean())
    # Remove whole-face/camera movement to favor an independently moving mouth.
    return max(0.,lower-upper*1.12-.008)


def select_speaker(scores,previous,pending,pending_count,speech,min_evidence=.012):
    """Pure deterministic hysteresis. Return (selected, pending, votes, evidence)."""
    if not speech or not scores:return previous,None,0,False
    ranked=sorted(scores.items(),key=lambda x:-x[1])
    best,value=ranked[0]; rival=ranked[1][1] if len(ranked)>1 else 0.
    if value<min_evidence or (len(ranked)>1 and (value-rival<.006 or value<rival*1.45)):
        return previous,None,0,False
    if previous==best:return best,None,0,True
    votes=pending_count+1 if pending==best else 1
    if votes>=2:return best,None,0,True
    return previous,best,votes,False


def compress_points(points,maximum=60,tolerance=.009):
    """Error-based sample reduction preserves abrupt changes, endpoints and timing."""
    if len(points)<=maximum:return points
    keep={0,len(points)-1}
    def error(a,b):
        p,q=points[a],points[b]
        if b-a<=1:return (0,None)
        span=max(.001,q['time']-p['time']); best=(0,None)
        for k in range(a+1,b):
            r=points[k];f=(r['time']-p['time'])/span
            e=math.hypot(r['x']-(p['x']+(q['x']-p['x'])*f),r['y']-(p['y']+(q['y']-p['y'])*f))
            if e>best[0]:best=(e,k)
        return best
    while len(keep)<maximum:
        inds=sorted(keep); e,k=max((error(a,b) for a,b in zip(inds,inds[1:])),key=lambda v:v[0])
        if k is None or e<tolerance:break
        keep.add(k)
    return [points[i] for i in sorted(keep)]


def active_speaker_keyframes(path:Path,start,end,aspect,update,cues=()):
    import cv2
    import numpy as np
    cap=cv2.VideoCapture(str(path))
    if not cap.isOpened():raise RuntimeError('Video tidak dapat dibuka untuk speaker tracking.')
    face=cv2.CascadeClassifier(str(Path(cv2.data.haarcascades)/'haarcascade_frontalface_default.xml'))
    if face.empty():cap.release();raise RuntimeError('Face detector tidak tersedia.')
    update(2,'Mendeteksi interval ucapan dengan audio lokal')
    spans,speech_method=speech_intervals(path,start,end,cues)
    fusion=SpeakerFusion(cues,start,end,.012);face_heights=[]
    source_fps=cap.get(cv2.CAP_PROP_FPS) or 25.
    sample_fps=min(8.,720/max(.25,end-start)); stride=max(1,round(source_fps/sample_fps))
    count=max(1,math.ceil((end-start)*source_fps/stride))
    cap.set(cv2.CAP_PROP_POS_MSEC,max(0,start)*1000)
    ratio={'9:16':9/16,'1:1':1.,'16:9':16/9}[aspect]
    tracks={}; next_id=1; chosen=None; pending=None; votes=0; points=[]; segments=[]
    prior_thumb=None; prev_x=prev_y=.5; last_evidenced=None; fallback_subject=None
    detections=multi=shots=active_samples=switches=fallback_samples=speech_samples=0
    n=0; missed=0
    try:
        for i in range(count):
            ok,frame=cap.read()
            if not ok:break
            t=min(end,start+i*stride/source_fps)
            height,width=frame.shape[:2]; factor=min(1.,720/width)
            img=cv2.resize(frame,(max(1,round(width*factor)),max(1,round(height*factor))))
            gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
            thumb=cv2.resize(gray,(32,18)).astype('float32')
            shot=prior_thumb is not None and float(np.mean(abs(thumb-prior_thumb)))>48
            prior_thumb=thumb
            if shot:
                tracks.clear(); chosen=pending=fallback_subject=None;votes=0;shots+=1;last_evidenced=None;fusion.reset()
            boxes=face.detectMultiScale(cv2.equalizeHist(gray),scaleFactor=1.1,minNeighbors=5,minSize=(25,25))
            if len(boxes):detections+=1
            if len(boxes)>1:multi+=1
            visible=[]
            # Match boxes to tracks by position + size within this shot; no identity recognition.
            for x,y,w,h in sorted(boxes,key=lambda z:-z[2]*z[3])[:6]:
                cx=(x+w/2)/img.shape[1]; cy=(y+h/2)/img.shape[0]; area=w*h/(img.shape[0]*img.shape[1])
                choices=[(math.hypot(cx-v['cx'],cy-v['cy'])+.04*abs(math.log(max(1e-6,area/v['area']))),k) for k,v in tracks.items() if k not in visible and t-v['time']<.9]
                cost,tid=min(choices,default=(99,None))
                if cost>.19 or tid is None:
                    tid=next_id;next_id+=1; tracks[tid]={'patch':None,'history':deque(maxlen=5)}
                tr=tracks[tid]; patch=cv2.resize(gray[y:y+h,x:x+w],(64,64),interpolation=cv2.INTER_AREA)
                motion=mouth_activity(tr['patch'],patch)
                tr.update(cx=cx,cy=cy,area=area,patch=patch,time=t,face_height=h/img.shape[0])
                tr['history'].append(motion)
                visible.append(tid)
            tracks={k:v for k,v in tracks.items() if t-v['time']<1.2}
            speech=any(a-.10<=t<=b+.10 for a,b in spans)
            if speech:speech_samples+=1
            scores={k:.65*sum(tracks[k]['history'])/len(tracks[k]['history'])+.35*max(tracks[k]['history']) for k in visible if len(tracks[k]['history'])>=2}
            old=chosen
            if chosen not in tracks:chosen=None
            chosen,pending,votes,evidence=select_speaker(scores,chosen,pending,votes,speech)
            chosen,pending,votes,evidence,fused=fusion.step(t,scores,visible,chosen,evidence,speech,pending,votes)
            target=None
            if (evidence or fused) and chosen in visible:
                target=chosen;active_samples+=int(evidence)
                if last_evidenced is not None and last_evidenced!=chosen:switches+=1
                last_evidenced=chosen
                dt=stride/source_fps
                if segments and segments[-1]['speaker']==chosen and segments[-1].get('evidence')==('fusion' if fused else 'visual') and t-segments[-1]['end']<=.30:
                    segments[-1]['end']=round(min(end,t+dt),3);segments[-1]['samples']+=1
                else:
                    segments.append({'speaker':chosen,'start':round(t,3),'end':round(min(end,t+dt),3),'samples':1,'evidence':'fusion' if fused else 'visual'})
            elif chosen in tracks and t-tracks[chosen]['time']<.80:
                # Hold a recently occluded speaker before falling back to another face.
                target=chosen;fallback_samples+=1
            elif visible:
                # Preserve consistent subject on ambiguous motion/no speech.
                target=max(visible,key=lambda k:tracks[k]['area']*(1.8 if k==fallback_subject else 1))
                fallback_samples+=1
            else:fallback_samples+=1
            if target is not None:
                tr=tracks[target];cw=min(width,height*ratio);ch=min(height,width/ratio)
                if len(visible)==1 and evidence:face_heights.append(tr['face_height'])
                gx=max(0,min(1,(tr['cx']*width-cw*.5)/max(1,width-cw))) if width>cw+1 else .5
                gy=max(0,min(1,(tr['cy']*height-ch*.38)/max(1,height-ch))) if height>ch+1 else .5
                if not points or shot or ((evidence or fused) and old!=chosen) or missed>4:prev_x,prev_y=gx,gy
                else:prev_x,prev_y=.57*prev_x+.43*gx,.57*prev_y+.43*gy
                fallback_subject=target;missed=0
            else:
                missed+=1
                if missed>5: prev_x=.90*prev_x+.10*.5;prev_y=.90*prev_y+.10*.5
            points.append({'time':round(t,3),'x':round(prev_x,4),'y':round(prev_y,4)})
            n+=1
            if i%max(1,count//25)==0:update(round(4+90*(i+1)/count),'Menganalisis mouth motion + speech / framing')
            for _ in range(stride-1):
                if not cap.grab():break
        if points and points[-1]['time']<end:
            points.append({**points[-1],'time':round(end,3)})
        return {'keyframes':compress_points(points),'samples':n,'detections':detections,'multi_face_samples':multi,'shot_changes':shots,'speech_samples':speech_samples,
                'active_speaker_samples':active_samples,'speaker_switches':switches,'speaker_segments':segments[:160],
                'fallback_samples':fallback_samples,'speech_method':speech_method,
                'median_face_height':float(np.median(face_heights)) if face_heights else None,**fusion.summary(),
                'method':'av-speaker' if active_samples else ('face-continuity' if detections else 'center'),
                'note':'Estimasi pembicara aktif berdasarkan gerak mulut relatif dan interval ucapan. ID anonim lokal per shot; ketika ambigu, crop kontinuitas wajah.'}
    finally:cap.release()
