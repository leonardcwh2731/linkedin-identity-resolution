"""SQLite contact store with a safe re-key procedure.

Re-keying a contact (its primary key embeds the profile URL) is the dangerous
operation. The order is fixed:

1. insert the new row as a whole copy of the old one, with profile fields refreshed;
2. assert every protected field survived (do-not-contact, important, suggestion state);
3. repoint every child table, the foreign-keyed one first;
4. delete the old row last, and only if every repoint succeeded.

A leftover duplicate is visible and recoverable. A lost suggestion history or a
do-not-contact flag silently reset is neither.
"""

from __future__ import annotations

import sqlite3
from typing import Dict, List, Optional

from identity_resolution.models import Profile
from identity_resolution.normalize import canonical_url

PROTECTED_FIELDS = ("do_not_contact", "important", "last_suggested_at", "tier", "notes")
PROFILE_FIELDS = ("linkedin_url", "member_id", "username", "full_name", "job_title", "company")

# (table, column). The FK table comes first: the old row cannot be deleted until it moves.
CHILD_TABLES = (
    ("suggestion_log", "contact_pk"),
    ("outreach_sends", "contact_pk"),
    ("signal_use", "contact_pk"),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    pk TEXT PRIMARY KEY,
    client TEXT NOT NULL,
    linkedin_url TEXT, member_id TEXT, username TEXT,
    full_name TEXT, job_title TEXT, company TEXT,
    work_email TEXT, previous_work_email TEXT, alternate_email TEXT,
    do_not_contact INTEGER DEFAULT 0, important INTEGER DEFAULT 0,
    last_suggested_at TEXT, tier TEXT, notes TEXT
);
CREATE TABLE IF NOT EXISTS suggestion_log (
    id INTEGER PRIMARY KEY, contact_pk TEXT NOT NULL REFERENCES contacts(pk), sent_on TEXT
);
CREATE TABLE IF NOT EXISTS outreach_sends (id INTEGER PRIMARY KEY, contact_pk TEXT, sent_on TEXT);
CREATE TABLE IF NOT EXISTS signal_use (id INTEGER PRIMARY KEY, contact_pk TEXT, hook TEXT);
"""


class RekeyError(RuntimeError):
    """Raised when a re-key cannot complete safely. The old row is never deleted."""


def make_pk(linkedin_url: str, client: str) -> str:
    """Contact primary key: canonical profile URL plus the client it belongs to."""
    return f"{canonical_url(linkedin_url)}_{client}"


class ContactStore:
    """Thin wrapper over an SQLite connection (in-memory by default)."""

    def __init__(self, path: str = ":memory:") -> None:
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)
        self.fail_on_table: Optional[str] = None  # test hook: simulate an outage

    def insert(self, row: Dict) -> None:
        cols = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        self.db.execute(f"INSERT INTO contacts ({cols}) VALUES ({marks})", list(row.values()))
        self.db.commit()

    def get(self, pk: str) -> Optional[Dict]:
        cur = self.db.execute("SELECT * FROM contacts WHERE pk = ?", (pk,))
        r = cur.fetchone()
        return dict(r) if r else None

    def add_child(self, table: str, contact_pk: str, **values) -> None:
        cols = ["contact_pk", *values]
        sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})"
        self.db.execute(sql, [contact_pk, *values.values()])
        self.db.commit()

    def child_count(self, table: str, contact_pk: str) -> int:
        cur = self.db.execute(f"SELECT COUNT(*) FROM {table} WHERE contact_pk = ?", (contact_pk,))
        return int(cur.fetchone()[0])

    def refresh_alias(self, pk: str, profile: Profile) -> None:
        """Same person under a new URL: update the URL columns on the existing row only."""
        self.db.execute(
            "UPDATE contacts SET linkedin_url = ?, username = ? WHERE pk = ?",
            (canonical_url(profile.url), profile.username, pk),
        )
        self.db.commit()

    def rekey(self, old_pk: str, profile: Profile) -> str:
        """Move a contact to a new profile, keeping its history. Returns the new pk."""
        old = self.get(old_pk)
        if old is None:
            raise RekeyError(f"no contact {old_pk}")
        new_pk = make_pk(profile.url, old["client"])
        if self.get(new_pk) is not None:
            raise RekeyError(f"{new_pk} already exists; merge instead of re-keying")

        new_row = dict(old)  # copy everything, then refresh only the profile fields
        current = profile.current_positions[0] if profile.current_positions else None
        new_row.update(
            pk=new_pk,
            linkedin_url=canonical_url(profile.url),
            member_id=profile.member_id,
            username=profile.username,
            full_name=profile.full_name,
            job_title=current.title if current else old.get("job_title"),
            company=current.company if current else old.get("company"),
        )
        self.insert(new_row)

        written = self.get(new_pk) or {}
        lost = [f for f in PROTECTED_FIELDS if written.get(f) != old.get(f)]
        if lost:
            self._delete(new_pk)
            raise RekeyError(f"protected fields changed: {lost}")

        moved: List[str] = []
        try:
            for table, col in CHILD_TABLES:
                if self.fail_on_table == table:
                    raise sqlite3.OperationalError(f"simulated outage on {table}")
                self.db.execute(f"UPDATE {table} SET {col} = ? WHERE {col} = ?", (new_pk, old_pk))
                self.db.commit()
                moved.append(table)
        except sqlite3.Error as exc:
            if not moved:
                self._delete(new_pk)  # nothing points at the new row yet: clean rollback
            raise RekeyError(
                f"repoint failed after {moved or 'no tables'}: {exc}; old row kept"
            ) from exc

        self._delete(old_pk)  # last, and only after every child moved
        return new_pk

    def _delete(self, pk: str) -> None:
        self.db.execute("DELETE FROM contacts WHERE pk = ?", (pk,))
        self.db.commit()
