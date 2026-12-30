"""Local multilingual semantic features + explainable editorial selection.

The ONNX ranker computes embeddings, not a prediction of virality. Every
candidate and title is grounded in source cues. Model weights are optional.
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import importlib.util
import os
import platform
import re

from .automation import HOOK, MONEY, METRIC, normalize_numbers, phrase

MODEL_REPO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MODEL_REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
OPEN_CONTEXT = re.compile(r"^(?:dan|jadi|itu|ini|terus|nah|tapi|karena|yang|dia|mereka|then|and|but|because|it|that|so)\b", re.I)
DEAD_END = re.compile(r"(?:\b(dan|atau|karena|tapi|jadi|yang|sebab|and|or|because|but|which|then)|[,;:…])\s*$",re.I)
RESOLUTION = re.compile(r"\b(artinya|intinya|kesimpulannya|hasilnya|makanya|sehingga|itulah|alasannya|pelajarannya|solusinya|contohnya|jadi|therefore|result|the reason|that's why|in short)\b",re.I)
INTRO = re.compile(r"\b(salam|subscribe|like dan|jangan lupa subscribe|selamat datang|welcome back|terima kasih sudah menonton)\b", re.I)
STOP = set("yang dan di ke dari itu ini untuk dengan pada adalah saya kamu kita mereka jadi ya nah gitu tuh ini itu ada the a an to of and in is it that you i we they of for as but".split())


def words(text):
    return [x for x in re.findall(r"[^\W\d_]+",text.lower(),re.UNICODE) if x not in STOP and len(x)>2]


def embedding_supported():
    return all(importlib.util.find_spec(n) is not None for n in ('numpy','onnxruntime','tokenizers','huggingface_hub'))


def model_filename():
    return "model_qint8_arm64.onnx" if platform.machine().lower() in ('arm64','aarch64') else "model_quint8_avx2.onnx"


@lru_cache(maxsize=2)
def _load_embedding(cache: str, override: str):
    if not embedding_supported():
        raise RuntimeError("Dependensi embedding belum terpasang.")
    # Only weights/tokenizer download; excerpts never leave the process.
    from huggingface_hub import snapshot_download
    from tokenizers import Tokenizer
    import onnxruntime as ort
    from .privacy import disable_onnx_telemetry
    disable_onnx_telemetry()
    filename=model_filename()
    if override:
        folder=Path(override).expanduser()
    else:
        folder=Path(snapshot_download(MODEL_REPO, revision=MODEL_REVISION, cache_dir=cache,
                                     allow_patterns=['tokenizer.json','onnx/'+filename],max_workers=2))
    tokenizer=Tokenizer.from_file(str(folder/'tokenizer.json'))
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding(pad_id=1,pad_token='<pad>')
    model=folder/'onnx'/filename
    if not model.exists(): model=folder/filename
    options=ort.SessionOptions()
    options.intra_op_num_threads=min(4,os.cpu_count() or 2)
    options.inter_op_num_threads=1
    session=ort.InferenceSession(str(model),sess_options=options,providers=['CPUExecutionProvider'])
    return tokenizer,session


def embed_texts(texts, cache_dir):
    """Mean-pool last hidden state (attention mask), then L2-normalize."""
    import numpy as np
    tok,session=_load_embedding(str(cache_dir),os.getenv('KLIPIN_SEMANTIC_MODEL_DIR','').strip())
    result=[]
    input_names={i.name for i in session.get_inputs()}
    for i in range(0,len(texts),8):
        encoded=tok.encode_batch(texts[i:i+8])
        ids=np.array([x.ids for x in encoded],dtype=np.int64)
        mask=np.array([x.attention_mask for x in encoded],dtype=np.int64)
        args={'input_ids':ids,'attention_mask':mask,'token_type_ids':np.array([x.type_ids for x in encoded],dtype=np.int64)}
        out=session.run(None,{k:v for k,v in args.items() if k in input_names})[0]
        if out.ndim==3:
            pooled=(out*mask[...,None]).sum(1)/np.maximum(mask.sum(1,keepdims=True),1)
        elif out.ndim==2: pooled=out
        else: raise RuntimeError("Output model embedding tidak didukung.")
        result.append(pooled/np.maximum(np.linalg.norm(pooled,axis=1,keepdims=True),1e-12))
    return np.concatenate(result,axis=0)


def _candidate_pool(cues,duration,target,limit):
    c=[q for q in sorted(cues,key=lambda z:z['start']) if q['text'].strip() and 0<=q['start']<q['end']<=duration+.08]
    all_candidates=[]
    for i,item in enumerate(c):
        a=item['start']; chunk=[]; spoken=0.; alternatives=[]
        previous=c[i-1] if i else None
        start_context=not previous or a-previous['end']>=.45 or bool(re.search(r'[.!?]$',previous['text'].strip()))
        for j in range(i,min(len(c),i+90)):
            q=c[j]; b=min(duration,q['end'])
            if chunk and (b-a>min(180,target*1.28) or q['start']-c[j-1]['end']>4): break
            if b-a>180: break
            chunk.append(q['text'].strip()); spoken+=min(b-q['start'],max(0,b-max(q['start'],c[j-1]['end'] if j>i else a)))
            if b-a<min(duration,max(3,target*.45)): continue
            closed=bool(re.search(r'[.!?]$',chunk[-1])) and not DEAD_END.search(chunk[-1].rstrip('.!?'))
            if not (closed or b-a>=target*.84 or j==len(c)-1): continue
            # Keep a few candidate endings per start, not only the first acceptable cut.
            opening=chunk[0]; ending=chunk[-1]; txt=' '.join(chunk)
            tokens=words(txt); terms=set(tokens)
            numeric=bool(re.search(MONEY+'|'+METRIC,normalize_numbers(txt),re.I))
            hook=max(0.,min(1.,.36+.37*bool(HOOK.search(opening))+.12*numeric+.12*(len(words(opening))>=4)-.22*bool(OPEN_CONTEXT.search(opening))-.30*bool(INTRO.search(opening))))
            context=max(0.,min(1.,.45+.28*start_context+.15*(len(terms)>=8)-.26*bool(OPEN_CONTEXT.search(opening))-.15*bool(INTRO.search(opening))))
            closure=max(0.,min(1.,.22+.42*closed+.23*bool(RESOLUTION.search(ending))-.30*bool(DEAD_END.search(ending.rstrip('.!?')))))
            density=max(0.,min(1.,.30+.34*min(1,len(terms)/max(6,(b-a)*1.0))+.2*numeric+.14*('?' in opening and len(chunk)>1)-.20*bool(INTRO.search(txt))))
            fit=max(0.,1-abs(b-a-target)/max(target,1))
            coverage=max(0.,min(1.,spoken/max(.1,b-a)))
            answered='?' in opening and len(chunk)>1 and closed and not chunk[-1].endswith('?')
            # Prefer an answered question and complete statements; penalize a dangling ending.
            base=.21*hook+.22*context+.24*closure+.15*density+.10*fit+.08*coverage
            base=max(0.,min(1.,base+.06*answered-.06*bool(DEAD_END.search(ending.rstrip('.!?')))))
            why=[]
            if HOOK.search(opening): why.append('pembuka menarik')
            if answered: why.append('struktur tanya-jawab')
            if numeric: why.append('detail angka')
            if start_context and not OPEN_CONTEXT.search(opening): why.append('awal mandiri')
            if closed: why.append('akhir kalimat utuh')
            if RESOLUTION.search(ending): why.append('penjelasan/kesimpulan')
            if not why: why.append('kandidat berbatas cue')
            # literal excerpt, no generated title or semantic fact
            cand=dict(id=f'edit-{i+1}-{j+1}',start=round(a,3),end=round(b,3),title=phrase(opening,68),text=txt[:6000],reason=' · '.join(why),
                      method='editorial',editorial=dict(hook=round(hook*100),context=round(context*100),closure=round(closure*100),density=round(density*100),coverage=round(coverage*100),duration_fit=round(fit*100),answer=100 if answered else 0),
                      _base=base,_first=' '.join(chunk[:2])[:700],_last=' '.join(chunk[-2:])[:700],_terms=terms)
            alternatives.append(cand)
        if alternatives:
            all_candidates.extend(sorted(alternatives,key=lambda v:-v['_base'])[:2])
    if not all_candidates: return []
    # Local preselection retains time coverage on long sources, not simply earliest windows.
    buckets={}
    bucket_width=max(target*1.5,duration/24)
    for item in all_candidates:
        k=int(item['start']/bucket_width)
        buckets.setdefault(k,[]).append(item)
    pool=[]
    for group in buckets.values():
        ordered=sorted(group,key=lambda v:-v['_base'])
        quota=max(6,min(12,limit*3))
        distinct=[]; starts=set()
        for item in ordered:
            if item['start'] not in starts:
                distinct.append(item);starts.add(item['start'])
            if len(distinct)>=quota:break
        pool.extend(distinct)
        if len(distinct)<quota:pool.extend([v for v in ordered if v not in distinct][:quota-len(distinct)])
    # Guarantee best candidate per occupied time bucket before ranking the
    # remainder; the previous global truncation could erase late topics.
    ceiling=min(96,max(24,limit*12))
    ordered=sorted(pool,key=lambda v:(-v['_base'],v['start'],v['id']))
    first=[]; seen=set()
    for item in ordered:
        k=int(item['start']/bucket_width)
        if k not in seen:
            first.append(item);seen.add(k)
    ids={v['id'] for v in first}
    return (first+[v for v in ordered if v['id'] not in ids])[:ceiling]


def rank_editorial(cues,duration,target,limit,mode,cache_dir,progress=lambda *args:None,focus=""):
    """Build alternatives, semantic coherence, then diversity-aware non-overlap."""
    pool=_candidate_pool(cues,duration,target,limit)
    if not pool: return [],'editorial',[]
    warnings=[]; vectors=None; method='editorial'; focus=focus.strip()[:180]; focus_terms=set(words(focus))
    if mode=='smart':
        try:
            progress('Memuat model konteks multilingual lokal (unduhan pertama ~128 MB)')
            # Three views of each candidate: full context, opening, ending.
            texts=[s for item in pool for s in (item['text'],item['_first'],item['_last'])]
            enc=embed_texts(texts+([focus] if focus else []),cache_dir)
            if enc.shape[0]!=len(texts)+(1 if focus else 0): raise RuntimeError('Jumlah embedding berbeda.')
            vectors=enc[:len(texts):3]
            for i,item in enumerate(pool):
                full,first,last=enc[i*3:i*3+3]
                # Cosine is semantic consistency, not an editorial or virality prediction.
                coherence=float(max(0,min(1,((full@first+full@last+first@last)/3+1)/2)))
                item['_base']=.80*item['_base']+.20*coherence
                item['editorial']['coherence']=round(coherence*100)
                item['reason']+=' · konsistensi topik'
                item['method']='embedding'
                if focus:
                    relevance=max(0,min(1,float((full@enc[-1]+1)/2)))
                    item['_base']=.7*item['_base']+.3*relevance
                    item['editorial']['focus']=round(relevance*100)
                    item['reason']+=' · relevansi topik prioritas'
            method='embedding'
        except Exception:
            warnings.append('Model konteks multilingual tidak tersedia; menggunakan seleksi editorial berbasis teks. Tidak ada embedding pada hasil ini.')
    if focus and method!='embedding':
        for item in pool:
            relevance=len(item['_terms']&focus_terms)/max(1,len(focus_terms))
            item['_base']=.7*item['_base']+.3*relevance
            item['editorial']['focus']=round(relevance*100)
            item['reason']+=' · kecocokan kata topik'
    from .advanced import similarity as excerpt_similarity
    selected=[]; remaining=list(range(len(pool)))
    # Select based on editorial score and penalize repeated topic, never overlap.
    while remaining and len(selected)<limit:
        choices=[]
        for i in remaining:
            item=pool[i]
            if any(max(item['start'],pool[j]['start'])<min(item['end'],pool[j]['end']) for j in selected):continue
            if any(excerpt_similarity(item['text'],pool[j]['text'])>=.82 for j in selected):continue
            similarity=0.
            for j in selected:
                terms=item['_terms']; other=pool[j]['_terms']
                lexical=len(terms&other)/max(1,len(terms|other))
                semantic=float(vectors[i]@vectors[j]) if vectors is not None else 0.
                similarity=max(similarity,lexical,max(0,semantic-.65)/.35)
            score=item['_base']-.18*min(1,similarity)
            choices.append((score,-item['start'],i,similarity))
        if not choices:break
        score,_,i,similarity=max(choices); selected.append(i); remaining.remove(i)
        pool[i]['editorial']['diversity']=round(100*(1-min(1,similarity)))
        pool[i]['score']=round(100*max(0,min(1,score)))
        if similarity>.72: pool[i]['reason']+=' · topik mirip pilihan lain'
    result=[]
    for i in selected:
        item=pool[i]
        result.append({k:v for k,v in item.items() if not k.startswith('_')})
    return result,method,warnings


def director_candidates(cues, duration, target, limit, focus=""):
    """Bounded alternatives for external editorial selection; no model download.

    Preserve representation across source time buckets, then fill by local
    editorial priority. The director may only select existing cue-bound IDs.
    """
    pool = _candidate_pool(cues, duration, target, max(limit, 4))
    if not pool:
        return []
    focus_terms = set(words(focus))
    if focus_terms:
        for item in pool:
            relevance = len(item['_terms'] & focus_terms) / len(focus_terms)
            item['_base'] = .7 * item['_base'] + .3 * relevance
            item['editorial']['focus'] = round(relevance * 100)
    ordered = sorted(pool, key=lambda c: (-c['_base'], c['start'], c['id']))
    chosen = []
    buckets = set()
    # Top candidate from each of up to twelve time bins before filling.
    width = max(target, duration / 12)
    for item in ordered:
        bucket = int(item['start'] / width)
        if bucket not in buckets and len(chosen) < 12:
            chosen.append(item)
            buckets.add(bucket)
    ids = {c['id'] for c in chosen}
    chosen.extend(c for c in ordered if c['id'] not in ids)
    return [{k:v for k,v in c.items() if not k.startswith('_')} for c in chosen[:24]]
