# LinkedIn Identity Resolution: turn an email address into the right person's profile

> Part of Relationship Digest, a system I built and run in production for B2B creative agencies. See the [hub repo](https://github.com/leonardcwh2731/relationship-digest).

![CI](https://github.com/leonardcwh2731/linkedin-identity-resolution/actions/workflows/ci.yml/badge.svg)

## The problem

An email address in an agency founder's inbox does not say who that person is today. To know
their current role and company you need their LinkedIn profile. Lookup tools answer
confidently and are often wrong: a company match only proves "someone at that company", one
person can sit under several profile URLs, and an old address can match someone who was hired
after it stopped being used. A wrong match means the client emails a stranger.

## What this does

- Runs a discovery waterfall (reverse email lookup, then profile search, then post-author
  extraction) and keeps the first candidate that **verifies**, not the first one found.
- Verifies each candidate with three gates: name, company (any current or past position,
  with parent-company and domain-root fallbacks), and tenure (dates must fit the address's
  real usage).
- Decides whether a new URL for a stored contact is an alias, a real correction, or a
  namesake, using the stable member id, never the URL.
- Re-keys a contact safely, so do-not-contact flags and suggestion history survive.
- Falls back to mining the correspondence when no profile exists, importing only identities
  where name, title and company are all found, each backed by a quote from real mail.

## How it works

```mermaid
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%
flowchart LR
    E["Email<br/>address"] --> S1["Look up by<br/>email<br/>(FindyMail)"]
    S1 --> V1{"Passes the<br/>3 checks?"}
    V1 -->|"no"| S2["Email + name<br/>search<br/>(Serper)"]
    S2 --> V2{"Passes the<br/>3 checks?"}
    V2 -->|"no"| S3["Company +<br/>name search<br/>(Serper)"]
    S3 --> V3{"Passes the<br/>3 checks?"}
    V3 -->|"no"| S4["Find a post<br/>they wrote<br/>(Serper)"]
    S4 --> V4{"Passes the<br/>3 checks?"}
    V4 -->|"no"| M["Read their<br/>emails<br/>(Claude)"]
    V1 & V2 & V3 & V4 -->|"yes"| OK["Profile<br/>confirmed"]
    V1 & V2 & V3 & V4 -.->|"runs"| G
    subgraph G["The 3 checks"]
      N{"Same<br/>name?"} --> C{"Same<br/>company?"} --> T{"There at<br/>that time?"}
    end
```

1. **Shared inboxes** such as info@ or sales@ name nobody, so the address alone can never pass the name check. In production such an address is confirmed only when the email header carries a matching full name. The demo simplifies this and marks shared inboxes "needs review" before any lookup.
2. **Four lookups, in order:** look up the address directly (FindyMail), search Google for the email address, with the person's name from the email header when there is one (Serper), search for the name plus the company the email's domain belongs to (Serper), then search for a LinkedIn post the person wrote and read the author from it (Serper). Each profile found is fetched once (RapidAPI) and checked. The walk stops at the first profile that passes, not the first one found.
3. **Same name?** Titles and letters like MBA are removed first. A name read from the address alone passes if the first name or the surname matches (exactly, as a known nickname, or by a shared start of 5+ letters). A full name from the email header must match on both first name and surname. The demo simplifies this and asks for both whenever the address splits into two names.
4. **Same company?** The company behind the email address must appear somewhere in the person's work history. If not, Claude reads search results to find a parent company or buyer and the check is tried again. If the company's website is gone, the address itself is compared with the job history.
5. **There at that time?** A profile is turned away only when every role at that company falls outside the months the address was really used (with 60 days of slack) and the profile shows another employer then.
6. **Read their emails (Claude).** When no profile passes, Claude reads the email threads and proposes a name, job title and company, each with a quote. A field with no quote is dropped, and the name must be one the address itself carries. A contact is added only when all three fields survive. The demo checks the quotes more strictly: each must appear word for word in the emails.

More detail in [docs/architecture.md](docs/architecture.md).

## Results in production

- The name gate caught a company's co-founder who shared a contact's first name and passed
  the company check. Without it, the contact's history would have moved onto a stranger.
- The tenure gate caught an address used in early 2024 that matched a person who joined the
  company in late 2025.
- Job titles appear in correspondence only about 33% of the time, so contact mining imports
  few contacts. That is the intended trade: no blank or guessed titles.

## Run it in 2 minutes

```bash
pip install -e .
python scripts/make_sample_data.py   # optional: regenerate fixtures
python examples/run_demo.py
```

No API keys needed. All data is synthetic (Faker, fixed seed, `example.com` addresses).
Sample output (trimmed):

```
todd.bryan@larkspur.example.com  [namesake co-founder at the same company]
   findymail_reverse: https://www.linkedin.com/in/demo-todd-gates -> rejected (name gate: surname differs (bryan vs gates))
   serper_email: https://www.linkedin.com/in/demo-todd-bryan-b2 -> verified (first name and surname match; Larkspur Labs via domain_company)
   RESULT: VERIFIED  Todd Bryan via serper_email/domain_company

andrew@bluebird.example.com  [old address, later hire with the same first name]
   findymail_reverse: https://www.linkedin.com/in/demo-andrew-pratt -> rejected (tenure gate: address last used 2024-03-21, when the profile shows Cobalt Works; role at Bluebird Media Co began 2025-11-01)
   serper_email: https://www.linkedin.com/in/demo-andrew-fuentes-c3 -> verified (first name only (weak); Bluebird Media Co via domain_company)
   RESULT: VERIFIED  Andrew Fuentes via serper_email/domain_company

emily.hughes@saltmarsh.example.com  [found by name + resolved company]
   serper_name_company: https://www.linkedin.com/in/demo-emily-hughes-s5 -> verified (first name and surname match; Saltmarsh Design via domain_company)
   RESULT: VERIFIED  Emily Hughes via serper_name_company/domain_company

jason.thomas@meridianfilms.example.com  [acquired brand, parent on the profile]
   findymail_reverse: https://www.linkedin.com/in/demo-jason-thomas -> verified (first name and surname match; Harbor & Vine via parent_company)
   RESULT: VERIFIED  Jason Thomas via findymail_reverse/parent_company

=== 4. Re-run on stored contacts: alias, correction or namesake ===

Alicia Wang  [stale wrong profile, verified correction]
   candidate https://www.linkedin.com/in/demo-alicia-wang-real -> substitute: different member, verified, one name contains the other
   re-keyed. do_not_contact=1 important=1 tier=A suggestions=1 old row gone=True

Lori Patel  [namesake proposed as a correction]
   candidate https://www.linkedin.com/in/demo-lori-hunter -> namesake_not_a_correction: verified at the same company but a different person: surnames differ (patel vs hunter)
   left unchanged

=== Demo summary (synthetic data) ===
addresses: 12 | verified: 8 | needs review: 1 | unresolved: 3
wrong candidates rejected: name gate 2, tenure gate 1
mined contacts imported: 1 of 3
```

Run the tests with `pytest -q`.

## Design decisions

- **Verify before keeping.** More profile fetches per address, but a cheap early source can't
  lock in a wrong answer. ([decision 1](docs/decisions.md#1-first-candidate-that-verifies-wins-not-first-hit))
- **Tenure gate needs proof.** It rejects only with dates showing the person was elsewhere;
  sparse profiles keep their candidate. Fewer false rejections, some misses.
  ([decision 3](docs/decisions.md#3-the-tenure-gate-needs-proof-not-a-hunch))
- **Re-key by copy, repoint, delete last.** A failure can leave a visible duplicate, never a
  lost do-not-contact flag. ([decision 5](docs/decisions.md#5-re-key-by-copy-then-repoint-delete-last))

## What I'd do next

- Score candidates instead of pass/fail, so a near-miss can go to a review queue with the
  reason attached.
- Learn the nickname table from verified matches instead of keeping a fixed list.
- Re-check verified profiles on a schedule, since people change jobs and the tenure window
  moves.

## Stack

Python 3.9+, standard library only at runtime. Production tools, each behind a Protocol with a
fixture mock (the default) and a real adapter in `src/identity_resolution/adapters/`:
FindyMail (reverse email lookup), Serper.dev (Google search), RapidAPI
Professional Network Data API (profiles and company-by-domain), Anthropic Claude (parent-company
fallback, contact mining) and the Gmail REST API (address usage window, threads). Production
storage is Supabase Postgres; this repo uses SQLite. pytest, ruff, gitleaks.
