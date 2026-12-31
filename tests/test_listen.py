"""Writing down a spoken note. The voices are the Mac's own, saying invented sentences."""

import io
import shutil
import subprocess
import wave

import numpy as np
import pytest
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from mini_me.config import Settings
from mini_me.listen import MAX_SECONDS, RATE, VoiceError, transcribe
from mini_me.model import get_model
from mini_me.prompt import EXAMPLE, load_instructions

INSTRUCTIONS = load_instructions(EXAMPLE)


def recording(seconds=1, loudness=9000, rate=RATE):
    sound = (np.sin(np.arange(int(rate * seconds)) / 9) * loudness).astype("<i2")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as file:
        file.setparams((1, 2, rate, 0, "NONE", ""))
        file.writeframes(sound.tobytes())
    return buffer.getvalue()


def listen(sound, *replies):
    """Returns the text, and how many times the model was asked."""
    seen, replies = [], iter(replies)

    def respond(messages, info):
        seen.append(messages[-1].parts[-1].content)
        reply = next(replies)
        parts = [TextPart(reply)] if reply else []
        return ModelResponse(parts=parts, finish_reason="stop" if reply else "length")

    return transcribe(FunctionModel(respond), INSTRUCTIONS, sound), seen


def test_silence_is_added_around_the_words():
    text, [(prompt, sound)] = listen(recording(seconds=1), " kal\nsubah ")
    assert text == "kal subah"
    assert prompt == INSTRUCTIONS.voice
    with wave.open(io.BytesIO(sound.data)) as file:
        assert file.getnframes() == 3 * RATE


def test_a_run_on_answer_is_tried_once_more():
    text, seen = listen(recording(), None, "yes")
    assert (text, len(seen)) == ("yes", 2)
    with pytest.raises(VoiceError, match="make out"):
        listen(recording(), None, None)


def test_hindi_is_respelt_in_roman_letters():
    text, seen = listen(recording(), "नहीं यार", "nahi yaar")
    assert (text, seen[1]) == ("nahi yaar", "Text: नहीं यार")
    text, seen = listen(recording(), "नहीं यार", None, None, None)
    assert (text, len(seen)) == ("नहीं यार", 4)  # still useful, so it's kept


@pytest.mark.parametrize(
    ("sound", "reason"),
    [
        (b"not a recording", "format"),
        (recording(rate=44_100), "format"),
        (recording(seconds=MAX_SECONDS + 2), "under 30 seconds"),
        (recording(loudness=50), "didn't hear"),  # the model would make words up
        (recording(seconds=0), "didn't hear"),
    ],
)
def test_a_bad_recording_never_reaches_the_model(sound, reason):
    with pytest.raises(VoiceError, match=reason):
        listen(sound)


@pytest.mark.ollama
@pytest.mark.skipif(not shutil.which("say"), reason="needs the Mac's voices")
@pytest.mark.parametrize(
    ("voice", "words", "expected"),
    [
        ("Rishi", "I will send the report tomorrow morning", "send the report"),
        ("Rishi", "eighty percent done, only testing is left", "80%"),
        ("Lekha", "मम्मी को बोल देना, मैं अगले महीने घर आऊंगा", "agle mahine ghar"),
        ("Lekha", "नहीं, थक गया", "thak gaya"),
        ("Lekha", "यार आज office में बहुत काम था", "office mein bahut kaam"),
    ],
)
def test_live_hindi_and_english_are_understood(tmp_path, voice, words, expected):
    if voice not in subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout:
        pytest.skip(f"the {voice} voice isn't installed")
    spoken, sound = tmp_path / "a.aiff", tmp_path / "a.wav"
    subprocess.run(["say", "-v", voice, "-o", spoken, words], check=True)
    convert = ["afconvert", "-f", "WAVE", "-d", f"LEI16@{RATE}", "-c", "1", spoken, sound]
    subprocess.run(convert, check=True)
    assert expected in transcribe(get_model(Settings()), INSTRUCTIONS, sound.read_bytes())
