"""Generate the synthetic fixtures in data/sample/.

Every person, company, address and URL here is invented. Names come from Faker
with a fixed seed; companies are made up; addresses use example.com subdomains.
The scenarios are hand-built to reproduce the traps the pipeline must survive.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from faker import Faker

OUT = Path(__file__).resolve().parent.parent / "data" / "sample"
CLIENT = "client@example.com"

fake = Faker("en_US")
Faker.seed(3307)


def person() -> tuple:
    """A (first, last) pair with plain ASCII letters and a unique surname."""
    while True:
        first, last = fake.first_name(), fake.last_name()
        if first.isalpha() and last.isalpha() and last not in _used:
            _used.add(last)
            return first, last


_used: set = set()


def slug(first: str, last: str, suffix: str = "") -> str:
    # "demo-" prefix: these slugs must never point at a real profile.
    base = "demo-" + re.sub(r"[^a-z0-9]+", "-", f"{first} {last}".lower()).strip("-")
    return f"{base}-{suffix}" if suffix else base


def url(s: str) -> str:
    return f"https://www.linkedin.com/in/{s}"


def dom(root: str) -> str:
    return f"{root}.example.com"


def pos(company: str, title: str, start, end=None) -> dict:
    return {"company": company, "title": title, "start": start, "end": end}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    profiles, reverse, search, mailbox, scenarios = [], {}, {}, {}, []
    corr, mined = {}, {}
    member = iter(range(41000, 49999, 7))

    def add_profile(first, last, s, positions, headline="", aliases=()):
        p = {
            "url": url(s), "full_name": f"{first} {last}", "member_id": f"m{next(member)}",
            "username": s, "headline": headline, "positions": positions,
            "aliases": [url(a) for a in aliases],
        }
        profiles.append(p)
        return p

    domains = {
        dom("northwind"): "Northwind Studio",
        dom("larkspur"): "Larkspur Labs",
        dom("bluebird"): "Bluebird Media Co",
        dom("pinecone"): "Pinecone Partners",
        dom("meridianfilms"): "Meridian Films Collective",
        dom("harborvine"): "Harbor & Vine",
        dom("cobaltworks"): "Cobalt Works",
        dom("saltmarsh"): "Saltmarsh Design",
        dom("tidewater"): "Tidewater Creative",
        dom("orchard"): "Orchard Lane Agency",
    }
    parents = {dom("meridianfilms"): dom("harborvine")}

    # A: clean match via reverse lookup
    f, ln = person()
    email = f"{f}.{ln}@{dom('northwind')}".lower()
    p = add_profile(f, ln, slug(f, ln), [pos("Northwind Studio", "Head of Brand", "2019-04-01")])
    reverse[email] = [p["url"]]
    mailbox[email] = ["2023-02-10", "2025-08-14"]
    scenarios.append({"email": email, "display_name": f"{f} {ln}", "case": "clean match"})

    # B: namesake co-founder at the same company, caught by the name gate
    f, ln = person()
    _, ln2 = person()
    email = f"{f}.{ln}@{dom('larkspur')}".lower()
    cofounder = add_profile(f, ln2, slug(f, ln2),
                            [pos("Larkspur Labs", "Co-founder", "2016-01-01")],
                            headline="Co-founder at Larkspur Labs")
    real = add_profile(f, ln, slug(f, ln, "b2"), [
        pos("Saltmarsh Design", "Creative Director", "2024-03-01"),
        pos("Larkspur Labs", "Senior Producer", "2019-06-01", "2024-02-28"),
    ])
    reverse[email] = [cofounder["url"]]
    search[f'"{f} {ln}" {email} LinkedIn'] = [
        "https://jobs.example.com/listing/123", real["url"],
    ]
    mailbox[email] = ["2020-05-02", "2023-11-30"]
    scenarios.append({"email": email, "display_name": f"{f} {ln}",
                      "case": "namesake co-founder at the same company"})

    # C: address used early 2024; a later hire with the same first name, caught by tenure
    f, ln = person()
    _, ln2 = person()
    email = f"{f}@{dom('bluebird')}".lower()
    later_hire = add_profile(f, ln2, slug(f, ln2), [
        pos("Bluebird Media Co", "Account Director", "2025-11-01"),
        pos("Cobalt Works", "Account Manager", "2022-09-01", "2025-10-31"),
    ])
    real = add_profile(f, ln, slug(f, ln, "c3"), [
        pos("Tidewater Creative", "Producer", "2024-07-01"),
        pos("Bluebird Media Co", "Associate Producer", "2021-02-01", "2024-06-30"),
    ])
    reverse[email] = [later_hire["url"]]
    search[f"{email} LinkedIn"] = [real["url"]]
    mailbox[email] = ["2024-01-08", "2024-03-21"]
    scenarios.append({"email": email, "display_name": None,
                      "case": "old address, later hire with the same first name"})

    # D: nothing from reverse lookup or profile search; post-author URL finds them
    f, ln = person()
    email = f"{f[0]}{ln}@{dom('pinecone')}".lower()
    p = add_profile(f, ln, slug(f, ln, "d4"),
                    [pos("Pinecone Partners", "Strategy Lead", "2020-01-01")])
    search[f'"{f} {ln}" {email} LinkedIn'] = ["https://news.example.com/pinecone-hires"]
    search[f'"{f} {ln}" site:linkedin.com/posts'] = [
        f"https://www.linkedin.com/posts/{slug(f, ln, 'd4')}_brand-launch-activity-7001",
    ]
    mailbox[email] = ["2022-04-04", "2025-01-15"]
    scenarios.append({"email": email, "display_name": f"{f} {ln}",
                      "case": "found only through a post author"})

    # D2: email search misses; name + resolved company finds them
    f, ln = person()
    email = f"{f}.{ln}@{dom('saltmarsh')}".lower()
    p = add_profile(f, ln, slug(f, ln, "s5"), [pos("Saltmarsh Design", "Design Director",
                                                  "2021-08-01")])
    search[f'"{f} {ln}" "Saltmarsh Design" LinkedIn'] = [p["url"]]
    mailbox[email] = ["2022-01-10", "2025-06-30"]
    scenarios.append({"email": email, "display_name": f"{f} {ln}",
                      "case": "found by name + resolved company"})

    # E: acquired company; profile lists the parent, not the old brand
    f, ln = person()
    email = f"{f}.{ln}@{dom('meridianfilms')}".lower()
    p = add_profile(f, ln, slug(f, ln), [pos("Harbor & Vine", "Executive Producer", "2017-05-01")])
    reverse[email] = [p["url"]]
    mailbox[email] = ["2019-09-09", "2021-12-01"]
    scenarios.append({"email": email, "display_name": f"{f} {ln}",
                      "case": "acquired brand, parent on the profile"})

    # F: dead domain that no longer resolves; the domain root still names the company
    f, ln = person()
    email = f"{f}.{ln}@{dom('quillfeather')}".lower()
    p = add_profile(f, ln, slug(f, ln), [
        pos("Orchard Lane Agency", "Copy Chief", "2023-01-01"),
        pos("Quillfeather Press", "Senior Writer", "2015-03-01", "2022-12-31"),
    ])
    reverse[email] = [p["url"]]
    mailbox[email] = ["2018-02-02", "2022-10-10"]
    scenarios.append({"email": email, "display_name": f"{f} {ln}",
                      "case": "dead domain, matched on domain root"})

    # G: shared inbox
    email = f"info@{dom('saltmarsh')}"
    scenarios.append({"email": email, "display_name": "Saltmarsh Design", "case": "role mailbox"})

    # H: role at the company has no start date -> tenure cannot reject
    f, ln = person()
    email = f"{f}.{ln}@{dom('cobaltworks')}".lower()
    p = add_profile(f, ln, slug(f, ln), [
        pos("Tidewater Creative", "Designer", "2023-05-01"),
        pos("Cobalt Works", "Junior Designer", None, None),
    ])
    reverse[email] = [p["url"]]
    mailbox[email] = ["2021-03-03", "2021-09-09"]
    scenarios.append({"email": email, "display_name": f"{f} {ln}",
                      "case": "missing dates, candidate kept"})

    # I, J, K: no profile anywhere -> contact mining
    for tag, kind in (("i", "complete"), ("j", "no_title"), ("k", "invented")):
        f, ln = person()
        email = f"{f}.{ln}@{dom('orchard')}".lower()
        if kind == "complete":
            _, ln2 = person()
            wrong = add_profile(f, ln2, slug(f, ln2, tag),
                                [pos("Cobalt Works", "Analyst", "2020-01-01")])
            reverse[email] = [wrong["url"]]
        sig = f"Thanks,\n{f} {ln}\nProduction Manager | Orchard Lane Agency"
        if kind == "no_title":
            sig = f"Thanks,\n{f}\nOrchard Lane Agency"
        corr[email] = [
            f"Hi, great to meet at the screening. Sending the call sheet now.\n\n{sig}",
            "Following up on the budget question from Tuesday.",
        ]
        answer = {
            "full_name": {"value": f"{f} {ln}", "quote": f"{f} {ln}"},
            "job_title": {"value": "Production Manager",
                          "quote": "Production Manager | Orchard Lane Agency"},
            "company": {"value": "Orchard Lane Agency",
                        "quote": "Production Manager | Orchard Lane Agency"},
        }
        if kind == "no_title":
            answer["full_name"] = {"value": f, "quote": f}
            answer["job_title"] = {"value": "", "quote": ""}
            answer["company"] = {"value": "Orchard Lane Agency", "quote": "Orchard Lane Agency"}
        if kind == "invented":
            answer["job_title"] = {"value": "VP of Marketing", "quote": "VP of Marketing"}
        mined[email] = answer
        mailbox[email] = ["2022-06-01", "2024-09-30"]
        scenarios.append({"email": email, "display_name": None,
                          "case": f"no profile, contact mining ({kind})"})

    # Roster rows for dedupe: one person stored three times under different URL spellings
    f, ln = person()
    s = slug(f, ln, "x9")
    roster = [
        {"linkedin_url": f"https://linkedin.com/in/{s}/", "full_name": f"{f} {ln}",
         "work_email": f"{f}.{ln}@{dom('tidewater')}".lower(), "job_title": "Producer"},
        {"linkedin_url": f"https://www.linkedin.com/in/{s}?trk=public", "full_name": f"{f} {ln}",
         "work_email": f"{f}.{ln}@{dom('tidewater')}".lower(),
         "previous_work_email": f"{f[0]}{ln}@{dom('cobaltworks')}".lower(),
         "job_title": "Producer", "company": "Tidewater Creative", "tier": "B"},
        {"linkedin_url": f"https://www.linkedin.com/in/{s}/en", "full_name": f"{f} {ln}",
         "work_email": f"{f}@{dom('orchard')}".lower()},
    ]
    for _ in range(3):
        a, b = person()
        roster.append({"linkedin_url": url(slug(a, b)), "full_name": f"{a} {b}",
                       "work_email": f"{a}.{b}@{dom('saltmarsh')}".lower()})

    # Stored contacts for the re-run: alias, substitution, namesake
    stored = []
    f, ln = person()
    alias_prof = add_profile(f, ln, slug(f, ln, "vanity"), [pos("Saltmarsh Design", "Art Director",
                             "2018-01-01")], aliases=[slug(f, ln, "8a1f20")])
    stored.append({"row": {
        "linkedin_url": url(slug(f, ln, "8a1f20")), "member_id": alias_prof["member_id"],
        "username": slug(f, ln, "8a1f20"), "full_name": f"{f} {ln}",
        "work_email": f"{f}.{ln}@{dom('saltmarsh')}".lower(), "do_not_contact": 0},
        "candidate_url": alias_prof["url"], "case": "vanity alias of the same member"})

    f, ln = person()
    better = add_profile(f, ln, slug(f, ln, "real"),
                         [pos("Northwind Studio", "Producer", "2018-03-01")])
    stored.append({"row": {
        "linkedin_url": url(slug(f, ln, "stale")), "member_id": "m40001",
        "username": slug(f, ln, "stale"), "full_name": f"{f} {ln}",
        "work_email": f"{f}.{ln}@{dom('northwind')}".lower(), "do_not_contact": 1,
        "important": 1, "last_suggested_at": "2026-03-12", "tier": "A",
        "notes": "Client asked not to contact."},
        "candidate_url": better["url"], "case": "stale wrong profile, verified correction"})

    f, ln = person()
    _, ln2 = person()
    namesake = add_profile(f, ln2, slug(f, ln2),
                           [pos("Pinecone Partners", "Co-founder", "2014-01-01")])
    stored.append({"row": {
        "linkedin_url": url(slug(f, ln, "n7")), "member_id": "m40002",
        "username": slug(f, ln, "n7"),
        "full_name": f"{f} {ln}", "work_email": f"{f}@{dom('pinecone')}".lower(),
        "do_not_contact": 0},
        "candidate_url": namesake["url"], "case": "namesake proposed as a correction"})

    files = {
        "profiles.json": profiles,
        "reverse_lookup.json": reverse,
        "search_results.json": search,
        "companies.json": {"domains": domains, "parents": parents},
        "mailbox.json": mailbox,
        "scenarios.json": scenarios,
        "correspondence.json": corr,
        "mined_answers.json": mined,
        "roster.json": roster,
        "stored_contacts.json": {"client": CLIENT, "contacts": stored},
    }
    for name, data in files.items():
        (OUT / name).write_text(json.dumps(data, indent=2) + "\n")
    print(f"wrote {len(files)} files to {OUT}")


if __name__ == "__main__":
    main()
