"""Deterministic editorial planning; no invented speech, scores, or visual data."""
from __future__ import annotations
from array import array
import math
import re
import subprocess
from .jobs import capture
import sys

NUMBER = r'\d[\d.,]*'
MONEY = rf'(?:Rp\.?\s*{NUMBER}(?:\s*(?:ribu|juta|miliar|triliun))?|{NUMBER}\s*(?:ribu|juta|miliar|triliun)(?:\s+rupiah)?)' 
METRIC = rf'{NUMBER}\s*(?:%|persen|kali|[x×](?!\w)|detik|menit|jam|langkah|tips|ide|klip)'
HOOK = re.compile(r'\?|\b(kenapa|mengapa|bagaimana|ternyata|rahasia|kesalahan|penting|coba|why|how|because|imagine)\b', re.I)


def phrase(text, n=70):
    text = ' '.join(text.split())
    if len(text) <= n: return text
    return text[:n-1].rsplit(' ',1)[0] + '…' if ' ' in text[:n-1] else text[:n-1]+'…'


def transcript_candidates(cues, duration, target, limit):
    """Choose coherent, non-overlapping windows bounded by real caption cues."""
    cues = sorted([c for c in cues if c['text'].strip() and 0 <= c['start'] < c['end'] <= duration+.05], key=lambda c:c['start'])
    candidates=[]
    for i, cue in enumerate(cues):
        a=cue['start']; last=None; chunk=[]
        for c in cues[i:]:
            if c['end']-a > min(180,target*1.24) and last: break
            if c['end']-a > 180: break
            if last and c['start']-last['end']>4: break
            last=c; chunk.append(c['text'])
            if c['end']-a>=target*.70 and re.search(r'[.!?]$',c['text'].strip()): break
            if c['end']-a>=target: break
        if not last: continue
        b=min(duration,last['end'])
        if b-a<min(duration, max(3,target*.25)): continue
        txt=' '.join(chunk)
        numerics=bool(re.search(MONEY+'|'+METRIC,normalize_numbers(txt),re.I))
        score=4*bool(HOOK.search(cue['text']))+2*numerics+2*bool(re.search(r'[.!?]$',last['text'].strip()))
        score+=4*min(1,(b-a)/target)-abs(b-a-target)/target
        candidates.append(dict(id=f'auto-{i+1}',start=round(a,3),end=round(b,3),title=phrase(cue['text'],65),text=txt[:6000],method='transcript',reason='Batas cue transkrip'+(' · hook pertanyaan/pembuka' if HOOK.search(cue['text']) else '')+(' · angka/poin konkret' if numerics else ''), _rank=score))
    # Select from a bounded pool; a local semantic model may rerank it afterwards.
    chosen=[]
    for c in sorted(candidates,key=lambda c:(-c['_rank'],c['start'])):
        if any(max(c['start'],p['start']) < min(c['end'],p['end'])-.015 for p in chosen): continue
        c.pop('_rank'); chosen.append(c)
        if len(chosen)>=limit: break
    return chosen


