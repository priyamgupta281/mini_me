import sqlite3
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from mini_me.store import DB_NAME, Store
from mini_me.types import (
    Audience,
    Decision,
    Draft,
    Origin,
    Pair,
    Speaker,
    Split,
    Status,
    Turn,
)

PAIR = Pair(
    source="fixture.txt",
    conversation_id="c1",
    incoming="Kal milte hain?",
    my_reply="haan bhai 😂\nkitne baje?",
    context=(
        Turn(speaker=Speaker.ME, text="aur?"),
        Turn(speaker=Speaker.OTHER, text="sab badhiya"),
    ),
    timestamp=datetime(2026, 1, 2, 21, 30, tzinfo=UTC),
    origin=Origin.REAL,
    audience=Audience.FRIEND,
    split=Split.TEST,
)
DRAFT = Draft(
    incoming="Kal milte hain?",
    text="haan",
    model="gemma4:12b",
    style_version="v1",
    audience=Audience.FRIEND,
    created_at=datetime(2026, 1, 3, tzinfo=UTC),
    example_ids=(1, 2),
)


@pytest.fixture
def private(tmp_path):
    return tmp_path / "private"


@pytest.fixture
def store(private):
    with Store(private) as store:
        yield store


def rows(store, table):
    with sqlite3.connect(store.path) as db:
        return db.execute(f"SELECT * FROM {table}").fetchall()


def test_only_the_owner_can_open_the_database(store, private):
    assert store.path == private / DB_NAME
    assert store.path.stat().st_mode & 0o777 == 0o600
    assert private.stat().st_mode & 0o777 == 0o700


def test_loose_permissions_are_tightened(private):
    private.mkdir()
    (private / DB_NAME).touch(mode=0o644)
    with Store(private) as store:
        assert store.path.stat().st_mode & 0o777 == 0o600


def test_a_pair_comes_back_unchanged_after_reopening(private):
    with Store(private) as store:
        store.add_pairs([PAIR])
    with Store(private) as store:
        assert store.get_pairs() == [replace(PAIR, id=1)]


def test_the_same_pair_is_stored_once(store):
    assert store.add_pairs([PAIR, PAIR]) == 1
    assert store.add_pairs([PAIR, replace(PAIR, source="renamed.jsonl")]) == 0
    assert len(store.get_pairs()) == 1


def test_similar_pairs_are_kept_apart(store):
    others = [replace(PAIR, my_reply="nahi"), replace(PAIR, conversation_id="c2")]
    assert store.add_pairs([PAIR, *others]) == 3


def test_importing_again_keeps_my_review(store):
    store.add_pairs([PAIR])
    store.review_pair(1, Status.REWRITTEN, audience=Audience.WORK, my_reply="Yes, works for me")
    assert store.add_pairs([PAIR]) == 0
    [pair] = store.get_pairs()
    assert (pair.status, pair.audience) == (Status.REWRITTEN, Audience.WORK)
    assert pair.my_reply == "Yes, works for me"


def test_review_keeps_what_was_left_out(store):
    store.add_pairs([PAIR])
    store.review_pair(1, Status.APPROVED)
    assert store.get_pairs() == [replace(PAIR, id=1, status=Status.APPROVED)]


def test_reviewing_a_missing_pair_fails(store):
    with pytest.raises(KeyError):
        store.review_pair(99, Status.APPROVED)


def test_pairs_can_be_filtered(store):
    approved = replace(PAIR, conversation_id="c2", status=Status.APPROVED, split=Split.TRAIN)
    work = replace(approved, conversation_id="c3", audience=Audience.WORK)
    unset = replace(approved, conversation_id="c4", audience=None)
    store.add_pairs([PAIR, approved, work, unset])

    def found(**filters):
        return [pair.conversation_id for pair in store.get_pairs(**filters)]

    assert found(statuses=[Status.APPROVED, Status.REWRITTEN]) == ["c2", "c3", "c4"]
    assert found(audience=Audience.FRIEND) == ["c1", "c2"]
    assert found(split=Split.TEST) == ["c1"]
    assert found(statuses=[]) == []


def test_a_failed_import_stores_nothing(store):
    with pytest.raises(sqlite3.IntegrityError):
        store.add_pairs([PAIR, replace(PAIR, conversation_id="c2", status="nonsense")])
    assert store.get_pairs() == []


def test_forgetting_removes_the_text_from_disk(store):
    store.add_pairs([replace(PAIR, my_reply="UNIQUEWORD"), replace(PAIR, conversation_id="c2")])
    with sqlite3.connect(store.path) as db:
        db.execute("INSERT INTO embeddings VALUES (1, 'm', x'00')")
    assert b"UNIQUEWORD" in store.path.read_bytes()
    assert store.delete_pairs(conversation_id="c1") == 1
    assert [pair.conversation_id for pair in store.get_pairs()] == ["c2"]
    assert rows(store, "embeddings") == []
    assert b"UNIQUEWORD" not in store.path.read_bytes()


def test_forgetting_needs_a_filter(store):
    with pytest.raises(ValueError):
        store.delete_pairs()


def test_drafts_and_decisions_are_saved(store):
    draft_id = store.add_draft(DRAFT)
    store.add_feedback(draft_id, Decision.EDIT, final_text="haan pakka", reason="too short")
    [saved] = rows(store, "drafts")
    assert saved[4:] == ("haan", "gemma4:12b", "v1", "friend", "[1, 2]", None, None)
    assert rows(store, "feedback") == [(1, "edit", "haan pakka", "too short")]
    with pytest.raises(sqlite3.IntegrityError):
        store.add_feedback(draft_id, Decision.ACCEPT)


def test_feedback_needs_a_real_draft(store):
    with pytest.raises(sqlite3.IntegrityError):
        store.add_feedback(99, Decision.ACCEPT)


@pytest.mark.parametrize(("version", "added"), [(1, ["person", "question"]), (2, ["question"])])
def test_an_older_database_is_upgraded_and_keeps_its_drafts(private, version, added):
    with Store(private) as store:
        store.add_feedback(store.add_draft(DRAFT), Decision.ACCEPT, final_text="haan")
        with sqlite3.connect(store.path) as db:
            for column in added:
                db.execute(f"ALTER TABLE drafts DROP COLUMN {column}")
            db.execute(f"PRAGMA user_version = {version}")
    for _ in range(2):  # the second time, there's nothing to upgrade
        with Store(private) as store:
            assert store.get_decisions(DRAFT.audience) == [("haan", Decision.ACCEPT, "haan")]
            assert [found.text for found in store.get_answers(DRAFT.audience)] == ["haan"]


def test_an_unknown_database_version_is_refused(private):
    with Store(private) as store, sqlite3.connect(store.path) as db:
        db.execute("PRAGMA user_version = 99")
    with pytest.raises(RuntimeError):
        Store(private)
