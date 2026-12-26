"""Browser journeys at five viewport sizes.

    cd apps/web && npm ci && npm run build && cd ../..
    pip install playwright && playwright install chromium
    python3 -m pytest tests/test_ui.py -v

Missing Playwright, browser or build FAILS these tests; nothing is skipped.
The model is scripted (ScriptedGenie): this checks the interface and the server's guards, not Gemini.
Screenshots go to docs/screenshots/<size>/ unless UI_SHOTS is set.
"""
import asyncio, io, json, os, re, shutil, socket, threading, time, uuid
from pathlib import Path

import httpx, pytest, uvicorn
from playwright import sync_api as sync
from sqlalchemy.orm import Session

from test_auth import client  # also puts apps/api on sys.path
from test_cart import lunchtime  # fixed 13:00 IST, so restaurants are open
from app.main import create_app
from app.services import orders

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "apps/web/dist"
AXE = ROOT / "apps/web/node_modules/axe-core/axe.min.js"
SHOTS = Path(os.getenv("UI_SHOTS", ROOT / "docs/screenshots"))
VIEWPORTS = [(1440, 900), (1366, 768), (768, 1024), (390, 844), (360, 800)]
PASSWORD = "long-password"
SLOW = "take your time"
HOME = re.compile("^Hungry")


class ScriptedGenie:
    """Deterministic stand-in for the model: picks a tool from keywords, then answers in Markdown."""
    dish = None

    async def turn(self, system, messages, tools):
        kind, content = messages[-1][0], messages[-1][1]
        if kind == "tools":
            name, result, _ = content[-1]
            if name == "search_restaurants" and result.get("restaurants"):
                place = result["restaurants"][0]
                ScriptedGenie.dish = place["top_dishes"][0]
                yield "text", (f"Here are a few **spicy picks**. My favourite is **{ScriptedGenie.dish['name']}** "
                               f"from {place['name']}.\n\n- Within your limit\n- Matches your profile\n\n"
                               "Say *add the first one* and I will put it in your cart.")
            elif name == "add_to_cart":
                yield "text", "Added to your cart." if result.get("ok") else result.get("message", "")
            elif name == "preview_order":
                yield "text", ("Please check the review and confirm." if result.get("ok")
                               else result.get("message", ""))
            yield "end", [], None
            return
        text = content.lower()
        if SLOW in text:
            await asyncio.sleep(2)
        if "spicy" in text:
            yield "end", [("search_restaurants", {"min_spice_level": 3})], None
        elif "add the first" in text:
            yield "end", [("add_to_cart", {"dish_id": self.dish["dish_id"], "quantity": 1})], None
        elif "review" in text:
            yield "end", [("preview_order", {})], None
        else:
            yield "text", "Tell me a craving, a budget or something to avoid."
            yield "end", [], None


@pytest.fixture(scope="module")
def site(client):
    assert (DIST / "index.html").exists(), "Build the web app first: cd apps/web && npm ci && npm run build"
    assert AXE.exists(), "axe-core missing: cd apps/web && npm ci"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with pytest.MonkeyPatch.context() as m:
        m.setenv("ORDER_SIMULATOR_ENABLED", "false")  # the test advances orders itself
        m.setenv("MCP_INTERNAL_URL", url + "/mcp")
        m.setenv("WEB_DIST", str(DIST))
        m.setenv("AUTH_RATE_PER_MINUTE", "1000")
        engine = client.app.state.engine
        srv = uvicorn.Server(uvicorn.Config(create_app(engine, ScriptedGenie()), port=port, log_level="error"))
        thread = threading.Thread(target=srv.run, daemon=True)
        thread.start()
        while not srv.started:
            time.sleep(0.05)
        yield url, engine
        srv.should_exit = True
        thread.join()


@pytest.fixture(scope="module")
def chromium():
    with sync.sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()


# Runs in the page: everything that can be checked from layout alone.
AUDIT = """() => {
  const out = [], vw = document.documentElement.clientWidth
  if (document.documentElement.scrollWidth > vw) out.push(`page scrolls sideways by ${document.documentElement.scrollWidth - vw}px`)
  const modal = document.querySelector('dialog[open]')
  const root = modal || document.body
  if (modal) {
    const r = modal.getBoundingClientRect()
    if (r.left < -1 || r.top < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1) out.push('dialog does not fit the viewport')
    if (modal.scrollWidth > modal.clientWidth + 1) out.push('dialog scrolls sideways')
  }
  const name = e => `${e.tagName.toLowerCase()}.${e.className?.baseVal ?? e.className} "${(e.getAttribute('aria-label') || e.textContent || '').trim().slice(0, 30)}"`
  const clipped = e => { for (let p = e.parentElement; p && p !== document.body; p = p.parentElement)
    if (getComputedStyle(p).overflowX !== 'visible') return true; return false }
  for (const e of root.querySelectorAll('*')) {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e)
    if (!r.width || !r.height || s.visibility === 'hidden' || e.closest('.sr,.skip,svg *')) continue
    if ((r.right > vw + 1 || r.left < -1) && !clipped(e)) out.push('outside the screen: ' + name(e))
    if (['BUTTON', 'H1', 'H2', 'H3', 'B', 'SPAN', 'A', 'LABEL', 'DD'].includes(e.tagName) && e.scrollWidth > e.clientWidth + 1
        && s.overflowX !== 'visible' && s.textOverflow !== 'ellipsis') out.push('text cut off: ' + name(e))
  }
  for (const b of root.querySelectorAll('.actions .btn, .dish-foot .btn, .chat-head .btn'))
    if (b.getClientRects().length && b.getBoundingClientRect().height > 56) out.push('button label wraps: ' + name(b))
  for (const i of document.images) if (i.complete && !i.naturalWidth) out.push('broken image ' + i.src)
  return out
}"""

