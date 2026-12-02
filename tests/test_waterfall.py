import json

from identity_resolution.providers import FixtureWorld
from identity_resolution.waterfall import build_stages, resolve


def _run(sample_dir):
    world = FixtureWorld(sample_dir)
    stages = build_stages(world, world, world)
    scenarios = json.loads((sample_dir / "scenarios.json").read_text())
    return {
        s["case"]: resolve(s["email"], stages, world, world, mailbox=world,
                           display_name=s["display_name"])
        for s in scenarios
    }


def test_unverified_stage_falls_through_to_next(sample_dir):
    res = _run(sample_dir)["namesake co-founder at the same company"]
    assert res.status == "verified" and res.stage == "serper_email"
    assert res.attempts[0].verdict.status == "rejected"


def test_tenure_trap_resolves_to_the_earlier_person(sample_dir):
    res = _run(sample_dir)["old address, later hire with the same first name"]
    assert res.status == "verified"
    assert "tenure gate" in res.attempts[0].verdict.reason
    assert any(p.company.startswith("Bluebird") and p.end for p in res.profile.positions)


def test_post_author_stage(sample_dir):
    res = _run(sample_dir)["found only through a post author"]
    assert res.stage == "serper_post_author" and res.status == "verified"


def test_role_mailbox_and_unresolved(sample_dir):
    out = _run(sample_dir)
    assert out["role mailbox"].status == "needs_review"
    assert out["no profile, contact mining (complete)"].status == "unresolved"


def test_first_verified_candidate_stops_the_walk():
    class Src:
        def __init__(self):
            self.asked = []

        def lookup(self, email):
            return ["https://www.linkedin.com/in/demo-a"]

        def search(self, q):
            self.asked.append(q)
            return []

    from conftest import Resolver, make_profile

    class Fetch:
        def fetch(self, url):
            return make_profile("Jo Park", ("Acme Studio", "X", "2020-01-01", None))

    src = Src()
    res = resolve("jo.park@acme.example.com", build_stages(src, src), Fetch(),
                  Resolver({"acme.example.com": "Acme Studio"}))
    assert res.status == "verified" and src.asked == []
