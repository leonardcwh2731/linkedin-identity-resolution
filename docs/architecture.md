# Architecture

## Flow

```mermaid
flowchart TD
    E["Email address<br/>+ header name"] --> RM{"Role mailbox?"}
    RM -- yes --> NR["Needs review"]
    RM -- no --> S1["FindyMail<br/>reverse lookup"]
    S1 --> V1{"Verify"}
    V1 -- no --> S2["Serper:<br/>name + email"]
    S2 --> V2{"Verify"}
    V2 -- no --> S3["Serper:<br/>name + company"]
    S3 --> V3{"Verify"}
    V3 -- no --> S4["Serper:<br/>post author"]
    S4 --> V4{"Verify"}
    V1 & V2 & V3 & V4 -- yes --> OK["Verified profile"]
    V4 -- no --> CM["Contact mining:<br/>Gmail + Claude"]
    CM --> IMP{"Name, title,<br/>company quoted?"}
    IMP -- yes --> MINED["Import without<br/>a profile"]
    IMP -- no --> SKIP["Skip"]

    subgraph G["Verify one candidate"]
      direction LR
      P["RapidAPI<br/>profile fetch"] --> G1["Name gate"] --> G2["Company gate"] --> G3["Tenure gate"]
    end

    OK --> SP{"Stored row with<br/>another URL?"}
    SP -- same member id --> AL["Refresh URL<br/>in place"]
    SP -- names agree --> RK["Safe re-key"]
    SP -- names differ --> NS["Refuse:<br/>namesake"]
```

## Verification gates (`verify.py`)

Run in order, cheapest and most decisive first.

1. **Name gate** (`name_gate.py`). Claimed name = the header display name if it has two or
   more tokens, else the email local part. With two tokens, the first name must match (exact,
   known nickname, or a prefix of at least 5 characters) AND the surname must match. The
   surname is the last token by position, after stripping credentials like MBA or CPA. Role
   mailboxes (`info@`, `sales@`) go to review.
2. **Company gate** (`company_match.py`). Resolve the email domain to a company and look for
   it on ANY position, current or past, using normalised containment. If that fails, resolve
   the parent or acquirer domain and try again. If that fails, match the raw domain root
   (dead domains). A company match alone only proves "someone at that company".
3. **Tenure gate** (`tenure_gate.py`). Needs the address's real usage window from the
   mailbox. Rejects only when every role at the email's company falls outside the window
   (with a 60-day grace) AND another employer covers the last date the address was used.
   Missing dates or no alibi leave the candidate in place.

## Waterfall (`waterfall.py`)

Stage order: FindyMail reverse email lookup, then Serper `"<name>" <email> LinkedIn`, then
Serper name + resolved company (reached only when the email search did not verify), then
Serper search for a LinkedIn post the person wrote.

Stages are `(name, finder)` pairs. Each finder returns candidate URLs. Every candidate is
canonicalised by slug, fetched once, and verified. The first candidate that verifies ends the
walk. A stage whose candidates all fail does not end the walk.

## Re-runs on stored contacts (`same_person.py`, `store.py`)

A new URL for a stored contact can mean three things. The stable member id or username
decides, never the slug:

| Case | Test | Action |
|---|---|---|
| Alias | same member id or username | update URL columns on the existing row |
| Correction | different member, candidate verified, names agree | safe re-key |
| Namesake | different member, verified, surnames differ | refuse |

The safe re-key order: insert the new row as a whole copy with profile fields refreshed;
assert protected fields (do-not-contact, important, last suggested, tier, notes) survived;
repoint every child table, the foreign-keyed one first; delete the old row last, only after
every repoint succeeded.

## Dedupe (`dedupe.py`)

Group rows by canonical slug, keep the row with the most non-empty fields, and merge every
email address the other rows carried into `alternate_email`.

## Contact mining (`mining.py`)

For addresses with no verified profile. A `Miner` (mock by default, optional Anthropic
adapter) proposes `full_name`, `job_title` and `company`, each with a quote. Code checks each
quote appears verbatim in the correspondence and contains the value. Import only when all
three survive.

## Adapters (`providers.py`, `adapters/`)

`ReverseEmailLookup`, `WebSearch`, `ProfileFetcher`, `CompanyResolver` and `MailboxHistory`
are Protocols. `FixtureWorld` implements all of them from `data/sample/` and is the default.
`adapters.build_world("live")` wires the real tools, keys from environment variables only:

| Module | Tool | Used for |
|---|---|---|
| `adapters/findymail.py` | FindyMail `/api/search/reverse-email` | stage 1: email to LinkedIn profile |
| `adapters/serper.py` | Serper.dev | stages 2-4 (Google search), evidence for the parent fallback |
| `adapters/rapidapi_linkedin.py` | RapidAPI Professional Network Data | profile fetch, company-by-domain |
| `adapters/claude.py` | Claude Sonnet | parent / acquirer domain from Serper results |
| `adapters/gmail.py` | Gmail REST | address usage window, thread text for mining |

Tests check the real adapters' request shape through an injected transport; none touch the
network. Production storage is Supabase Postgres; `store.py` uses SQLite.