# Each control is scrolled into view and hit-tested: nothing fixed or sticky may sit on top of it.
COVERED = """() => {
  const root = document.querySelector('dialog[open]') || document.body, out = [], y = scrollY
  for (const e of root.querySelectorAll('a[href],button,select,textarea,input:not([type=radio]):not([type=checkbox]),.chip,.tile,summary')) {
    if (e.closest('.skip') || !e.getClientRects().length || !e.checkVisibility()) continue
    e.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'instant' })
    const r = e.getBoundingClientRect()
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)
    if (hit && !e.contains(hit) && !hit.closest('.toasts'))
      out.push(`covered: ${e.tagName.toLowerCase()} "${(e.getAttribute('aria-label') || e.textContent).trim().slice(0, 30)}" by ${hit.tagName.toLowerCase()}.${hit.className} in ${hit.closest("[class]:not(svg):not(path)")?.className} at ${Math.round(r.top)}-${Math.round(r.bottom)} of ${innerHeight}`)
    const size = Math.min(r.width, r.height)
    if (innerWidth <= 760 && size < 24 && !(e.tagName === 'A' && getComputedStyle(e).display === 'inline'))
      out.push(`tap target under 24px: "${(e.getAttribute('aria-label') || e.textContent).trim().slice(0, 30)}" ${Math.round(r.width)}x${Math.round(r.height)}`)
  }
  scrollTo(0, y)
  return out
}"""


class Journey:
    def __init__(self, browser, url, engine, width, height):
        self.url, self.engine, self.width, self.height = url, engine, width, height
        self.wide, self.phone = width >= 1181, width <= 760
        self.dir = SHOTS / f"{width}x{height}"
        shutil.rmtree(self.dir, ignore_errors=True)
        self.dir.mkdir(parents=True)
        self.context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                                           has_touch=self.phone, reduced_motion="reduce")
        self.page = self.context.new_page()
        self.page.set_default_timeout(8000)
        self.problems, self.expected, self.shots = [], [], 0
        self.page.on("pageerror", lambda e: self.problems.append(f"page error: {e}"))
        self.page.on("console", self.console)
        self.page.on("response", self.response)

    def console(self, m):
        if m.type in ("error", "warning") and not m.text.startswith("Failed to load resource"):
            self.problems.append(f"console {m.type}: {m.text}")

    def response(self, r):
        if r.status >= 400 and not any(part in r.url and r.status == status for part, status in self.expected):
            self.problems.append(f"HTTP {r.status} {r.request.method} {r.url}")

    def shot(self, name, audit=True):
        self.shots += 1
        page = self.page
        page.evaluate("document.fonts.ready.then(() => 0)")
        page.wait_for_timeout(150)
        page.screenshot(path=self.dir / f"{self.shots:02d}-{name}.jpg", type="jpeg", quality=72)
        if not audit:
            return
        found = page.evaluate(AUDIT) + page.evaluate(COVERED)
        loaded = page.evaluate("[...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replace(/\"/g, ''))")
        found += [f"font not loaded: {f}" for f in ("Fraunces", "Inter") if f not in loaded]
        page.add_script_tag(path=str(AXE)) if not page.evaluate("!!window.axe") else None
        axe = page.evaluate("""axe.run(document.querySelector('dialog[open]') || document,
            { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'] }).then(r => r.violations.map(v =>
            `a11y ${v.id} (${v.impact}): ${v.nodes.slice(0, 3).map(n => n.target.join(' ')).join(' | ')}`))""")
        self.problems += [f"[{name}] {p}" for p in dict.fromkeys(found + axe)]

    # helpers -----------------------------------------------------------------
    def button(self, name, scope=None):
        return (scope or self.page).get_by_role("button", name=name, exact=True)

    def field(self, name):
        return self.page.get_by_label(name, exact=True)

    def nav(self, name):
        self.page.get_by_role("navigation", name="Main").get_by_role("link", name=name).click()

    def api(self, path):
        token = self.page.evaluate("sessionStorage.getItem('t')")
        return httpx.get(self.url + path, headers={"Authorization": f"Bearer {token}"}).json()

    def toast(self, text):
        """The message must really be visible, including over an open dialog."""
        t = self.page.locator(".toasts p", has_text=text)
        t.first.wait_for()
        assert t.first.evaluate("""e => { e.parentElement.style.pointerEvents = e.style.pointerEvents = 'auto'
            const r = e.getBoundingClientRect(), hit = document.elementFromPoint(r.left + 8, r.top + r.height / 2)
            e.parentElement.style.pointerEvents = e.style.pointerEvents = ''
            return e.contains(hit) }"""), f"message hidden behind something: {text}"

    def open_cart(self):
        if self.wide:
            return self.page.locator(".rail")
        self.page.locator(".viewcart").click()
        return self.page.locator("dialog.sheet-dialog")

    def close_cart(self):
        if not self.wide:
            self.button("Close", self.page.locator("dialog.sheet-dialog")).click()
            sync.expect(self.page.locator("dialog")).to_have_count(0)

    def cart_matches_server(self, scope):
        def same():
            cart = self.api("/api/cart")
            shown = scope.locator(".lines li")
            sync.expect(shown).to_have_count(len(cart["items"]))
            for item in cart["items"]:
                row = shown.filter(has_text=item["name"])
                sync.expect(row.locator("output")).to_have_text(str(item["quantity"]))
                sync.expect(row.locator(".amount")).to_have_text(rupees(item["line_total"]))
            if cart["items"]:
                sync.expect(scope.locator(".sums .grand dd")).to_have_text(rupees(cart["subtotal"]))
                sync.expect(scope.locator(".deliver")).to_contain_text(cart["delivery"]["city"])
                sync.expect(scope.locator(".deliver")).to_contain_text(cart["delivery"]["address"])
            return cart
        return same()


