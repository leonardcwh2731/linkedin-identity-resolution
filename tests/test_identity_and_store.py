import pytest
from conftest import make_profile

from identity_resolution.dedupe import dedupe_rows
from identity_resolution.same_person import (
    ALIAS,
    INCONCLUSIVE,
    NAMESAKE,
    SUBSTITUTE,
    classify_change,
)
from identity_resolution.store import ContactStore, RekeyError, make_pk

CLIENT = "client@example.com"


def stored(**kw):
    row = {"linkedin_url": "https://www.linkedin.com/in/demo-jo-park-1a", "member_id": "m1",
           "username": "jo-park-1a", "full_name": "Jo Park"}
    row.update(kw)
    return row


def test_slug_change_with_same_member_is_alias():
    cand = make_profile("Jo Park", member_id="m1", username="jopark")
    assert classify_change(stored(), cand, True)[0] == ALIAS


def test_verified_different_member_with_same_name_is_substitute():
    cand = make_profile("Jo Park", member_id="m9", username="jo-park")
    assert classify_change(stored(), cand, True)[0] == SUBSTITUTE


def test_verified_namesake_is_never_a_correction():
    cand = make_profile("Jo Amaro", member_id="m9", username="jo-amaro")
    assert classify_change(stored(), cand, True)[0] == NAMESAKE


def test_no_stored_ids_is_inconclusive():
    cand = make_profile("Jo Park", member_id="m9", username="x")
    assert classify_change(stored(member_id="", username=""), cand, True)[0] == INCONCLUSIVE


def test_dedupe_keeps_richest_and_merges_emails():
    rows = [
        {"linkedin_url": "https://linkedin.com/in/demo-jo/", "work_email": "jo@a.example.com"},
        {"linkedin_url": "https://www.linkedin.com/in/demo-jo?x=1",
         "work_email": "jo@b.example.com", "job_title": "Producer", "company": "Acme Studio"},
        {"linkedin_url": "https://www.linkedin.com/in/demo-other", "work_email": "o@a.example.com"},
    ]
    kept, removed = dedupe_rows(rows)
    assert len(kept) == 2 and len(removed) == 1
    jo = kept[0]
    assert jo["work_email"] == "jo@b.example.com"
    assert jo["alternate_email"] == "jo@a.example.com"


def _seed(db, **extra):
    url = "https://www.linkedin.com/in/demo-jo-old"
    pk = make_pk(url, CLIENT)
    db.insert({"pk": pk, "client": CLIENT, "linkedin_url": url, "member_id": "m1",
               "full_name": "Jo Park", "do_not_contact": 1, "important": 1,
               "last_suggested_at": "2026-01-10", "tier": "B", **extra})
    db.add_child("suggestion_log", pk, sent_on="2026-01-10")
    db.add_child("signal_use", pk, hook="job_change")
    return pk


def test_rekey_preserves_protected_fields_and_history():
    db = ContactStore()
    old = _seed(db)
    new = db.rekey(old, make_profile("Jo Park", ("Acme Studio", "Lead", "2020-01-01", None),
                                     member_id="m9", username="jo-park"))
    row = db.get(new)
    assert (row["do_not_contact"], row["important"], row["tier"]) == (1, 1, "B")
    assert row["company"] == "Acme Studio"
    assert db.child_count("suggestion_log", new) == 1
    assert db.child_count("signal_use", new) == 1
    assert db.get(old) is None


def test_deleting_old_row_first_would_fail_on_the_foreign_key():
    import sqlite3

    db = ContactStore()
    old = _seed(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.db.execute("DELETE FROM contacts WHERE pk = ?", (old,))


def test_failed_repoint_keeps_old_row():
    db = ContactStore()
    old = _seed(db)
    db.fail_on_table = "signal_use"
    with pytest.raises(RekeyError):
        db.rekey(old, make_profile("Jo Park", member_id="m9", username="jo-park"))
    assert db.get(old) is not None


def test_failure_before_any_repoint_rolls_back_new_row():
    db = ContactStore()
    old = _seed(db)
    db.fail_on_table = "suggestion_log"
    prof = make_profile("Jo Park", member_id="m9", username="jo-park")
    with pytest.raises(RekeyError):
        db.rekey(old, prof)
    assert db.get(make_pk(prof.url, CLIENT)) is None
    assert db.child_count("suggestion_log", old) == 1
