import pytest

from identity_resolution.name_gate import check_name, names_agree


@pytest.mark.parametrize(
    "email,profile,display",
    [
        ("jo.park@acme.example.com", "Jo Park", None),
        ("kate.lin@acme.example.com", "Katherine Lin", None),          # nickname
        ("chris.vale@acme.example.com", "Christopher Vale", None),     # 5-char prefix
        ("jpark@acme.example.com", "Jo Park", None),                   # initial + surname
        ("x@acme.example.com", "Tara Seal, CPA", "Tara Seal"),         # display name, suffix
        ("ana.okaforreyes@acme.example.com", "Ana Okafor Reyes", None),  # glued compound
    ],
)
def test_name_gate_passes_real_variation(email, profile, display):
    assert check_name(email, profile, display)[0] == "pass"


def test_namesake_with_same_first_name_fails_on_surname():
    status, why = check_name("nina.lopezvale@acme.example.com", "Nina Amaro")
    assert status == "fail" and "surname" in why


def test_surname_is_last_token_by_position_not_longest():
    # The given name is the longest token here; reading the longest would compare "christina".
    assert check_name("christina.ito@acme.example.com", "Christina Ito")[0] == "pass"
    assert check_name("christina.ito@acme.example.com", "Christina Moss")[0] == "fail"


def test_short_prefix_is_not_enough():
    assert check_name("al.moss@acme.example.com", "Alexander Moss")[0] == "fail"


def test_role_mailbox_needs_review():
    assert check_name("info@acme.example.com", "Jo Park")[0] == "review"


def test_names_agree_refuses_different_surname():
    assert names_agree("Nina Lopez Vale", "Nina Vale")[0] is True
    assert names_agree("Kate Lin", "Katherine Lin")[0] is True
    assert names_agree("Nina Lopez Vale", "Nina Amaro")[0] is False
