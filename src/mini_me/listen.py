"""Writes down a short recording, with the local model. Nothing is saved."""

import io
import re
import wave

import numpy as np
from pydantic_ai import Agent, BinaryContent
from pydantic_ai.exceptions import OutputTokenLimitExceeded
from pydantic_ai.models import Model
from pydantic_ai.settings import ModelSettings

from mini_me.agent import build_agent
from mini_me.clean import tidy
from mini_me.prompt import Instructions

RATE = 16_000  # samples a second
MAX_SECONDS = 30  # the model's limit
MAX_BYTES = 2 * RATE * (MAX_SECONDS + 1)  # 2 bytes a sample, and a little to spare
MAX_TOKENS = 300  # plenty for 30 seconds of speech
SILENCE = np.zeros(RATE, dtype="<i2")  # very short clips are misheard without it
QUIET = 300  # out of 32,767. The model makes words up when there are none

HINDI = re.compile(r"[\u0900-\u097f]")
UNCLEAR = "I couldn't make out any words. Try again, or type it."


class VoiceError(Exception):
    """The recording can't be used. The message says why, and is safe to show."""


def transcribe(model: Model, instructions: Instructions, recording: bytes) -> str:
    """`recording` is a WAV file: one channel, 16-bit, 16,000 samples a second."""
    sound = _read(recording)
    if not len(sound) or np.abs(sound.astype(int)).max() < QUIET:
        raise VoiceError("I didn't hear anything. Check your microphone and try again.")
    padded = _write(np.concatenate([SILENCE, sound, SILENCE]))
    request = [instructions.voice, BinaryContent(padded, media_type="audio/wav")]
    exact = ModelSettings(temperature=0, max_tokens=MAX_TOKENS)
    text = _ask(build_agent(model, ""), request, exact, ModelSettings(max_tokens=MAX_TOKENS))
    if not text:
        raise VoiceError(UNCLEAR)
    if HINDI.search(text):
        usual = ModelSettings(max_tokens=len(text) + 30)  # no more than a letter each
        spelling = _ask(build_agent(model, instructions.roman), f"Text: {text}", *[usual] * 3)
        text = spelling or text
    return text


def _ask(agent: Agent[None, str], request: str | list, *tries: ModelSettings) -> str:
    """The first answer with words in it, or nothing.

    The model can run on without a word. At temperature 0 it does so every time for some sentences,
    so a second try needs different settings.
    """
    for settings in tries:
        try:
            output = agent.run_sync(request, model_settings=settings).output
        except OutputTokenLimitExceeded:
            continue
        if text := " ".join(tidy(output).split()):
            return text
    return ""


def _read(recording: bytes) -> np.ndarray:
    try:
        with wave.open(io.BytesIO(recording)) as file:
            if (file.getnchannels(), file.getsampwidth(), file.getframerate()) != (1, 2, RATE):
                raise VoiceError("That recording isn't in a format I can use.")
            if file.getnframes() > RATE * (MAX_SECONDS + 1):
                raise VoiceError(f"Keep it under {MAX_SECONDS} seconds.")
            return np.frombuffer(file.readframes(file.getnframes()), dtype="<i2")
    except (wave.Error, EOFError, ValueError):
        raise VoiceError("That recording isn't in a format I can use.") from None


def _write(sound: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(sound.tobytes())
    return buffer.getvalue()
