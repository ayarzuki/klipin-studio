"""Grounded editorial plan and local quality diagnostics, shared by auto modes."""
from __future__ import annotations
from collections import Counter
import re
from .automation import plan_motion, phrase
from .editorial import words, DEAD_END, OPEN_CONTEXT

def similarity(a, b):
    """Lexical near-duplicate detection; not a semantic probability."""
    x, y = words(a), words(b)
    if not x or not y:
        return 0.
    if x == y:
        return 1.
    tx, ty = Counter(x), Counter(y)
    lexical = sum((tx & ty).values()) / max(len(x), len(y))
    ax, ay = set(zip(x, x[1:])), set(zip(y, y[1:]))
    bigram = len(ax & ay) / max(1, len(ax | ay))
    return .65 * lexical + .35 * bigram

def grounded_cues(cues, start, end):
    """Full cues or fully contained timed words; never infer words at a cut."""
    result = []
    for c in sorted(cues, key=lambda c: (c["start"], c["end"])):
        if c["start"] >= end or c["end"] <= start or not c["text"].strip():
            continue
        if start <= c["start"] and c["end"] <= end:
            result.append(c)
        else:
            ws = [w for w in c.get("words", []) if start <= w["start"] < w["end"] <= end
                  and w.get("word","").strip()]
            if ws:
                result.append({**c,"start":ws[0]["start"],"end":max(w["end"] for w in ws),
                               "text":" ".join(w["word"].strip() for w in ws),"words":ws})
    return result

def motion_options(cues, start, end):
    """Conservative locally generated candidates; preserve video time and evidence.

    Old plan_motion is retained for manual/legacy callers. Advanced options
    never carry an amount from outside the clip, dedupe, avoid dense cutaways,
    and keep literal quotes instead of rewriting spoken numbers.
    """
    scoped = grounded_cues(cues,start,end)
    cards = plan_motion(scoped,start,end)
    options=[]
    seen=set(); used=0.
    max_coverage = min(12., (end-start)*.36)
    priority={"comparison":6,"percentage":5,"steps":4,"metric":3,"concept":2,"quote":1}
    for card in sorted(cards,key=lambda c:(-priority[c["kind"]],c["start"])):
        evidence = [q for q in scoped if q["start"] < card["end"] and q["end"] > card["start"]]
        if not evidence:
            continue
        if card["kind"]=="quote":
            card["value"]=phrase(evidence[0]["text"],70)
        # A chart with negation, range, approximation or hypothesis is not a
        # measured fact. Keep a literal quote rather than a numeric visual.
        if card["kind"] in {"percentage","comparison","steps","metric"}:
            context=" ".join(q["text"] for q in scoped if q["start"]<card["end"] and q["end"]>=card["start"]-6)
            if re.search(r"\b(?:bukan|tidak|jangan|belum|mungkin|sekitar|kisaran|andaikan|jika|misalnya|contoh|minus|negatif|not|never|about|roughly|if|between|maybe|negative)\b|[-−]\s*\d",context,re.I):
                card={"kind":"quote","label":"KUTIPAN TRANSKRIP","value":phrase(evidence[0]["text"],70),
                      "start":card["start"],"end":card["end"]}
        key=(card["kind"],card["value"].casefold(),card.get("secondary","").casefold())
        card["end"]=round(min(card["end"],card["start"]+max(0,max_coverage-used)),3)
        duration=card["end"]-card["start"]
        if key in seen or duration<.85 or used+duration>max_coverage+.001:
            continue
        seen.add(key);used+=duration
        options.append({**card,"evidence_start":evidence[0]["start"],"evidence_end":max(q["end"] for q in evidence)})
        if len(options)>=4:break
    options.sort(key=lambda c:c["start"])
    return [{**c,"id":f"motion-{i+1}"} for i,c in enumerate(options)]

def choose_motion(options, selected_ids=None):
    if selected_ids is not None:
        options=[c for c in options if c["id"] in selected_ids]
    return [{k:v for k,v in c.items() if k not in {"id","evidence_start","evidence_end"}} for c in options]

def distinct_candidates(candidates, limit):
    """Second-pass dedupe including Hermes output. Keep priority order."""
    result=[]
    for c in candidates:
        if any(max(c["start"],p["start"])<min(c["end"],p["end"]) or
               similarity(c.get("text",""),p.get("text",""))>=.82 for p in result):
            continue
        result.append(c)
        if len(result)>=limit:break
    return result

def _covered(cues, start, end):
    spans=sorted((max(start,c["start"]),min(end,c["end"])) for c in cues
                 if c["text"].strip() and c["start"]<end and c["end"]>start)
    length=0.;cursor=start
    for a,b in spans:
        length+=max(0.,b-max(a,cursor));cursor=max(cursor,b)
    return min(1.,length/max(.001,end-start))

def review(c, cues, track, scene, motion_enabled=True, tracking_enabled=True):
    start,end=c["start"],c["end"]
    scoped=grounded_cues(cues,start,end)
    coverage=_covered(cues,start,end)
    issues=[]
    if not scoped:
        issues.append("no_grounded_transcript")
    elif coverage<.45:
        issues.append("low_caption_coverage")
    if scoped and OPEN_CONTEXT.search(scoped[0]["text"].strip()):
        issues.append("dependent_opening")
    if scoped and (DEAD_END.search(scoped[-1]["text"].strip().rstrip(".!?")) or not re.search(r"[.!?]$",scoped[-1]["text"].strip())):
        issues.append("review_ending")
    if tracking_enabled and not track.get("detections"):
        issues.append("no_face_evidence")
    if tracking_enabled and track.get("multi_face_samples",0) and not track.get("active_speaker_samples",0):
        issues.append("ambiguous_speaker")
    if motion_enabled and not scene:
        issues.append("no_safe_motion")
    return {"status":"review" if issues else "ready_for_review","flags":issues,
            "caption_coverage":round(coverage,3),"motion_coverage":round(sum(x["end"]-x["start"] for x in scene)/max(.001,end-start),3),
            "description":phrase(" ".join(q["text"] for q in scoped),500) if scoped else "",
            "description_source":"transcript_excerpt" if scoped else "none"}

def safe_zoom(track):
    """One modest shot crop, only with stable, independently observed subject."""
    samples=track.get("samples",0)
    if (samples<10 or track.get("detections",0)<.85*samples or track.get("multi_face_samples",0)
        or track.get("shot_changes",0) or track.get("speaker_switches",0)
        or track.get("active_speaker_samples",0)<.55*samples):
        return 1.
    face_fraction=track.get("median_face_height")
    # Small, reliably visible face: mild emphasis, not dynamic enlargement.
    return 1.12 if isinstance(face_fraction,(int,float)) and .09<=face_fraction<=.28 else 1.
