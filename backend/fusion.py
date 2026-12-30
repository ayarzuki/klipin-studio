"""Conservative, within-shot association of audio diarization and anonymous faces.

Audio labels are never identities. Only independently dominant mouth evidence
learns a correspondence; weak but visible motion can then resolve ambiguity.
"""
from collections import defaultdict
import re
import math
from bisect import bisect_right

LABEL=re.compile(r"speaker_[0-9]{1,4}\Z")

class SpeakerFusion:
    def __init__(self,cues,start,end,threshold):
        self.threshold=threshold
        spans=[]
        for cue in cues:
            if cue["end"]<=start or cue["start"]>=end:continue
            words=[w for w in cue.get("words",[]) if LABEL.fullmatch(str(w.get("speaker") or ""))]
            for w in words or [cue]:
                label=w.get("speaker")
                a,b=max(start,w["start"]),min(end,w["end"])
                if LABEL.fullmatch(str(label or "")) and a<b:
                    spans.append((a,b,label))
        # Merge same-speaker intervals only when they overlap/touch (not across silence).
        merged=[]
        for label in sorted({x[2] for x in spans}):
            for a,b,_ in sorted(x for x in spans if x[2]==label):
                if merged and merged[-1][2]==label and a<=merged[-1][1]+.001:
                    merged[-1]=(merged[-1][0],max(b,merged[-1][1]),label)
                else:merged.append((a,b,label))
        self.spans=sorted(merged)
        self.starts=[s[0] for s in self.spans]
        self.votes=defaultdict(dict)
        self.sample_count=0;self.associated=0;self.ambiguous=0;self.switches=0
        self.last_used=None;self.pending=None;self.pending_count=0
        self.mappings=[]
    def reset(self):
        self.votes.clear();self.last_used=None;self.pending=None;self.pending_count=0
    def label_at(self,t):
        labels={lab for a,b,lab in self.spans[:bisect_right(self.starts,t)] if a<=t<b}
        return next(iter(labels)) if len(labels)==1 else None
    def step(self,t,scores,visible,chosen,evidence,speech,pending=None,votes=0):
        """Return chosen, pending, votes, AV evidence, fused evidence.

        Separate fusion counter; any fused decision requires two-frame
        hysteresis, current speech, weak independent mouth activity, and a
        learned unambiguous mapping. Strong visual evidence always wins.
        """
        if not speech:
            self.pending=None;self.pending_count=0
            return chosen,None,0,False,False
        label=self.label_at(t)
        if not label:
            self.pending=None;self.pending_count=0
            return chosen,pending,votes,evidence,False
        self.sample_count+=1
        # Expire votes and keep only currently recent tracks; reset on cut.
        for lab in list(self.votes):
            self.votes[lab]={k:(n,last) for k,(n,last) in self.votes[lab].items() if t-last<=15.}
        if evidence and chosen in visible and scores.get(chosen,0)>=self.threshold:
            self.pending=None;self.pending_count=0
            n,_=self.votes[label].get(chosen,(0,t))
            self.votes[label][chosen]=(min(20,n+1),t)
            return chosen,pending,votes,True,False
        order=sorted(self.votes[label].items(),key=lambda p:-p[1][0])
        if not order:
            self.pending=None;self.pending_count=0
            return chosen,pending,votes,evidence,False
        k,(n,last)=order[0];rival=order[1][1][0] if len(order)>1 else 0
        # Conflicting label-to-face association is not used.
        conflict=any(lab!=label and other.get(k,(0,0))[0]>=3 and other[k][0]*2>=n
                     for lab,other in self.votes.items() if k in other)
        best=max(scores.values(),default=0.)
        if (n<3 or n<2*rival+1 or conflict or k not in visible or scores.get(k,0)<self.threshold*.50
            or best>max(self.threshold,scores.get(k,0)*1.8)):
            self.pending=None;self.pending_count=0
            self.ambiguous+=1
            return chosen,pending,votes,evidence,False
        if chosen!=k:
            self.pending_count=self.pending_count+1 if self.pending==k else 1;self.pending=k
            if self.pending_count<2:return chosen,pending,votes,False,False
        self.pending=None;self.pending_count=0
        self.associated+=1
        if self.last_used is not None and self.last_used!=k:self.switches+=1
        if self.last_used!=k:
            self.mappings.append({"audio_label":label,"visual_track":k,"time":round(t,3),"evidence_samples":n})
        self.last_used=k
        return k,None,0,False,True
    def summary(self):
        return {"diarization_samples":self.sample_count,"fusion_samples":self.associated,
                "fusion_ambiguous_samples":self.ambiguous,"fusion_switches":self.switches,
                "fusion_associations":self.mappings[:60],
                "fusion_method":"within-shot-supported" if self.associated else "not_used"}