def signal_candidates(path,duration,target,limit,has_audio):
    """Fallback: actual RMS signal (not speech recognition), or evenly spaced cuts."""
    levels=[]
    if has_audio:
        try:
            raw=capture(['ffmpeg','-v','error','-nostdin','-protocol_whitelist','file,pipe','-i',str(path),'-map','0:a:0','-vn','-ac','1','-ar','4000','-f','s16le','pipe:1'],timeout=180)
            values=array('h'); values.frombytes(raw)
            if sys.byteorder!='little': values.byteswap()
            for i in range(0,len(values),1000):
                x=values[i:i+1000]
                levels.append(math.sqrt(sum(v*v for v in x)/max(1,len(x)))/32768)
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
            pass
    signal=bool(levels and max(levels)>.006)
    def quiet(t):
        return levels[min(len(levels)-1,max(0,round(t*4)))] if signal else 0
    starts=[]; a=0.
    while a<duration-.1:
        end=min(duration,a+target)
        if signal and end<duration-.1:
            options=[a+target*.8+i*.25 for i in range(int(target*.4/.25)+1)]
            options=[t for t in options if a+2<t<duration-.5]
            if options: end=min(options,key=lambda t:quiet(t)+.015*abs(t-(a+target))/target)
        if duration-end<min(2,target*.15): end=duration
        if end-a>180: end=a+180
        activity=sum(levels[round(a*4):round(end*4)])/max(1,round((end-a)*4)) if signal else 0
        starts.append((a,end,activity)); a=end
    chosen=sorted(starts,key=lambda s:-s[2])[:limit]
    method='audio-energy' if signal else 'interval'
    return [dict(id=f'auto-signal-{i+1}',start=round(a,3),end=round(b,3),title=f'Cuplikan {i+1}',text='',method=method,reason='Energi audio RMS dan batas jeda; bukan pemahaman isi' if signal else 'Pembagian waktu; tanpa transkrip atau sinyal audio aktif') for i,(a,b,_) in enumerate(sorted(chosen))]


SPOKEN = {'nol':0,'satu':1,'dua':2,'tiga':3,'empat':4,'lima':5,'enam':6,'tujuh':7,'delapan':8,'sembilan':9}
UNITS = r'persen|kali|ribu|juta|miliar|triliun|detik|menit|jam|langkah|tips|ide|klip'
NUM_WORDS = '|'.join(SPOKEN)+'|sepuluh|sebelas|seratus|seribu|ratus|puluh|belas|koma'

def parse_spoken(text):
    """Only normalize complete, recognizable number phrases; never the tail of one."""
    tokens=text.lower().split()
    def whole(ts):
        if ts==['seribu']: return 1000
        value=0
        if ts and ts[0]=='seratus': value=100; ts=ts[1:]
        elif len(ts)>=2 and ts[0] in SPOKEN and ts[1]=='ratus': value=100*SPOKEN[ts[0]]; ts=ts[2:]
        if not ts:return value
        if len(ts)==1:
            if ts[0] in SPOKEN:return value+SPOKEN[ts[0]]
            if ts[0] in ('sepuluh','sebelas'):return value+(10 if ts[0]=='sepuluh' else 11)
        if len(ts)==2 and ts[0] in SPOKEN and ts[1] in ('puluh','belas'):
            return value+(10*SPOKEN[ts[0]] if ts[1]=='puluh' else 10+SPOKEN[ts[0]])
        if len(ts)==3 and ts[0] in SPOKEN and ts[1]=='puluh' and ts[2] in SPOKEN:
            return value+10*SPOKEN[ts[0]]+SPOKEN[ts[2]]
        return None
    if 'koma' in tokens:
        i=tokens.index('koma'); n=whole(tokens[:i]); after=tokens[i+1:]
        if n is not None and after and all(x in SPOKEN for x in after):
            return str(n)+','+''.join(str(SPOKEN[x]) for x in after)
        return None
    n=whole(tokens)
    return str(n) if n is not None else None

CONCEPTS = [
    ('market',r'\b(?:harga[- ]saham\w*|pasar saham|stock market|market cap|saham)\b'),
    ('document',r'\b(?:laporan(?: keuangan)?|public company|perusahaan publik|revenue|pendapatan|laba|report)\b'),
    ('risk',r'\b(?:senti(?:men|ment) negatif\w*|risiko|risk|kerugian|rugi|loss|volatilitas)\b'),
    ('insight',r'\b(?:peluang|opportunity|strategi|strategy|kesimpulan|ide penting)\b'),
]
def normalize_numbers(text):
    pattern=r'\b((?:'+NUM_WORDS+r')(?:\s+(?:'+NUM_WORDS+r'))*)\s+(?=('+UNITS+r')\b)'
    return re.sub(pattern,lambda m:(parse_spoken(m[1])+' ') if parse_spoken(m[1]) is not None else m[0],text,flags=re.I)



