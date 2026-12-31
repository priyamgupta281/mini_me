"""Writes down a short recording of the owner's voice, with the local model. Nothing is saved."""

import io
import wave

import numpy as np
from pydantic_ai import BinaryContent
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

UNCLEAR = "I couldn't make out any words. Try again, or type it."


class VoiceError(Exception):
    """The recording can't be used. The message says why, and is safe to show."""


def transcribe(model: Model, instructions: Instructions, recording: bytes) -> str:
    """`recording` is a WAV file: one channel, 16-bit, 16,000 samples a second."""
    sound = _read(recording)
    if not len(sound) or np.abs(sound.astype(int)).max() < QUIET:
        raise VoiceError("I didn't hear anything. Check your microphone and try again.")
    padded = BinaryContent(
        _write(np.concatenate([SILENCE, sound, SILENCE])), media_type="audio/wav"
    )
    agent = build_agent(model, "")
    settings = ModelSettings(temperature=0, max_tokens=MAX_TOKENS)
    request = [instructions.voice, padded]
    try:
        result = agent.run_sync(request, model_settings=settings)
    except OutputTokenLimitExceeded:  # about 1 in 70 times it runs on without a word
        try:
            result = agent.run_sync(request, model_settings=settings)
        except OutputTokenLimitExceeded:
            raise VoiceError(UNCLEAR) from None
    if not (text := " ".join(tidy(result.output).split())):
        raise VoiceError(UNCLEAR)
    return text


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
