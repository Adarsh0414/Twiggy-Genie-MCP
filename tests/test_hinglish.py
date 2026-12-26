import pytest
from app.agent import NO, YES, stated_budget, stated_limits


@pytest.mark.parametrize("text", ["300 ke andar kuch teekha", "300 rupees se kam", "300 tak khana"])
def test_budget(text):
    assert stated_budget(text) == (True, 300)


def test_time_is_not_money():
    assert stated_budget("60 minute tak aa jaye") == (False, None)


@pytest.mark.parametrize("text", ["peanut mat daalna", "bina peanut ke", "peanut nahi chahiye", "peanut ke bina"])
def test_allergen(text):
    assert stated_limits([text])[1] == ["peanut"]


def test_diet():
    assert stated_limits(["main shakahari hoon"])[0] == "veg"
    assert stated_limits(["non veg nahi chahiye"])[0] == "veg"
    assert stated_limits(["non veg chahiye"])[0] is None


def test_approval_and_refusal():
    assert YES.match("haan order kar do") and YES.match("theek hai order kar do")
    assert NO.match("nahi chahiye") and NO.match("rehne do")
    assert not YES.match("haan par do kar do")
