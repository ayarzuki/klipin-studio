"""Deterministic podcast edits. All planner times refer to the source."""
import re

from .advanced import grounded_cues, motion_options
from .automation import HOOK, phrase


def opening_duration(start, end):
    return min(2., (end - start) / 3)


def hook_title(cues, start, end):
    """Prefer a complete, concise question, retaining the speaker's actual words."""
    scoped = grounded_cues(cues, start, end)
    candidates = []
    for i, cue in enumerate(scoped):
        text = " ".join(cue["text"].split())
        # Join adjacent ASR fragments only within one utterance.
        for other in scoped[i+1:i+3]:
            if (re.search(r"[.!?]$", text) or other["start"] - cue["end"] > .55
                    or other.get("speaker") != cue.get("speaker")
                    or len(text) + len(other["text"]) >= 56):
                break
            text += " " + other["text"].strip()
            cue = other
        for sentence in re.split(r"(?<=[?!.])\s+", text):
            n = len(sentence.split())
            if not n:
                continue
            score = (4 * (3 <= n <= 9) + 2 * (sentence[0].isupper()) + 4 * sentence.endswith("?")
                     + 2 * bool(HOOK.search(sentence)) + 3 * (5 <= n <= 9) + bool(re.search(r"\d", sentence))
                     + bool(re.search(r"[.!?]$", sentence)) - 3 * (len(sentence) > 56)
                     - 3 * bool(re.match(r"^(coba|lihat|ingat|oke|baik)\b", sentence, re.I))
                     - 8 * bool(re.match(r"^(dan|atau|tapi|nah|jadi|yang)\b", sentence, re.I)))
            candidates.append((score, sentence))
    if not candidates:
        return ""
    return phrase(max(candidates, key=lambda item: item[0])[1], 56)


def podcast_options(settings, cues, start, end):
    if not settings.motionEnabled or settings.podcastPreset == "clean":
        return []
    options = motion_options(cues, start, end)
    hybrid = settings.podcastPreset == "hybrid"
    available = min(5., .15 * (end - start)) if hybrid else 12.
    floor = start + (opening_duration(start, end) if settings.openingEnabled else 0)
    result = []
    for card in options:
        if hybrid and card["kind"] not in {"comparison", "percentage", "metric"}:
            continue
        a = max(floor, card["start"])
        b = min(card["end"], a + available)
        if b - a < .85:
            continue
        result.append(dict(card, start=round(a, 3), end=round(b, 3)))
        available -= b - a
        if hybrid and len(result) == 2:
            break
    return result
