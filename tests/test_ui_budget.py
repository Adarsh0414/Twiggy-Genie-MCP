"""Browser checks: Profile order limit, New chat, refresh, cart labels and the login photographs."""
import os
from pathlib import Path

import pytest
from playwright import sync_api as sync

from test_auth import client  # noqa: F401
from test_cart import lunchtime  # noqa: F401
from test_ui import AUDIT, chromium, site  # noqa: F401

PASSWORD = "long-password"
SHOTS = Path(os.getenv("UI_SHOTS", Path(__file__).resolve().parents[1] / "docs/screenshots")) / "budget"
SIZES = [(1440, 900), (1366, 768), (768, 1024), (390, 844), (360, 800)]


def shot(page, name):
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.wait_for_timeout(200)
    page.screenshot(path=SHOTS / f"{name}.jpg", type="jpeg", quality=80)


@pytest.mark.parametrize("width,height", SIZES)
def test_login_photographs(site, chromium, width, height):
    url, _ = site
    context = chromium.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
    page = context.new_page()
    seen = []
    page.on("request", lambda r: seen.append(r.url))
    page.goto(url + "/#/login")
    images = page.locator(".feast img")
    sync.expect(images).to_have_count(3)
    page.wait_for_function("[...document.querySelectorAll('.feast img')].every(i => i.complete && i.naturalWidth)")
    for i in range(3):
        box = images.nth(i).bounding_box()
        assert images.nth(i).is_visible() and box["y"] < height
        assert images.nth(i).evaluate("e => getComputedStyle(e).opacity") == "1"
        # Nothing is painted over the middle of the photograph.
        assert images.nth(i).evaluate("""e => { const r = e.parentElement.getBoundingClientRect()
            return e.parentElement.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)) }""")
    assert not [u for u in seen if not u.startswith(url) and not u.startswith("data:")], "external requests"
    assert page.evaluate(AUDIT) == []
    email = page.get_by_label("Email").bounding_box()
    assert email["y"] + email["height"] <= height, "email field needs scrolling"
    if width > 860:
        # The tilted Genie bleeds off the panel on purpose; the headline must still be fully on screen.
        words = page.locator(".headline").bounding_box()
        assert words["y"] + words["height"] <= height
    shot(page, f"login-{width}x{height}")
    context.close()


@pytest.mark.parametrize("width,height", [(1440, 900), (390, 844)])
def test_order_limit_new_chat_and_refresh(site, chromium, width, height):
    url, _ = site
    context = chromium.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
    page = context.new_page()
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    email = f"limit-{width}@example.com"
    page.request.post(url + "/api/auth/signup", data={"email": email, "password": PASSWORD, "city": "Bengaluru",
                      "diet": "nonveg", "address_line": "12 MG Road", "display_name": "Asha"})
    page.goto(url + "/#/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password", exact=True).fill(PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    page.get_by_role("heading", level=1, name="Hungry").wait_for()

    def cart():
        token = page.evaluate("sessionStorage.getItem('t')")
        return page.request.get(url + "/api/cart", headers={"Authorization": f"Bearer {token}"}).json()

    page.goto(url + "/#/profile")
    region = page.get_by_role("region", name="Order spending limit")
    sync.expect(region).to_contain_text("No profile order limit")
    region.get_by_role("button", name="Edit order spending limit").click()
    sync.expect(region.get_by_label("Maximum per order (₹)")).to_have_count(0)
    region.get_by_text("Set a maximum order amount").click()
    amount = region.get_by_label("Maximum per order (₹)")
    sync.expect(amount).to_have_value("")  # nothing pre-filled, so never a hidden ₹300
    amount.fill("1000")
    region.get_by_role("button", name="Save changes").click()
    sync.expect(region).to_contain_text("Enabled — ₹1,000 per order")
    region.get_by_role("button", name="Edit order spending limit").click()
    amount.fill("2500")
    region.get_by_role("button", name="Cancel").click()
    sync.expect(region).to_contain_text("Enabled — ₹1,000 per order")
    region.scroll_into_view_if_needed()
    shot(page, f"profile-limit-{width}")
    assert page.evaluate(AUDIT) == []

    page.goto(url + "/#/chat")
    box = page.get_by_label("Your message")
    box.fill("keep this order below ₹300")
    page.get_by_role("button", name="Send").click()
    page.get_by_text("Order limit now: ₹300 (this chat’s budget)").wait_for()
    page.reload()  # same conversation, same budget
    page.get_by_text("Order limit now: ₹300 (this chat’s budget)").wait_for()
    assert cart()["chat_budget"] == 300

    dish = next(d for r in page.request.get(url + "/api/browse", headers={
        "Authorization": f"Bearer {page.evaluate('sessionStorage.getItem(`t`)')}"}).json()["restaurants"]
        if r["is_orderable"] for d in r["dishes"] if 100 <= d["price"] <= 250)
    page.request.post(url + "/api/cart/items", data={"dish_id": dish["dish_id"], "quantity": 1},
                      headers={"Authorization": f"Bearer {page.evaluate('sessionStorage.getItem(`t`)')}"})
    page.reload()

    def open_cart():
        if width >= 1181:
            return page.locator(".rail")
        page.locator(".viewcart").click()
        return page.locator("dialog.sheet-dialog")

    panel = open_cart()
    limits = panel.get_by_role("group", name="Order limits")
    for text in ("Profile order limit: ₹1,000", "This chat’s budget: ₹300", "The lower limit, ₹300, is enforced."):
        sync.expect(limits).to_contain_text(text)
    assert "usual budget" not in panel.inner_text()
    shot(page, f"cart-both-limits-{width}")
    if width < 1181:
        page.keyboard.press("Escape")

    page.get_by_role("button", name="New chat").click()
    page.get_by_role("heading", name="What are you craving today?").wait_for()
    page.get_by_text("Order limit now: ₹1,000 (your Profile order limit)").wait_for()
    state = cart()
    assert (state["chat_budget"], state["order_limit"], len(state["items"])) == (None, 1000, 1)

    page.goto(url + "/#/profile")
    region.get_by_role("button", name="Turn off limit").click()
    sync.expect(region).to_contain_text("No profile order limit")
    panel = open_cart()
    sync.expect(panel.get_by_role("group", name="Order limits")).to_have_count(0)
    assert "within your limit" not in panel.inner_text()
    assert cart()["max_total"] is None and not errors
    context.close()
