"""An evidence-first review of scripted support calls. All timestamps are seconds."""

import itertools
import re
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Turn:
    start: float
    end: float
    speaker: str
    text: str

    def __post_init__(self):
        if (
            not all(
                isinstance(t, (int, float)) and not isinstance(t, bool) and isfinite(t)
                for t in (self.start, self.end)
            )
            or not 0 <= self.start < self.end
        ):
            raise ValueError("Invalid segment times")
        if (
            self.speaker not in {"Agent", "Caller", "Unknown"}
            or not isinstance(self.text, str)
            or not self.text.strip()
        ):
            raise ValueError("Check speaker and transcript text")


@dataclass(frozen=True)
class Finding:
    criterion: str
    status: str
    evidence: tuple[int, ...] = ()


def redact(text):
    text = re.sub(r"\b[\w.+-]+@[\w.-]+\.\w+\b", "[email]", text)
    return re.sub(r"(?<!\w)\+?\d[\d() .-]{6,}\d(?!\w)", "[number]", text)


def review(turns):
    if not turns or any(a.start > b.start for a, b in itertools.pairwise(turns)):
        raise ValueError("Provide ordered turns for a single call")

    def detect(title, pattern):
        for i, t in enumerate(turns):
            if t.speaker == "Agent" and re.search(pattern, t.text, re.IGNORECASE):
                return Finding(title, "found", (i,))
        return Finding(title, "review")

    intro = detect(
        "Agent introduction",
        r"\b(hello|hi|good morning|good afternoon)\b.{0,36}\b(my name is|this is|i am|i'm)\s+\w+",
    )
    promise = detect(
        "Time-bound follow-up",
        r"\b(i|we)( will|'ll) (call|email|send|follow up|text)\b.{0,70}\b(by (?:mon|tues|wednes|thurs|fri|satur|sun)day|by (?:noon|midnight|end of day|\d{1,2}(?::\d{2})? ?[ap]m)|within \d+ (hours?|days?)|today|tomorrow)\b",
    )
    consent = Finding("Recording response", "review")
    for i, t in enumerate(turns):
        if t.speaker == "Caller" and re.search(
            r"\b(stop recording|do not record|don['’]t record)\b", t.text, re.IGNORECASE
        ):
            consent = Finding(consent.criterion, "declined", (i,))
            break
        if t.speaker != "Agent" or not re.search(
            r"\b(may|can|could) (we|i) record\b", t.text, re.IGNORECASE
        ):
            continue
        consent = Finding(consent.criterion, "review", (i,))
        if i + 1 >= len(turns):
            continue
        answer = turns[i + 1]
        if answer.speaker != "Caller" or not 0 <= answer.start - t.end <= 15:
            continue
        value = answer.text.strip().lower().replace("’", chr(39))
        status = "review"
        if re.match(r"^(no|nope)\b", value):
            status = "declined"
        elif re.fullmatch(
            r"(yes|sure|okay|i agree)(,? (that's fine|go ahead))?[.! ]*", value
        ):
            status = "accepted"
        consent = Finding(consent.criterion, status, (i, i + 1))
        if status == "declined":
            break
    return [intro, consent, promise]


def pcm(wav):
    """Decode short PCM recordings into a mono buffer at Whisper's sample rate."""
    import io
    import wave

    import numpy as np

    try:
        with wave.open(io.BytesIO(wav)) as f:
            channels, width, rate, length, *_ = f.getparams()
            if (
                width != 2
                or channels not in (1, 2)
                or not 8000 <= rate <= 96000
                or not 0 < length <= rate * 1800
            ):
                raise ValueError("Use a 16-bit PCM recording up to 30 minutes.")
            data = f.readframes(length)
    except (wave.Error, EOFError) as exc:
        raise ValueError("Invalid WAV") from exc
    if len(data) != length * channels * 2:
        raise ValueError("Truncated WAV")
    mono = (
        np.frombuffer(data, dtype="<i2")
        .astype("float32")
        .reshape(-1, channels)
        .mean(axis=1)
        / 32768.0
    )
    if rate == 16000:
        return mono
    return np.interp(
        np.arange(round(length * 16000 / rate)) * rate / 16000, np.arange(length), mono
    ).astype("float32")


def transcribe(wav, model):
    """A local model returns segments, never assumed speaker identities."""
    segments, _ = model.transcribe(pcm(wav), vad_filter=True)
    return [
        Turn(float(s.start), float(s.end), "Unknown", s.text.strip())
        for s in segments
        if s.text.strip()
    ]
