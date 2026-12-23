# Call evidence

Audit short English support calls against three observable criteria. Each finding links to timestamped turns. A reviewer can correct speaker roles and listen to the relevant interval of an uploaded recording.

```bash
python -m pip install -r requirements-dev.txt
python -m streamlit run app.py
python -m pytest -q
python evaluate.py
```

Six fictional calls run without a model or key. Switch between an accepted request, a refusal and a vague answer. Change the speaker role to see how the result changes. The earlier voice assistant is replaced on this branch.

```mermaid
flowchart LR
  WAV --> ASR[Optional local Whisper]
  ASR --> T[Timed segments]
  Fixtures --> T
  T --> R[Human speaker assignment]
  R --> C[Introduction, recording response and follow-up]
  C --> E[Evidence timestamps or review]
```

## Optional audio

Install `requirements-audio.txt` as well. Select **My WAV recording**. First use downloads the tiny.en model from Hugging Face unless cached. Only use authorised recordings on a trusted host. The app processes audio on that host, with no external transcription service. Speaker roles start unknown. Common email and phone formats are masked in transcript display, but raw audio remains audible and may identify people.

## Limits and measurement

The rules require an introduction from the agent, a recording request followed by an explicit caller response within 15 seconds, and an agent promise with a time window. Missing evidence and ambiguous speakers trigger review. A refusal takes priority. Pattern matches are review aids and cannot establish compliance. The fixtures test decision logic, not real call accuracy, speech recognition or diarisation. The transcription adapter is tested with simulated model output.

Run the key-free transcript demo in a container with `docker build -t call-evidence .` followed by `docker run --rm -p 127.0.0.1:8501:8501 call-evidence`. The base image excludes optional audio dependencies.

The six synthetic examples matched 18 of 18 expected decisions. Seven findings have evidence and eleven require review. Audio input supports mono and stereo 16-bit PCM WAV files up to 30 minutes.
