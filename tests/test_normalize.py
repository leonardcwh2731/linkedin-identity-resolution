from identity_resolution.normalize import (
    author_slug_from_post,
    canonical_slug,
    company_core,
    name_tokens,
)


def test_canonical_slug_ignores_url_spelling():
    forms = [
        "https://linkedin.com/in/Jo-Park/",
        "https://www.linkedin.com/in/jo-park?trk=x",
        "https://www.linkedin.com/in/jo-park/en",
    ]
    assert {canonical_slug(f) for f in forms} == {"jo-park"}


def test_post_url_yields_author_slug():
    url = "https://www.linkedin.com/posts/jo-park-4b2_launch-day-activity-700123"
    assert author_slug_from_post(url) == "jo-park-4b2"
    assert author_slug_from_post("https://www.linkedin.com/in/jo-park") == ""


def test_name_tokens_strip_credentials_and_keep_order():
    assert name_tokens("Dana R. Whitfield, MBA") == ["dana", "whitfield"]
    assert name_tokens("José Núñez Jr.") == ["jose", "nunez"]


def test_company_core_drops_generic_words():
    assert company_core("The Larkspur Group, Inc.") == "larkspur"
