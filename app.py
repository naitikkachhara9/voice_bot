import json
from hashlib import sha256
from pathlib import Path

import streamlit as st

from audit import Turn, redact, review, transcribe

st.set_page_config(page_title="Call evidence", layout="wide")
st.title("Call evidence")
st.caption(
    "Review fictional support calls or a recording you have permission to process. Findings are cues for human review."
)
cases = json.loads(Path(__file__).with_name("calls.json").read_text())
choice = st.selectbox("Example", [*[c["title"] for c in cases], "My WAV recording"])
audio = None
if choice == "My WAV recording":
    upload = st.file_uploader("Upload a WAV recording", type=["wav"])
    if not upload:
        st.stop()
    audio = upload.getvalue()
    ident = sha256(audio).hexdigest()
    st.audio(audio, format="audio/wav")
    st.caption(
        "Optional local Whisper. First use may download model weights. Recordings stay on the Streamlit host. Assign speaker roles after transcription."
    )
    if st.button("Transcribe on this machine"):
        try:
            from faster_whisper import WhisperModel

            model = WhisperModel("tiny.en", device="cpu", compute_type="int8")
            st.session_state.transcribed = (ident, transcribe(audio, model))
        except ImportError:
            st.error("Install requirements-audio.txt to enable this option.")
        except (ValueError, RuntimeError, OSError):
            st.error("Could not load the model or read this WAV file.")
    saved = st.session_state.get("transcribed")
    if not saved or saved[0] != ident:
        st.stop()
    source = saved[1]
else:
    ident = choice
    source = [Turn(*x) for x in next(c["turns"] for c in cases if c["title"] == choice)]
if not source:
    st.warning("No speech detected.")
    st.stop()
turns = []
with st.expander("Transcript and speaker roles", expanded=audio is not None):
    for i, t in enumerate(source):
        left, right = st.columns([1, 4])
        roles = ["Unknown", "Caller", "Agent"]
        speaker = left.selectbox(
            f"{t.start:g} s", roles, index=roles.index(t.speaker), key=f"{ident}-{i}"
        )
        right.text(redact(t.text))
        turns.append(Turn(t.start, t.end, speaker, t.text))
findings = review(turns)
a, b, c = st.columns(3)
a.metric("Duration", f"{max(t.end for t in turns):g} s")
b.metric("Unresolved checks", sum(f.status == "review" for f in findings))
c.metric("Unassigned speakers", sum(t.speaker == "Unknown" for t in turns))
for f in findings:
    with st.container(border=True):
        st.subheader(f.criterion + " · " + f.status)
        for j in f.evidence:
            t = turns[j]
            st.text(f"{t.start:g}–{t.end:g} s  {t.speaker}  {redact(t.text)}")
            if audio:
                st.audio(
                    audio,
                    format="audio/wav",
                    start_time=int(t.start),
                    end_time=int(t.end) + 1,
                )
        if not f.evidence:
            st.caption("No reliable evidence. Listen before making a decision.")
st.caption(
    "Only common phone and email patterns are masked. This tool cannot establish legal consent or compliance."
)