def rupees(n):
    s = str(n)
    if len(s) > 3:  # Indian grouping
        head, tail = s[:-3], s[-3:]
        s = re.sub(r"\B(?=(\d{2})+(?!\d))", ",", head) + "," + tail
    return "₹" + s


def signup_and_onboarding(j):
    page = j.page
    page.goto(j.url)
    page.get_by_role("heading", name="Welcome back").wait_for()
    # Login asks for email and password only.
    assert page.locator("input, select, textarea").count() == 2
    j.shot("login")

    page.get_by_role("link", name="Create an account").click()
    page.get_by_role("heading", name="Create your account").wait_for()
    assert page.locator("input, select, textarea").count() == 3
    email = f"ui-{uuid.uuid4().hex[:10]}@example.com"
    j.field("Email").fill(email)
    j.field("Password").fill(PASSWORD)
    j.field("Confirm password").fill("something-else")
    j.button("Create account").click()
    page.get_by_role("alert").filter(has_text="don’t match").wait_for()
    j.shot("signup-mismatch")
    j.field("Confirm password").fill(PASSWORD)
    j.button("Show password").click()
    assert j.field("Password").get_attribute("type") == "text"
    j.button("Show password").click()
    j.button("Create account").click()

    page.get_by_role("heading", name="A little about you").wait_for()
    page.get_by_label("What should we call you?").fill("Asha")
    page.get_by_label("Your nickname (optional)").fill("Ashu")
    page.get_by_label("How should Genie greet you?").select_option("nickname")
    j.button("Continue").click()

    page.get_by_role("heading", name="Where should we deliver?").wait_for()
    city, address = page.get_by_label("City"), page.get_by_label("Delivery address")
    city.select_option("Bengaluru")
    address.fill("14 Lake View Road, Bhopal")
    page.get_by_role("alert").filter(has_text="Bhopal").wait_for()
    j.button("Continue").click()
    page.get_by_role("alert").filter(has_text="match to continue").wait_for()
    j.shot("onboarding-1-city-conflict")
    address.fill("14 Lake View Road, Indiranagar")
    j.button("Continue").click()

    page.get_by_role("heading", name="How do you eat?").wait_for()
    j.button("Continue").click()
    page.get_by_role("alert").filter(has_text="Choose how you eat").wait_for()
    page.get_by_text("Vegetarian", exact=True).click()
    j.shot("onboarding-2-diet")
    j.button("Continue").click()
    page.get_by_role("heading", name="Anything to avoid?").wait_for()

    page.reload()  # an unfinished profile resumes on the same step
    page.get_by_role("heading", name="Anything to avoid?").wait_for()
    j.button("Back").click()
    page.get_by_role("heading", name="How do you eat?").wait_for()
    assert page.get_by_role("radio", name=re.compile("^Vegetarian")).is_checked()
    j.button("Continue").click()
    page.locator(".chip", has_text="Peanut").click()
    j.shot("onboarding-3-allergens")
    j.button("Continue").click()
    page.get_by_role("heading", name="What do you usually spend?").wait_for()
    page.locator(".chip", has_text="₹800").click()
    j.shot("onboarding-4-budget")
    j.button("Finish and meet Genie").click()
    page.get_by_role("heading", name=HOME).wait_for()
    page.locator(".cards li").first.wait_for()
    j.shot("home")
    j.nav("Game")
    page.get_by_role("heading", name="Craving wheel").wait_for()
    j.button("Spin the wheel").click()
    page.locator(".result").wait_for()
    j.button("Start").click()
    for n in range(5):
        page.locator(".choices button").first.click()
        j.button("Next dish" if n < 4 else "See score").click()
    page.get_by_text("You earned").wait_for()
    j.shot("game-zone")
    j.button("Play Memory Match").click()
    page.get_by_role("button", name="Hidden card 1", exact=True).click()
    j.button("Play Hungry Snake").click()
    j.button("Right").click()
    page.get_by_text("Game over").wait_for(timeout=40000)
    j.button("New snake game").wait_for()
    j.button("Play Stack the Dosa").click()
    j.button("Start stacking").click()
    j.button("Drop").wait_for()
    j.button("Play Food Catch").click()
    j.button("Start").click()
    page.get_by_text("Game over").wait_for(timeout=40000)
    j.button("New catch game").wait_for()
    j.button("Play Food 2048").click()
    page.locator(".merge").press("ArrowLeft")
    j.button("New tiles").click()
    j.button("Play Brick Breaker").click()
    j.button("Start").click()
    j.button("Pause").click()
    for width in (360, 1440):
        size = page.viewport_size
        page.set_viewport_size({"width": width, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size(size)
    j.nav("Profile")
    page.get_by_label("Reduce motion").check()
    page.reload()
    assert page.get_by_label("Reduce motion").is_checked()
    assert page.evaluate("document.documentElement.classList.contains('calm')")
    j.shot("profile-motion")
    j.nav("Chat")
    page.get_by_role("heading", name="Hi Ashu! What are you craving today?").wait_for()

    me = j.api("/api/me")
    assert (me["city"], me["diet"], me["allergens"], me["default_budget"], me["onboarded"]) == \
        ("Bengaluru", "veg", ["peanut"], 800, True)
    assert j.api("/api/cart")["items"] == [], "a new user must start with an empty cart"
    return email


def login_again(j, email):
    page = j.page
    if j.phone:
        j.nav("Profile")
    # Requests already in flight when the token is revoked are answered 401; that is correct.
    j.expected += [(f"/api/{path}", 401) for path in ("cart", "orders", "browse")]
    j.button("Log out").click()
    page.get_by_role("heading", name="Welcome back").wait_for()
    assert page.evaluate("sessionStorage.length") == 0
    j.expected.append(("/api/auth/login", 401))
    j.field("Email").fill(email)
    j.field("Password").fill("wrong-password")
    j.button("Sign in").click()
    page.get_by_role("alert").filter(has_text="Wrong email or password").wait_for()
    j.shot("login-error")
    j.field("Password").fill(PASSWORD)
    j.field("Password").press("Enter")
    page.get_by_role("heading", name=HOME).wait_for()  # no onboarding again

    j.expected.append(("/api/auth/signup", 409))
    j.button("Log out").click() if not j.phone else (j.nav("Profile"), j.button("Log out").click())
    page.get_by_role("link", name="Create an account").click()
    page.get_by_role("heading", name="Create your account").wait_for()
    j.field("Email").fill(email)
    j.field("Password").fill(PASSWORD)
    j.field("Confirm password").fill(PASSWORD)
    j.button("Create account").click()
    page.get_by_role("alert").filter(has_text="already registered").wait_for()
    page.get_by_role("link", name="Sign in").click()
    page.get_by_role("heading", name="Welcome back").wait_for()
    j.field("Email").fill(email)
    j.field("Password").fill(PASSWORD)
    j.button("Sign in").click()
    page.get_by_role("heading", name=HOME).wait_for()


def empty_states(j):
    page = j.page
    j.nav("Chat")
    page.get_by_role("heading", name="What are you craving today?").wait_for()
    j.shot("chat-welcome")
    if j.wide:
        page.locator(".rail").get_by_text("Your cart is waiting for something delicious").wait_for()
    else:
        assert page.locator(".viewcart").count() == 0
    j.nav("Orders")
    page.get_by_role("heading", name="No orders yet").wait_for()
    j.shot("orders-empty")


def chat(j):
    page = j.page
    j.nav("Chat")
    box = page.get_by_label("Your message")

    box.fill(f"hello, {SLOW}")
    box.press("Enter")
    page.locator(".typing").wait_for()
    j.shot("chat-streaming", audit=False)
    page.get_by_text("Tell me a craving").wait_for()

    box.fill("something spicy under ₹300")
    j.button("Send").click()
    page.locator(".picks .dish").first.wait_for()
    page.locator(".md strong", has_text="spicy picks").wait_for()  # Markdown is rendered
    assert "**" not in page.locator(".messages").inner_text()
    page.locator(".trace summary").first.click()
    page.locator(".trace", has_text="Searching restaurants").first.wait_for()
    page.locator(".trace li", has_text="Completed").first.wait_for()
    j.shot("chat-recommendations")
    page.locator(".picks .dish").first.evaluate("e => e.scrollIntoView({ block: 'start' })")
    j.shot("chat-dish-cards")

    box.fill("add the first one")
    box.press("Enter")
    page.get_by_text("Added to your cart.").wait_for()
    cart = j.open_cart()
    state = j.cart_matches_server(cart)
    assert state["max_total"] == 300 and len(state["items"]) == 1
    j.shot("cart-from-chat")
    # The typed ₹300 limit holds in the cart itself, and the refusal is visible there.
    j.expected.append(("/api/cart/items", 422))
    name = state["items"][0]["name"]
    for _ in range(12):
        before = j.api("/api/cart")["subtotal"]
        if before + state["items"][0]["unit_price"] > 300:
            break
        with page.expect_response("**/api/cart/items"):
            j.button(f"One more {name}", cart).click()
    with page.expect_response("**/api/cart/items"):
        j.button(f"One more {name}", cart).click()
    j.toast("above your ₹300 limit")
    j.shot("cart-over-limit-refused", audit=False)
    j.cart_matches_server(cart)
    j.close_cart()

    # Preview through chat, then reject it.
    box.fill("review my order")
    box.press("Enter")
    review = page.get_by_role("dialog", name="Review your order")
    review.wait_for()
    j.shot("chat-order-review")
    j.button("Cancel", review).click()
    page.get_by_text("Okay, I did not place the order.").wait_for()
    assert j.api("/api/orders")["orders"] == []

    box.fill("remove my budget")
    box.press("Enter")
    sync.expect(page.locator(".typing")).to_have_count(0)
    sync.expect(box).to_be_enabled()
    page.wait_for_function("document.querySelectorAll('.typing').length === 0")
    page.reload()  # conversation and session survive a refresh
    page.locator(".you", has_text="add the first one").wait_for()
    assert j.api("/api/cart")["max_total"] is None

    cart = j.open_cart()
    j.button(f"Remove {name}", cart).click()
    cart.get_by_text("Your cart is waiting for something delicious").wait_for()
    j.shot("cart-empty-after-remove", audit=False)
    if not j.wide:
        j.close_cart()
    j.button("New chat").click()
    page.get_by_role("heading", name="What are you craving today?").wait_for()


def browse_and_order(j):
    page = j.page
    places = [p for p in j.api("/api/browse")["restaurants"] if p["is_orderable"] and len(p["dishes"]) >= 2]
    places.sort(key=lambda p: -p["rating"])
    first, second = places[0], places[1]

    j.nav("Browse")
    page.get_by_role("heading", name="Restaurants in Bengaluru").wait_for()
    page.locator(".place").first.wait_for()
    j.shot("browse")
    search = page.get_by_label("Search restaurants or dishes")
    search.fill("zzzz")
    page.get_by_role("heading", name="No restaurant matches").wait_for()
    j.shot("browse-no-results")
    page.locator(".emptystate").get_by_role("button", name="Clear filters").click()
    page.locator(".chip", has_text=first["cuisine"]).first.click()
    scope = page
    if j.width <= 700:
        j.button("Filters").click()
        scope = page.get_by_role("dialog", name="Filters")
    scope.get_by_label("Rating").select_option("4")
    scope.get_by_label("Delivery").select_option("60")
    scope.get_by_label("Dish price").select_option("400-600")
    scope.locator(".chip", has_text="Open now").click()
    if j.width <= 700:
        scope.get_by_role("button", name=re.compile("^Show ")).click()
    page.get_by_role("heading", name=re.compile(r"\d+ found")).wait_for()
    j.shot("browse-filtered")
    j.button("Clear all").click()

    search.fill(first["display_name"])
    page.get_by_role("link", name=re.compile(re.escape(first["display_name"]))).first.click()
    page.get_by_role("heading", name=first["display_name"], level=1).wait_for()
    page.locator(".dish").first.wait_for()
    j.shot("menu")
    page.locator(".chip", has_text="Vegetarian only").click()
    page.get_by_label("Sort dishes").select_option("price")
    shown = [int(t.strip("₹").replace(",", "")) for t in page.locator(".dish .price").all_inner_texts()]
    assert shown == sorted(shown)

    menu = j.api(f"/api/restaurants/{first['restaurant_id']}/menu")["dishes"]
    dish = sorted(menu, key=lambda d: d["price"])[-1]
    add = j.button(f"Add {dish['name']}")
    add.click()
    j.toast(f"{dish['name']} added to your cart")
    card = page.locator(".dish").filter(has=page.get_by_label(f"Quantity of {dish['name']}"))
    j.button(f"One more {dish['name']}", card).click()
    sync.expect(card.locator("output")).to_have_text("2")
    j.button(f"One less {dish['name']}", card).click()
    sync.expect(card.locator("output")).to_have_text("1")
    j.shot("menu-in-cart")

    # A second restaurant cannot be mixed in without asking.
    j.page.get_by_role("link", name="All restaurants").click()
    search.fill(second["display_name"])
    page.get_by_role("link", name=re.compile(re.escape(second["display_name"]))).first.click()
    page.get_by_role("heading", name=second["display_name"], level=1).wait_for()
    j.expected.append(("/api/cart/items", 409))
    page.locator(".dish").get_by_role("button", name=re.compile("^Add ")).first.click()
    conflict = page.get_by_role("dialog", name="Start a new cart?")
    conflict.wait_for()
    j.shot("cart-conflict")
    j.button("Keep my cart", conflict).click()
    assert [i["name"] for i in j.api("/api/cart")["items"]] == [dish["name"]]

    def names():
        return [i["name"] for i in j.api("/api/cart")["items"]]

    # "Empty it and add" swaps carts; do it there and back again.
    other = page.locator(".dish h3").first.inner_text()
    page.locator(".dish").get_by_role("button", name=re.compile("^Add ")).first.click()
    j.button("Empty it and add this dish", conflict).click()
    sync.expect(page.get_by_label(f"Quantity of {other}").first).to_have_text("1")
    assert names() == [other]
    page.get_by_role("link", name="All restaurants").click()
    search.fill(first["display_name"])
    page.get_by_role("link", name=re.compile(re.escape(first["display_name"]))).first.click()
    j.button(f"Add {dish['name']}").click()
    j.button("Empty it and add this dish", conflict).click()
    sync.expect(page.get_by_label(f"Quantity of {dish['name']}").first).to_have_text("1")
    assert names() == [dish["name"]]

    cart = j.open_cart()
    j.cart_matches_server(cart)
    j.button(f"One more {dish['name']}", cart).click()
    sync.expect(cart.locator("output").first).to_have_text("2")
    state = j.cart_matches_server(cart)
    j.shot("cart")
    j.button("Review order", cart).click()
    review = page.get_by_role("dialog", name="Review your order")
    high = page.get_by_role("dialog", name="A large order")
    review.or_(high).wait_for()
    if high.is_visible():
        j.button(f"I understand, review {rupees(state['subtotal'])}", high).click()
    review.wait_for()
    for text in (first["display_name"], dish["name"], rupees(state["subtotal"]), "14 Lake View Road", "Bengaluru", "peanut"):
        sync.expect(review).to_contain_text(text)
    j.shot("order-review")
    page.keyboard.press("Escape")  # rejecting with the keyboard orders nothing
    sync.expect(page.locator("dialog")).to_have_count(0)
    assert j.api("/api/orders")["orders"] == []

    # Change the cart, review again, confirm.
    cart = j.open_cart()
    j.button(f"One less {dish['name']}", cart).click()
    sync.expect(cart.locator("output").first).to_have_text("1")
    state = j.cart_matches_server(cart)
    j.button("Review order", cart).click()
    review.wait_for()
    j.button(f"Confirm order · {rupees(state['subtotal'])}", review).click()
    page.get_by_role("heading", name="Orders", level=1).wait_for()
    page.locator(".order.live .tracker").wait_for()
    j.toast("Order placed")
    placed = j.api("/api/orders")["orders"]
    assert len(placed) == 1 and placed[0]["total"] == state["subtotal"]
    assert j.api("/api/cart")["items"] == []
    if j.wide:
        page.locator(".rail").get_by_text("Your cart is waiting for something delicious").wait_for()
    else:
        assert page.locator(".viewcart").count() == 0
    return first, dish


def tracking_and_cancel(j, dish):
    page = j.page
    card = page.locator(".order").first
    for text in (dish["name"], rupees(j.api("/api/orders")["orders"][0]["total"]), "14 Lake View Road"):
        sync.expect(card).to_contain_text(text)
    sync.expect(card.locator(".tracker li[aria-current]")).to_contain_text("Placed")
    j.shot("order-placed")

    def advance():
        with Session(j.engine) as s:
            orders.advance(s, 0)

    advance(), advance()
    sync.expect(card.locator(".tracker li[aria-current]")).to_contain_text("Preparing", timeout=10_000)
    assert card.get_by_role("button", name="Cancel order").count() == 0
    j.shot("order-preparing")
    advance(), advance()
    page.get_by_role("button", name="Show details").click()
    sync.expect(page.locator(".status.delivered")).to_be_visible()
    j.shot("order-delivered")


def large_order_and_cancel(j, first, dish):
    page = j.page
    j.nav("Browse")
    page.get_by_label("Search restaurants or dishes").fill(first["display_name"])
    page.get_by_role("link", name=re.compile(re.escape(first["display_name"]))).first.click()
    j.button(f"Add {dish['name']}").click()
    cart = j.open_cart()
    more = j.button(f"One more {dish['name']}", cart)
    for n in range(1, 20):
        sync.expect(cart.locator("output").first).to_have_text(str(n))
        more.click()
    sync.expect(cart.locator("output").first).to_have_text("20")
    assert more.is_disabled()
    state = j.cart_matches_server(cart)
    assert state["subtotal"] > 2000
    j.button("Review order", cart).click()
    high = page.get_by_role("dialog", name="A large order")
    high.wait_for()
    j.shot("large-order-acknowledgement")
    j.button(f"I understand, review {rupees(state['subtotal'])}", high).click()
    review = page.get_by_role("dialog", name="Review your order")
    j.button(f"Confirm order · {rupees(state['subtotal'])}", review).click()
    page.locator(".order.live").wait_for()
    j.button("Cancel order", page.locator(".order.live")).click()
    ask = page.get_by_role("dialog", name="Cancel this order?")
    ask.wait_for()
    j.shot("cancel-order")
    j.button("Cancel order", ask).click()
    j.toast("Order cancelled")
    page.locator(".status.cancelled").wait_for()
    j.shot("order-history")


def profile(j):
    page = j.page
    j.nav("Profile")
    page.get_by_role("heading", name="Profile", level=1).wait_for()
    me = j.api("/api/me")
    for text in (me["email"], me["address_line"], "Vegetarian", "Peanut", "₹800"):
        sync.expect(page.locator("main")).to_contain_text(text)
    j.shot("profile")

    delivery = page.get_by_role("region", name="Delivery")
    j.button("Edit delivery").click()
    delivery.get_by_label("Delivery address").fill("Somewhere in Patna")
    j.button("Save changes", delivery).click()
    delivery.get_by_role("alert").filter(has_text="Press Save again").wait_for()
    j.shot("profile-validation")
    j.button("Cancel", delivery).click()
    sync.expect(delivery).to_contain_text(me["address_line"])
    j.button("Edit delivery").click()
    delivery.get_by_label("Delivery address").fill("22 Hill Road, Koramangala")
    j.button("Save changes", delivery).click()
    j.toast("Delivery saved")

    food = page.get_by_role("region", name="Food preferences")
    j.button("Edit food preferences").click()
    food.get_by_text("Eggetarian", exact=True).click()
    food.locator(".chip", has_text="Soy").click()
    j.shot("profile-edit-food")
    j.button("Save changes", food).click()
    j.toast("Food preferences saved")
    budget = page.get_by_role("region", name="Preferred meal budget")
    j.button("Edit preferred meal budget").click()
    budget.get_by_label("Or enter an amount (₹)").fill("650")
    j.button("Save changes", budget).click()
    j.toast("Preferred meal budget saved")

    page.reload()
    page.get_by_role("heading", name="Profile", level=1).wait_for()
    me = j.api("/api/me")
    assert (me["address_line"], me["diet"], me["allergens"], me["default_budget"]) == \
        ("22 Hill Road, Koramangala", "eggetarian", ["peanut", "soy"], 650)
    for text in (me["address_line"], "Eggetarian", "PeanutSoy", "₹650"):
        sync.expect(page.locator("main")).to_contain_text(text)


def api_failure(j):
    page = j.page
    page.route("**/api/browse", lambda route: route.abort())
    j.nav("Browse")
    page.get_by_role("alert").filter(has_text="Can’t reach Twiggy Genie").wait_for()
    j.shot("browse-offline")
    page.unroute("**/api/browse")
    j.button("Try again").click()
    page.locator(".place").first.wait_for()


@pytest.mark.parametrize("width,height", VIEWPORTS, ids=[f"{w}x{h}" for w, h in VIEWPORTS])
def test_journey(site, chromium, width, height):
    url, engine = site
    j = Journey(chromium, url, engine, width, height)
    try:
        email = signup_and_onboarding(j)
        login_again(j, email)
        empty_states(j)
        chat(j)
        first, dish = browse_and_order(j)
        tracking_and_cancel(j, dish)
        large_order_and_cancel(j, first, dish)
        profile(j)
        api_failure(j)
    except Exception:
        j.page.screenshot(path=j.dir / "99-failure.jpg", type="jpeg")
        print("\n".join(j.problems))
        raise
    finally:
        j.context.close()
    assert not j.problems, f"{len(j.problems)} problems at {width}x{height}:\n" + "\n".join(j.problems)


def visible_focus(page):
    return page.evaluate("""() => { const e = document.activeElement
        const t = e.matches('input[type=radio],input[type=checkbox]') ? e.nextElementSibling : e, s = getComputedStyle(t)
        return { name: (e.getAttribute('aria-label') || e.labels?.[0]?.textContent || e.textContent || e.tagName).trim(),
                 ring: (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || s.boxShadow.includes('0px 0px 0px 3px'),
                 inDialog: !!e.closest('dialog') } }""")


@pytest.mark.parametrize("width,height", [(1440, 900), (360, 800)], ids=["1440x900", "360x800"])
def test_keyboard_only(site, chromium, width, height):
    url, _ = site
    email = f"kb-{uuid.uuid4().hex[:10]}@example.com"
    body = {"email": email, "password": PASSWORD, "city": "Bengaluru", "diet": "veg", "address_line": "12 MG Road"}
    assert httpx.post(url + "/api/auth/signup", json=body).status_code == 201
    context = chromium.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
    page = context.new_page()
    page.set_default_timeout(8000)
    page.goto(url)
    page.get_by_role("heading", name="Welcome back").wait_for()

    def tab_to(name, limit=60):
        for _ in range(limit):
            page.keyboard.press("Tab")
            seen = visible_focus(page)
            if re.fullmatch(name, seen["name"]):
                assert seen["ring"], f"no visible focus on {seen['name']}"
                return
        raise AssertionError(f"Tab never reached {name}")

    tab_to("Email")
    page.keyboard.type(email)
    tab_to("Password")
    page.keyboard.type(PASSWORD)
    page.keyboard.press("Enter")
    page.get_by_role("heading", name=HOME).wait_for()

    page.evaluate("document.activeElement.blur()")
    page.goto(url + "/#/browse")
    page.reload()
    page.locator(".place").first.wait_for()
    page.keyboard.press("Tab")
    assert visible_focus(page)["name"] == "Skip to content"
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.id") == "content"
    tab_to("Search restaurants or dishes")
    page.keyboard.press("Tab")  # cuisine radios
    assert visible_focus(page)["ring"]
    if width <= 700:  # filters live in a sheet on phones
        tab_to("Filters")
        page.keyboard.press("Enter")
        page.get_by_role("dialog", name="Filters").wait_for()
    tab_to("Vegetarian dishes")
    page.keyboard.press("Space")
    assert page.get_by_role("checkbox", name="Vegetarian dishes").is_checked()
    if width <= 700:
        tab_to("Show .+")
        page.keyboard.press("Enter")
    page.locator(".place a").first.focus()
    page.keyboard.press("Enter")
    page.locator(".dish").first.wait_for()
    tab_to("Add .+")
    page.keyboard.press("Enter")
    page.locator(".stepper").first.wait_for()

    if width >= 1181:
        page.get_by_role("button", name="Review order").focus()
    else:
        page.locator(".viewcart").focus()
        page.keyboard.press("Enter")
        page.locator("dialog.sheet-dialog").wait_for()
        assert visible_focus(page)["inDialog"]
        page.keyboard.press("Escape")
        sync.expect(page.locator("dialog")).to_have_count(0)
        page.wait_for_function("document.activeElement.classList.contains('viewcart')")  # focus returns to the opener
        page.keyboard.press("Enter")
        tab_to("Review order")
    page.keyboard.press("Enter")
    review = page.get_by_role("dialog", name="Review your order")
    review.wait_for()
    for _ in range(8):  # focus never reaches the page behind a modal dialog
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement === document.body || !!document.activeElement.closest('dialog')")
    page.keyboard.press("Escape")
    sync.expect(page.locator("dialog")).to_have_count(0)
    page.wait_for_function("document.activeElement !== document.body")  # focus is handed back
    context.close()


def test_photographs_and_broken_photo_fallback(site, chromium):
    """The download script could not run here, so the photo path is exercised with a stand-in picture."""
    from PIL import Image
    url, _ = site
    buffer = io.BytesIO()
    Image.new("RGB", (960, 720), (150, 110, 70)).save(buffer, "WEBP")
    context = chromium.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    page.route("**/images/manifest.json", lambda r: r.fulfill(json={"images": [
        {"key": "masala-dosa", "path": "/images/test/ok.webp"}, {"key": "gulab-jamun", "path": "/images/test/gone.webp"}]}))
    page.route("**/images/test/ok.webp", lambda r: r.fulfill(body=buffer.getvalue(), content_type="image/webp"))
    page.route("**/images/test/gone.webp", lambda r: r.fulfill(status=404))
    page.goto(url)
    page.wait_for_function("document.querySelector('.feast img')?.naturalWidth === 960")
    sync.expect(page.locator(".feast img")).to_have_count(1)  # the missing one became a drawn plate
    sync.expect(page.locator(".feast .food.plate")).to_have_count(2)
    context.close()


def test_photos_survive_profile_visit(site, chromium):
    """Photo credits once emptied the shared photo list, turning every photo into a plate."""
    url, _ = site
    token = httpx.post(url + "/api/auth/signup", json={"email": f"ph-{uuid.uuid4().hex[:8]}@example.com", "password": PASSWORD,
                       "city": "Bengaluru", "diet": "veg", "address_line": "12 MG Road"}).json()["token"]
    context = chromium.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    page.goto(url)
    page.evaluate(f"sessionStorage.setItem('t', '{token}')")
    page.goto(url + "/#/browse")
    page.reload()
    page.locator(".place img").first.wait_for()
    nav = page.get_by_role("navigation", name="Main")
    nav.get_by_role("link", name="Profile").click()
    page.get_by_role("heading", name="Profile", level=1).wait_for()
    page.wait_for_timeout(500)
    nav.get_by_role("link", name="Browse").click()
    page.locator(".place").first.wait_for()
    page.wait_for_timeout(500)
    expect = page.locator(".place .food.plate")
    sync.expect(expect).to_have_count(0)
    context.close()


def test_bundled_manifest_matches_files():
    public = ROOT / "apps/web/public"
    for entry in json.loads((public / "images/manifest.json").read_text())["images"]:
        assert (public / entry["path"].lstrip("/")).exists()
        assert entry["license"] and entry["source_url"] and entry["author"]
