from conftest import d, make_profile

from identity_resolution.company_match import match_company
from identity_resolution.models import UsageWindow
from identity_resolution.tenure_gate import check_tenure
from identity_resolution.verify import verify_candidate


def test_company_matches_past_position(resolver):
    p = make_profile("Jo Park", ("Globex Media", "VP", "2024-01-01", None),
                     ("Acme Studio", "Producer", "2018-01-01", "2023-12-31"))
    hit, method = match_company("acme.example.com", p.positions, resolver)
    assert hit.company == "Acme Studio" and method == "domain_company"


def test_parent_fallback_for_acquired_brand(resolver):
    p = make_profile("Jo Park", ("Parent & Co", "EP", "2015-01-01", None))
    assert match_company("oldbrand.example.com", p.positions, resolver)[1] == "parent_company"


def test_domain_root_for_dead_domain(resolver):
    p = make_profile("Jo Park", ("Quillfeather Press", "Writer", "2015-01-01", "2020-01-01"))
    assert match_company("quillfeather.example.com", p.positions, resolver)[1] == "domain_root"


def test_company_not_on_profile_rejects(resolver):
    p = make_profile("Jo Park", ("Globex Media", "VP", "2020-01-01", None))
    v = verify_candidate(p, "jo.park@acme.example.com", resolver)
    assert v.status == "rejected" and "company gate" in v.reason


def test_namesake_cofounder_passes_company_but_fails_name(resolver):
    cofounder = make_profile("Nina Amaro", ("Acme Studio", "Co-founder", "2010-01-01", None))
    v = verify_candidate(cofounder, "nina.vale@acme.example.com", resolver)
    assert v.status == "rejected" and v.reason.startswith("name gate")


def test_later_hire_rejected_by_tenure(resolver):
    hire = make_profile("Sam Reed", ("Acme Studio", "Director", "2025-11-01", None),
                        ("Globex Media", "Manager", "2021-01-01", "2025-10-31"))
    window = UsageWindow(d("2024-01-05"), d("2024-03-20"))
    v = verify_candidate(hire, "sam@acme.example.com", resolver, window=window)
    assert v.status == "rejected" and "tenure gate" in v.reason


def test_tenure_needs_an_alibi_to_reject():
    hire = make_profile("Sam Reed", ("Acme Studio", "Director", "2025-11-01", None))
    window = UsageWindow(d("2024-01-05"), d("2024-03-20"))
    ok, why = check_tenure(hire.positions, hire.positions, window)
    assert ok is None and "no other employer" in why


def test_missing_start_date_keeps_candidate(resolver):
    p = make_profile("Sam Reed", ("Acme Studio", "Designer", None, None))
    window = UsageWindow(d("2021-01-01"), d("2021-06-01"))
    assert verify_candidate(p, "sam.reed@acme.example.com", resolver, window=window).ok


def test_grace_period_covers_a_role_starting_just_after_last_use():
    p = make_profile("Sam Reed", ("Acme Studio", "Lead", "2024-05-01", None),
                     ("Globex Media", "Manager", "2020-01-01", "2024-04-30"))
    window = UsageWindow(d("2024-02-01"), d("2024-04-01"))  # 30 days before the start
    assert check_tenure(p.positions[:1], p.positions, window)[0] is True
