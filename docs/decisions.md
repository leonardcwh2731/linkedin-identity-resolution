# Design decisions

## 1. First candidate that verifies wins, not first hit

**Choice:** every stage's candidates go through verification; an unverified candidate falls
through to the next stage.
**Trade-off:** more RapidAPI profile fetches per address. In return, a confident wrong answer
from the FindyMail reverse lookup does not end the search; the Serper stages still run.

## 2. A separate name gate, run before the company check

**Choice:** first name AND surname must match; the surname is the last token by position.
**Trade-off:** a few real people with unusual name changes (a new married surname that is
not in the header) fall to review or mining. The alternative let a co-founder who shared a
first name and an employer pass as the person.

## 3. The tenure gate needs proof, not a hunch

**Choice:** reject only when the dates show the person was elsewhere while the address was
in use. No start date, or no other employer covering that time, keeps the candidate.
**Trade-off:** some wrong people slip through on sparse profiles. Rejecting on missing data
would drop many right people, because many profiles overwrite one title on promotion and
show a misleadingly recent start date.

## 4. Identity is the member id, never the URL

**Choice:** the same-person test compares stable ids. A slug change with the same id is a
URL refresh, not a new contact.
**Trade-off:** rows without a stored id are inconclusive and need a human. Comparing slugs
would churn history every time a profile gets a vanity URL.

## 5. Re-key by copy-then-repoint, delete last

**Choice:** copy the whole row (not an allow-list of fields), assert protected fields, repoint
children with the foreign-keyed table first, delete the old row last.
**Trade-off:** a failure midway can leave two rows. That is visible and fixable. An
allow-list copy once quietly dropped a do-not-contact flag; a delete-first order fails on
the foreign key after work is already spent.

## 6. Contact mining imports only fully quoted identities

**Choice:** full name, job title and company, each quoted verbatim from real mail and checked
in code.
**Trade-off:** low recall. Job titles appear in correspondence only about a third of the
time, so most mined contacts are skipped. A card with blanks, or with a title the model
guessed, costs more than a missing contact.
