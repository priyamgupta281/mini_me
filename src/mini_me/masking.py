"""Hides personal details, and spots messages that hold a password, key or one-time code.

Patterns miss things: street addresses, and names that aren't in the list. `mini_me review` is
there so the owner can catch the rest.
"""

import re
from collections.abc import Collection
from pathlib import Path

from mini_me.contacts import Contacts

# Contacts are often saved under these, and hiding them everywhere would spoil ordinary messages.
NOT_NAMES = frozenset(
    """mom mum mummy maa ma mother dad papa father bhai bhaiya didi sis bro brother sister dada dadi
    nana nani chacha chachi mama mami mausi bua uncle aunty wife husband boss manager hr""".split()
)

# In order: earlier patterns take text that later ones would half match.
MASKS = [
    ("[LINK]", re.compile(r"\b(?:https?://|www\.)\S+", re.I)),
    ("[EMAIL]", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("[PAYMENT_ID]", re.compile(r"(?<!\S)[\w.-]{2,}@[a-z]{2,}\b", re.I)),
    ("[ACCOUNT]", re.compile(r"(?<!\w)(?:\d{4}[ -]?){3}\d{4}(?!\w)")),
    (
        "[PHONE]",
        re.compile(
            r"(?<![\w+])(?:\+\d{1,3}[ -]?(?:\d[ -]?){7,11}\d"  # +44 20 7946 0958
            r"|(?:0|91[ -]?)?[6-9]\d{4}[ -]?\d{5}"  # 98765 43210
            r"|\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4})(?!\w)"  # (555) 010-1234
        ),
    ),
    ("[ACCOUNT]", re.compile(r"(?<!\w)\d{9,18}(?!\w)")),
]

TAG = re.compile(r"\[(?:NAME|" + "|".join({tag[1:-1] for tag, _ in MASKS}) + r")\]")

_WORD = r"(?:password|passwd|passcode|pwd|pin|otp|cvv|one[- ]time code|verification code)"
_VALUE = r"(?=\S*\d)\S{4,}"  # at least 4 characters, with a digit
SECRETS = re.compile(
    rf"\b{_WORD}\b\W*(?:\w+\W+){{0,3}}?{_VALUE}"  # password hai Tiger123
    rf"|(?<!\S){_VALUE}\s+(?:\w+\s+){{0,2}}?{_WORD}\b"  # 482913 is your OTP
    rf"|\b{_WORD}\s*[:=]\s*\S+"  # password: tiger
    r"|\b(?:sk|pk|ghp|gho|xox[abp]|glpat)[-_][\w-]{12,}"
    r"|\bAKIA[0-9A-Z]{16}\b"
    r"|\beyJ[\w-]{10,}\.[\w-]{10,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY"
    r"|(?-i:(?<!\S)(?=\S*[a-z])(?=\S*[A-Z])(?=\S*\d)[\w+/=-]{24,}(?!\S))",
    re.I,
)


def has_secret(text: str) -> bool:
    return bool(SECRETS.search(text))


def mask(text: str, names: Collection[str] = ()) -> str:
    for tag, pattern in MASKS:
        text = pattern.sub(tag, text)
    if names:
        longest_first = sorted(names, key=len, reverse=True)
        choices = "|".join(re.escape(name) for name in longest_first)
        text = re.sub(rf"(?<!\w)(?:{choices})(?!\w)", "[NAME]", text, flags=re.I)
    return text


def load_names(private_dir: Path) -> list[str]:
    """Names to hide: private/names.txt, one per line, and everyone in the contacts."""
    contacts = [n for n in Contacts(private_dir).names() if n.casefold() not in NOT_NAMES]
    try:
        lines = (private_dir / "names.txt").read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        lines = []
    return list(dict.fromkeys([*(line.strip() for line in lines if line.strip()), *contacts]))
