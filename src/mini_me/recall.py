"""Finds the owner's own answer to a question that was asked before.

The model only says whether two questions are the same. The answer is always the owner's words.
"""

import hashlib
import re
from collections.abc import Sequence
from dataclasses import replace

from pydantic_ai.models import Model

from mini_me.agent import build_agent
from mini_me.config import Settings
from mini_me.embed import STORED, embed
from mini_me.feedback import WITHHELD, make_safe
from mini_me.masking import TAG, has_secret
from mini_me.prompt import Instructions
from mini_me.types import Answer, Draft

EARLIER = "earlier answer"  # saved as the draft's model, since no model wrote it
MAX_COMPARED = 3
MIN_SIMILARITY = 0.6  # only a shortlist: "friday?" and "saturday?" score 0.9
REPEATED = re.compile(r"([^\W\d_])\1+")  # letters only: 100 isn't 10
# On their own, these mean something else each time.
FOLLOW_UPS = """
    when why where who whom whose which what how and so then really sure ok okay yes no
    kab kyu kyun kyon kahan kaha kaun kon kya kaise kaisa kaisi kitna kitne kitni konsa kaunsa
    aur phir fir toh sach sachi accha acha haan han nahi
""".split()


def find_earlier(
    decisions: Sequence[Answer],
    settings: Settings,
    model: Model,
    instructions: Instructions,
    message: str,
    can_search: bool,
) -> Answer | None:
    """The newest decision on the same question decides. Without search, it must be a repeat.

    `decisions` are the ones that may be used, newest first.
    """
    question = fingerprint(message)
    if not question or _key(message) in map(_key, FOLLOW_UPS):
        return None
    past: dict[str, Answer] = {}
    for answer in decisions:
        asked = answer.question
        if not asked and not TAG.search(answer.incoming):  # saved before fingerprints were
            asked = fingerprint(answer.incoming)
        if asked and WITHHELD not in (answer.incoming, answer.text):
            past.setdefault(asked, answer)

    exact = past.pop(question, None)
    same = [exact] if exact else []
    message = make_safe(message)
    # "is [PHONE] yours?" could be about any number, so only an exact repeat counts for those.
    others = [answer for answer in past.values() if not TAG.search(answer.incoming)]
    if others and can_search and not TAG.search(message):
        vectors = embed(settings, [message, *(answer.incoming for answer in others)], STORED)
        scores = (vectors[1:] @ vectors[0]).tolist()
        ranked = sorted(zip(scores, others, strict=True), key=lambda pair: -pair[0])
        agent = build_agent(model, instructions.same)
        for score, answer in ranked[:MAX_COMPARED]:
            if score < MIN_SIMILARITY:
                break
            verdict = agent.run_sync(f"First: {answer.incoming}\nSecond: {message}").output
            if verdict.strip().lower().startswith("yes"):
                same.append(answer)
    newest = max(same, key=lambda answer: answer.created_at, default=None)
    return newest if newest and newest.text else None  # no text: the owner rejected it


def fingerprint(message: str) -> str | None:
    """Tells a repeated message apart without keeping it. None if it holds a secret."""
    if has_secret(message):
        return None
    return hashlib.sha256(_key(message).encode()).hexdigest()


def as_draft(draft: Draft, answer: Answer) -> Draft:
    """Offer the earlier answer in place of a draft that only asks the owner."""
    if answer.text is None:
        raise ValueError("A rejected answer can't be offered again")
    return replace(
        draft, text=answer.text, model=EARLIER, example_ids=(), answered_at=answer.created_at
    )


def _key(text: str) -> str:
    """The words alone, so capitals, punctuation and "lobb" for "lob" don't matter."""
    words = "".join(letter if letter.isalnum() else " " for letter in text.casefold())
    return REPEATED.sub(r"\1", " ".join(words.split())) or text
