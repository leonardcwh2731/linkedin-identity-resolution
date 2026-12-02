"""The name gate: does the name on the profile belong to the person behind the email?

A company match only proves "someone at that company". Two people can share an
employer and a first name, so the name check is a separate, required gate.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from identity_resolution.normalize import email_local, name_tokens

# Shared inboxes: never a single person. example values
ROLE_MAILBOXES = frozenset(
    {"info", "hello", "hi", "admin", "office", "team", "sales", "support", "contact",
     "billing", "accounts", "jobs", "careers", "press", "marketing", "noreply", "no-reply"}
)

# Nicknames that are not prefixes of the formal name. Each maps to ONE formal name,
# so a nickname cannot bridge two different people. example values
NICKNAMES = {
    "bob": "robert", "rob": "robert", "bill": "william", "will": "william",
    "liz": "elizabeth", "beth": "elizabeth", "kate": "katherine", "katie": "katherine",
    "mike": "michael", "jim": "james", "dick": "richard", "peggy": "margaret",
    "tony": "anthony", "chuck": "charles", "sandy": "alexandra",
}

MIN_PREFIX = 5  # production value: "chris" may stand for "christopher"


def is_role_mailbox(email: str) -> bool:
    """True when the local part is a shared inbox such as ``info@``."""
    local = email_local(email).replace(".", "").replace("_", "")
    return local in ROLE_MAILBOXES


def first_names_match(a: str, b: str) -> bool:
    """Exact, a known nickname, or one is a prefix of the other of at least 5 chars."""
    if not a or not b:
        return False
    if a == b:
        return True
    if NICKNAMES.get(a) == b or NICKNAMES.get(b) == a:
        return True
    short, long_ = sorted((a, b), key=len)
    return len(short) >= MIN_PREFIX and long_.startswith(short)


def surname_matches(claimed: str, profile_tokens: List[str]) -> bool:
    """Does ``claimed`` equal the profile surname (last token by position)?

    A compound surname may be glued in an email (``okaforreyes``), so the joined
    last two or three tokens also count.
    """
    if not claimed or not profile_tokens:
        return False
    forms = {profile_tokens[-1]}
    for n in (2, 3):
        if len(profile_tokens) > n:
            forms.add("".join(profile_tokens[-n:]))
    return claimed in forms


def _claimed_tokens(email: str, display_name: Optional[str]) -> List[str]:
    """Name evidence for the address: the header display name, else the local part."""
    shown = name_tokens(display_name)
    if len(shown) >= 2:
        return shown
    return name_tokens(email_local(email))


def check_name(
    email: str, profile_name: str, display_name: Optional[str] = None
) -> Tuple[str, str]:
    """Return ``(status, reason)`` where status is ``pass``, ``fail`` or ``review``.

    Rules:
    * a role mailbox -> ``review`` (it names no person);
    * two or more claimed tokens -> first name AND surname must match;
    * one token -> it must be the first name, the surname, or initial + surname
      (``jsmith``). A bare first name is a weak pass; the tenure gate carries more
      weight in that case.
    """
    if is_role_mailbox(email):
        return "review", "role mailbox, not a person"
    prof = name_tokens(profile_name)
    if not prof:
        return "review", "profile has no usable name"
    claimed = _claimed_tokens(email, display_name)
    if not claimed:
        return "review", "address carries no name"

    if len(claimed) >= 2:
        first_ok = first_names_match(claimed[0], prof[0])
        last_ok = surname_matches(claimed[-1], prof) or claimed[-1] == prof[-1]
        if first_ok and last_ok:
            return "pass", "first name and surname match"
        if first_ok:
            return "fail", f"surname differs ({claimed[-1]} vs {prof[-1]})"
        return "fail", f"first name differs ({claimed[0]} vs {prof[0]})"

    token = claimed[0]
    if surname_matches(token, prof):
        return "pass", "local part is the surname"
    if len(token) > 2 and token[0] == prof[0][0] and surname_matches(token[1:], prof):
        return "pass", "initial plus surname"
    if first_names_match(token, prof[0]):
        return "pass", "first name only (weak)"
    return "fail", f"'{token}' does not match '{' '.join(prof)}'"


def names_agree(stored_name: str, candidate_name: str) -> Tuple[bool, str]:
    """Could two stored names be the same person? Used before substituting a profile.

    Permissive about real variation (middle names, maiden names), strict about a
    different surname: a shared given name plus a shared employer is exactly the
    namesake case this must refuse.
    """
    a, b = name_tokens(stored_name), name_tokens(candidate_name)
    if not a or not b:
        return False, "a name is missing"
    if set(a) <= set(b) or set(b) <= set(a):
        return True, "one name contains the other"
    if a[-1] == b[-1]:
        return True, f"same surname ({a[-1]})"
    return False, f"surnames differ ({a[-1]} vs {b[-1]})"
