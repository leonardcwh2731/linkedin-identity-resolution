from identity_resolution.mining import FixtureMiner, mine_contact, parse_last_json_object

MSGS = ["Thanks for the call.\n\nPriya Das\nHead of Production | Acme Studio"]


def answer(**over):
    base = {
        "full_name": {"value": "Priya Das", "quote": "Priya Das"},
        "job_title": {"value": "Head of Production", "quote": "Head of Production | Acme Studio"},
        "company": {"value": "Acme Studio", "quote": "Head of Production | Acme Studio"},
    }
    base.update(over)
    return base


def run(ans):
    return mine_contact("p@acme.example.com", MSGS, FixtureMiner({"p@acme.example.com": ans}))


def test_all_three_quoted_fields_import():
    assert run(answer()).importable


def test_invented_field_is_dropped():
    mc = run(answer(job_title={"value": "CMO", "quote": "CMO"}))
    assert not mc.importable and "quote not found" in mc.dropped["job_title"]


def test_value_must_sit_inside_its_quote():
    mc = run(answer(company={"value": "Globex", "quote": "Head of Production | Acme Studio"}))
    assert "company" in mc.dropped


def test_missing_title_blocks_import():
    mc = run(answer(job_title={"value": "", "quote": ""}))
    assert not mc.importable and mc.dropped["job_title"] == "not stated"


def test_parse_last_json_object_takes_the_reconsidered_answer():
    reply = 'First: {"a": 1}. Wait, let me reconsider. {"a": 2, "b": {"c": 3}}'
    assert parse_last_json_object(reply) == {"a": 2, "b": {"c": 3}}