def plan_motion(cues,start,end):
    """Use literal values/quotes from source; no extrapolated financial claims."""
    possible_cards=[]; previous_amount=None
    for c in sorted(cues,key=lambda c:c['start']):
        a=max(start,c['start'])+.08; b=min(end,c['end'],a+3.4)
        if b-a<.85: continue
        t=normalize_numbers(c['text']); amounts=re.findall(MONEY,t,re.I); metrics=re.findall(METRIC,t,re.I)
        card=None
        if len(amounts)>=2 and amounts[0]!=amounts[1]:
            card=dict(kind='comparison',label='DUA ANGKA DALAM CERITA',value=amounts[0],secondary=amounts[1])
        elif amounts and previous_amount and previous_amount[0] != amounts[0] and c['start']-previous_amount[1]<6 and re.search(r'\b(ke|menjadi|dari|naik|turun|jadi|versus|dibanding|to|from)\b',t,re.I):
            card=dict(kind='comparison',label='DUA ANGKA DALAM CERITA',value=previous_amount[0],secondary=amounts[0])
        elif metrics:
            v=metrics[0]
            p=re.match(r'(\d+(?:[.,]\d+)?)\s*(?:%|persen)',v,re.I)
            if p and not re.search(r'[.,]\d{3}$',p[1]):
                ratio=float(p[1].replace(',','.'))/100
                card=dict(kind='percentage' if 0<=ratio<=1 else 'metric',label='PERSENTASE',value=v,metric=max(0,min(1,ratio)))
            elif re.fullmatch(r'\d+\s*(?:langkah|tips|ide)',v,re.I):
                n=int(re.match(r'\d+',v)[0])
                card=dict(kind='steps' if 1<=n<=10 else 'metric',label='POIN UTAMA',value=v,metric=min(10,n)/10)
            else: card=dict(kind='metric',label='ANGKA DALAM CERITA',value=v)
        elif amounts: card=dict(kind='metric',label='ANGKA DALAM CERITA',value=amounts[0])
        elif any(re.search(pattern,t,re.I) for _,pattern in CONCEPTS):
            motif,match=next((motif,re.search(pattern,t,re.I)) for motif,pattern in CONCEPTS if re.search(pattern,t,re.I))
            card=dict(kind='concept',label='ILUSTRASI TOPIK',value=match[0],motif=motif)
        elif HOOK.search(t) or re.search(r'\b(ingat|intinya|kesimpulan|pelajaran|penting|kunci)\b',t,re.I):
            card=dict(kind='quote',label='KUTIPAN',value=phrase(t,70))
        if amounts: previous_amount=(amounts[-1],c['end'])
        if card:
            card.update(start=round(a,3),end=round(b,3)); possible_cards.append(card)
    # Prefer concrete numbers/topic cutaways to weaker generic quotes. Enforce spacing.
    order={'comparison':5,'percentage':4,'steps':4,'metric':3,'concept':2,'quote':1}
    cards=[]
    for card in sorted(possible_cards,key=lambda c:(-order[c['kind']],c['start'])):
        if any(card['start']<p['end']+.45 and p['start']<card['end']+.45 for p in cards): continue
        cards.append(card)
        if len(cards)>=12: break
    cards.sort(key=lambda c:c['start'])
    if not cards:
        # At most one literal excerpt on clips without a numeric, topic, or hook
        # trigger. No transcript means no semantic graphics.
        possible=[c for c in cues if min(c['end'],end)-max(c['start'],start)>=1.5 and len(c['text'].split())>=4]
        if possible:
            c=max(possible,key=lambda c:min(c['end'],end)-max(c['start'],start))
            a=max(start,c['start'])+.08;b=min(end,c['end'],a+3.2)
            cards.append(dict(start=round(a,3),end=round(b,3),kind='quote',label='KUTIPAN TRANSKRIP',value=phrase(c['text'],70)))
    return cards
