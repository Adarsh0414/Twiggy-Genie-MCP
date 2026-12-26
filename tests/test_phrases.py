import pytest
from app.agent import BARE_YES, NO, YES, stated_limits


@pytest.mark.parametrize("text", ["I'm non-vegetarian", "non veg please", "non-veg biryani", "I am not a vegetarian"])
def test_non_veg_is_not_veg(text):
    assert stated_limits([text])[0] is None


def test_veg_still_detected():
    assert stated_limits(["I'm vegetarian"])[0] == "veg"
    assert stated_limits(["pure veg only"])[0] == "veg"


@pytest.mark.parametrize("text,found", [
    ("I'm allergic to peanuts and soy", ["peanut", "soy"]),
    ("no peanuts or dairy", ["dairy", "peanut"]),
    ("without egg, gluten and soy", ["egg", "gluten", "soy"]),
    ("I can't eat gluten", ["gluten"]),
    ("mujhe peanut se allergy hai", ["peanut"]),
    ("no cashews", ["tree_nut"]),
    ("something spicy", []),
])
def test_allergen_lists(text, found):
    assert stated_limits([text])[1] == found


@pytest.mark.parametrize("text", ["yes", "Yes, go ahead", "yes please place the order", "haan kar do", "confirm"])
def test_approvals(text):
    assert YES.match(text)


@pytest.mark.parametrize("text", ["ok", "yes but make it two", "go ahead and add naan", "don't place it"])
def test_not_approvals(text):
    assert not YES.match(text) and not BARE_YES.match(text)


def test_refusal_is_whole_message():
    assert NO.match("no thanks") and NO.match("cancel the order")
    assert not NO.match("no peanuts please, change it")


@pytest.mark.parametrize("text,found", [
    ("I'm allergic to seafood", ["shellfish"]), ("allergic to prawns", ["shellfish"]),
    ("wheat allergy", ["gluten"]), ("I am lactose intolerant", ["dairy"]),
    ("I don't eat egg", ["egg"]), ("I have an allergy to soy and wheat", ["gluten", "soy"]),
])
def test_more_allergy_wording(text, found):
    assert stated_limits([text])[1] == found


def test_no_meat_means_veg():
    assert stated_limits(["I don't eat meat"])[0] == "veg"
