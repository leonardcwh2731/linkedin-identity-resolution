# Architecture

## Flow

```mermaid
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%
flowchart TD
    E["Address +<br/>sender name"] --> RM{"Shared inbox<br/>like info@?"}
    RM -->|"yes"| NR["Send to<br/>review"]
    RM -->|"no"| S1["Look up by<br/>email<br/>(FindyMail)"]
    S1 --> V1{"Right<br/>person?"}
    V1 -->|"no"| S2["Search name<br/>+ email<br/>(Serper)"]
    S2 --> V2{"Right<br/>person?"}
    V2 -->|"no"| S3["Search name<br/>+ company<br/>(Serper)"]
    S3 --> V3{"Right<br/>person?"}
    V3 -->|"no"| S4["Find a post<br/>they wrote<br/>(Serper)"]
    S4 --> V4{"Right<br/>person?"}
    V1 & V2 & V3 & V4 -->|"yes"| OK["Profile<br/>confirmed"]
    V4 -->|"no"| CM["Read their<br/>emails<br/>(Claude)"]
    CM --> IMP{"Name, title,<br/>company in<br/>emails?"}
    IMP -->|"yes"| MINED["Add without<br/>a profile"]
    IMP -->|"no"| SKIP["Skip"]

    subgraph G["The 3 checks"]
      direction LR
      P["Fetch the<br/>profile<br/>(RapidAPI)"] --> G1{"Same<br/>name?"} --> G2{"Same<br/>company?"} --> G3{"There at<br/>that time?"}
    end

    OK --> SP{"Saved before<br/>with another<br/>link?"}
    SP -->|"same<br/>account"| AL["Update the<br/>link only"]
    SP -->|"names<br/>match"| RK["Move history<br/>to the new<br/>profile"]
    SP -->|"names<br/>differ"| NS["Refuse:<br/>different<br/>person"]
```

## Verification gates (`verify.py`)

Run in order, cheapest and most decisive first.

1. **Same name?** (the name gate, `name_gate.py`). Claimed name = the header display name if it has two or
   more tokens, else the email local part. With two tokens, the first name must match (exact,
   known nickname, or a prefix of at least 5 characters) AND the surname must match. The
   surname is the last token by position, after stripping credentials like MBA or CPA. Role
   mailboxes (`info@`, `sales@`) go to review.
2. **Same company?** (the company gate, `company_match.py`). Resolve the email domain to a company and look for
   it on ANY position, current or past, using normalised containment. If that fails, resolve
   the parent or acquirer domain and try again. If that fails, match the raw domain root
   (dead domains). A company match alone only proves "someone at that company".
3. **There at that time?** (the tenure gate, `tenure_gate.py`). Needs the address's real usage window from the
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
