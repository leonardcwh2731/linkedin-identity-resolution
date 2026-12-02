"""End-to-end demo on synthetic fixtures. No network, no keys.

Run: python examples/run_demo.py
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from identity_resolution.adapters import build_world
from identity_resolution.dedupe import dedupe_rows
from identity_resolution.mining import FixtureMiner, mine_contact
from identity_resolution.same_person import ALIAS, SUBSTITUTE, classify_change
from identity_resolution.store import ContactStore, RekeyError, make_pk
from identity_resolution.verify import verify_candidate
from identity_resolution.waterfall import build_stages, resolve

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample"


def load(name: str):
    return json.loads((SAMPLE / name).read_text())


def section(title: str) -> None:
    print(f"\n=== {title} ===")


def main() -> None:
    world = build_world("mock", SAMPLE)  # "live" wires FindyMail, Serper, RapidAPI, Claude, Gmail
    stages = build_stages(world, world, world)
    corr, miner = load("correspondence.json"), FixtureMiner(load("mined_answers.json"))

    section("1. Discovery waterfall (first candidate that VERIFIES wins)")
    outcomes: Counter = Counter()
    rejected_by: Counter = Counter()
    unresolved = []
    for sc in load("scenarios.json"):
        res = resolve(sc["email"], stages, world, world, mailbox=world,
                      display_name=sc["display_name"])
        outcomes[res.status] += 1
        for a in res.attempts:
            if a.verdict.status == "rejected" and ":" in a.verdict.reason:
                rejected_by[a.verdict.reason.split(":")[0]] += 1
        found = f"{res.profile.full_name} via {res.stage}/{res.method}" if res.profile else "-"
        print(f"\n{sc['email']}  [{sc['case']}]")
        for line in res.trace():
            print(f"   {line}")
        print(f"   RESULT: {res.status.upper()}  {found}")
        if res.status == "unresolved":
            unresolved.append(sc["email"])

    section("2. Contact mining for addresses with no verified profile")
    imported = 0
    for email in unresolved:
        mc = mine_contact(email, corr.get(email, []), miner)
        kept = ", ".join(f"{k}='{v.value}'" for k, v in mc.fields.items()) or "nothing"
        drop = ", ".join(f"{k} ({why})" for k, why in mc.dropped.items()) or "none"
        verdict = "IMPORT" if mc.importable else "SKIP"
        imported += mc.importable
        print(f"{email}\n   kept: {kept}\n   dropped: {drop}\n   -> {verdict}")

    section("3. Dedupe by canonical slug")
    roster = load("roster.json")
    kept, removed = dedupe_rows(roster)
    print(f"{len(roster)} rows in, {len(kept)} kept, {len(removed)} merged away")
    for row in kept:
        if row.get("alternate_email"):
            print(f"   {row['full_name']}: primary {row['work_email']}, "
                  f"previous {row.get('previous_work_email') or '-'}")
            print(f"      alternate: {row['alternate_email']}")

    section("4. Re-run on stored contacts: alias, correction or namesake")
    stored = load("stored_contacts.json")
    client = stored["client"]
    db = ContactStore()
    for item in stored["contacts"]:
        row = dict(item["row"], client=client)
        row["pk"] = make_pk(row["linkedin_url"], client)
        db.insert(row)
        db.add_child("suggestion_log", row["pk"], sent_on="2026-03-12")
        db.add_child("signal_use", row["pk"], hook="job_change")

        cand = world.fetch(item["candidate_url"])
        verdict = verify_candidate(cand, row["work_email"], world)
        action, why = classify_change(row, cand, verdict.ok)
        print(f"\n{row['full_name']}  [{item['case']}]")
        print(f"   candidate {cand.url} -> {action}: {why}")
        if action == ALIAS:
            db.refresh_alias(row["pk"], cand)
            print(f"   refreshed URL in place; pk unchanged ({db.get(row['pk']) is not None})")
        elif action == SUBSTITUTE:
            try:
                new_pk = db.rekey(row["pk"], cand)
            except RekeyError as exc:
                print(f"   re-key refused: {exc}")
                continue
            new = db.get(new_pk)
            print(f"   re-keyed. do_not_contact={new['do_not_contact']} "
                  f"important={new['important']} tier={new['tier']} "
                  f"suggestions={db.child_count('suggestion_log', new_pk)} "
                  f"old row gone={db.get(row['pk']) is None}")
        else:
            print("   left unchanged")

    section("Demo summary (synthetic data)")
    total = sum(outcomes.values())
    print(f"addresses: {total} | verified: {outcomes['verified']} | "
          f"needs review: {outcomes['needs_review']} | unresolved: {outcomes['unresolved']}")
    gates = ", ".join(f"{k} {v}" for k, v in sorted(rejected_by.items()))
    print(f"wrong candidates rejected: {gates}")
    print(f"mined contacts imported: {imported} of {len(unresolved)}")
    print(f"API calls (mock): {dict(world.calls)}")


if __name__ == "__main__":
    main()
