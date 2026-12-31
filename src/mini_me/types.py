"""Shared data shapes. They describe data only; no logic belongs here.

Message text is left out of repr(), so printing or logging one never exposes a chat.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class Speaker(StrEnum):
    ME = "me"
    OTHER = "other"


class Origin(StrEnum):
    REAL = "real"
    INVENTED = "invented"


class Status(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REWRITTEN = "rewritten"
    REJECTED = "rejected"


class Audience(StrEnum):
    FRIEND = "friend"
    FAMILY = "family"
    WORK = "work"


class Split(StrEnum):
    TRAIN = "train"
    TEST = "test"


class Decision(StrEnum):
    ACCEPT = "accept"
    EDIT = "edit"
    REJECT = "reject"


@dataclass(frozen=True, kw_only=True)
class Turn:
    """One message in a conversation."""

    speaker: Speaker
    text: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class Pair:
    """My reply and the message it answers. Unusable until its status says otherwise."""

    source: str
    conversation_id: str
    my_reply: str = field(repr=False)  # line breaks separate messages sent in a burst
    incoming: str = field(default="", repr=False)  # empty when I wrote first
    context: tuple[Turn, ...] = field(default=(), repr=False)  # earlier turns, oldest first
    timestamp: datetime | None = None
    origin: Origin = Origin.INVENTED
    status: Status = Status.PENDING
    audience: Audience | None = None  # not known until reviewed
    split: Split = Split.TRAIN
    id: int | None = None  # set by the database

    @property
    def saved_id(self) -> int:
        """The id of a pair read from the database."""
        if self.id is None:
            raise ValueError("This pair hasn't been saved yet")
        return self.id


@dataclass(frozen=True, kw_only=True)
class Example:
    """A pair chosen to show the model how I write."""

    pair: Pair
    similarity: float | None = None  # only set when found by retrieval


@dataclass(frozen=True, kw_only=True)
class Draft:
    """A reply the model wrote, and what it was made from."""

    incoming: str = field(repr=False)
    text: str = field(repr=False)
    model: str
    style_version: str
    audience: Audience
    created_at: datetime
    context: tuple[Turn, ...] = field(default=(), repr=False)
    example_ids: tuple[int, ...] = ()
    question: str | None = field(default=None, repr=False)  # fingerprint of the full message
    from_note: bool = False  # the owner said what to say
    answered_at: datetime | None = None  # set when this is the owner's own earlier answer
    id: int | None = None  # set by the database


@dataclass(frozen=True, kw_only=True)
class Answer:
    """What the owner decided to say to one message."""

    incoming: str = field(repr=False)
    text: str | None = field(repr=False)  # None when the draft was rejected
    question: str | None = field(default=None, repr=False)
    created_at: datetime
