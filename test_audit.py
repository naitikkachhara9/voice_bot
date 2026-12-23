import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from audit import Turn, redact, review, transcribe

cases = json.loads(Path(__file__).with_name("calls.json").read_text())


@pytest.mark.parametrize("case", cases)
def test_cases(case):
    turns = [Turn(*row) for row in case["turns"]]
    result = review(turns)
    assert [f.status for f in result] == case["expected"]
    for f in result:
        if f.status != "review":
            assert f.evidence and all(0 <= i < len(turns) for i in f.evidence)


def test_unknown_audio_roles():
    import io
    import wave

    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", ""))
        f.writeframes(bytes(32000))
    model = SimpleNamespace(
        transcribe=lambda *args, **kwargs: (
            [SimpleNamespace(start=0, end=2, text="Hi, my name is Test.")],
            None,
        )
    )
    assert review(transcribe(buf.getvalue(), model))[0].status == "review"


def test_redaction():
    assert redact("202-555-0145 or test@example.org") == "[number] or [email]"


def test_withdrawal():
    turns = [Turn(*t) for t in cases[0]["turns"]]
    assert (
        review([*turns, Turn(26, 30, "Caller", "Stop recording")])[1].status
        == "declined"
    )


def test_invalid():
    with pytest.raises(ValueError):
        Turn(4, 3, "Caller", "hi")


def test_channel_is_not_a_deadline():
    assert (
        review([Turn(0, 2, "Agent", "I will send it by email.")])[2].status == "review"
    )


def test_unclear_or_late_reply():
    assert (
        review(
            [Turn(0, 2, "Agent", "Can I record this?"), Turn(30, 32, "Caller", "Yes")]
        )[1].status
        == "review"
    )


def test_stereo_wav_resampling():
    import io
    import wave

    from audit import pcm

    f = io.BytesIO()
    with wave.open(f, "wb") as wav:
        wav.setparams((2, 2, 8000, 0, "NONE", ""))
        wav.writeframes(bytes(32000))
    samples = pcm(f.getvalue())
    assert len(samples) == 16000 and not samples.any()
    with pytest.raises(ValueError):
        pcm(f.getvalue()[:-2])
