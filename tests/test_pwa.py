"""PWA, Home-only Install button and floating Genie. Needs the built web app and Chromium (see test_ui.py)."""
import re, uuid
import pytest
from playwright import sync_api as sync
from test_auth import client  # noqa: F401
from test_cart import lunchtime  # noqa: F401
from test_ui import chromium, site  # noqa: F401

ROUTES = ["home", "browse", "chat", "orders", "game-zone", "profile"]
ICONS = ["/favicon.ico", "/icons/favicon-32.png", "/icons/apple-touch-icon.png", "/icons/icon-192.png",
         "/icons/icon-512.png", "/icons/maskable-512.png"]
OVERLAP = """() => { const a = document.querySelector('.genie-fab button').getBoundingClientRect()
  return [...document.querySelectorAll('.side nav a, .viewcart, .composer, .composer button, .rail button')].filter(e => {
    const b = e.getBoundingClientRect()
    return b.width && a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top }).map(e => e.outerHTML.slice(0, 80)) }"""


def signed_in(page, url):
    """A new onboarded user, created through the API."""
    body = {"email": f"pwa-{uuid.uuid4().hex[:10]}@example.com", "password": "long-password"}
    token = page.request.post(url + "/api/auth/signup", data=body).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    done = page.request.patch(url + "/api/me/profile", headers=auth, data={
        "display_name": "Asha Rao", "nickname": "Ash", "address_line": "1 Test Street", "onboarded": True})
    assert done.ok, done.text()
    page.goto(url)
    page.evaluate("t => sessionStorage.setItem('t', t)", token)
    page.reload()
    page.locator(".side").wait_for()
    return auth


@pytest.mark.parametrize("width,height", [(1440, 900), (768, 1024), (360, 800)])
def test_shortcut_and_install(site, chromium, width, height):  # noqa: F811
    url, engine = site
    context = chromium.new_context(viewport={"width": width, "height": height}, has_touch=width < 500)
    page = context.new_page()
    page.set_default_timeout(8000)
    try:
        assert page.request.get(url).ok
        manifest = page.request.get(url + "/manifest.webmanifest")
        assert manifest.headers["content-type"].startswith("application/manifest+json")
        assert manifest.json()["display"] == "standalone" and manifest.json()["start_url"] == "/"
        assert all(page.request.get(url + icon).ok for icon in ICONS)
        page.goto(url)
        sync.expect(page.locator(".genie-fab")).to_have_count(0)  # not on login
        auth = signed_in(page, url)
        fab, bubble = page.locator(".genie-fab button"), page.locator("#genie-greeting")
        for route in ROUTES:
            page.goto(f"{url}/#/{route}")
            sync.expect(fab).to_be_visible()
            sync.expect(bubble).to_be_hidden()
            sync.expect(page.get_by_role("button", name="Install App")).to_have_count(1 if route == "home" else 0)
            assert page.evaluate(OVERLAP) == [], route
            page.screenshot(path=f"/tmp/pwa-{route}-{width}.png")

        page.goto(f"{url}/#/home")
        fab.hover()
        sync.expect(bubble).to_be_visible()
        sync.expect(bubble).to_have_text("Hey Ash! What's the craving today? 😋")
        page.screenshot(path=f"/tmp/pwa-bubble-{width}.png")
        page.mouse.move(1, 1)
        page.wait_for_timeout(2000)
        sync.expect(bubble).to_be_visible()
        fab.hover()  # returning cancels the pending hide
        page.wait_for_timeout(1500)
        sync.expect(bubble).to_be_visible()
        page.mouse.move(1, 1)
        page.wait_for_timeout(2500)
        sync.expect(bubble).to_be_visible()
        sync.expect(bubble).to_be_hidden(timeout=2000)

        fab.click()
        sync.expect(page.get_by_label("Your message")).to_be_focused()
        sync.expect(bubble).to_be_hidden()
        page.get_by_label("Your message").fill("draft")
        page.get_by_label("Your message").blur()
        fab.click()
        sync.expect(page.get_by_label("Your message")).to_be_focused()
        sync.expect(page.get_by_label("Your message")).to_have_value("draft")

        # No browser prompt: the button opens manual steps.
        page.goto(f"{url}/#/home")
        install = page.get_by_role("button", name="Install App")
        install.click()
        sync.expect(page.get_by_role("dialog", name="Install Twiggy Genie")).to_be_visible()
        page.keyboard.press("Escape")
        # A prompt is offered (simulated event): it is used once, and only appinstalled marks success.
        page.evaluate("""() => { const e = new Event('beforeinstallprompt', { cancelable: true })
          e.prompt = async () => { window.prompted = (window.prompted || 0) + 1 }
          e.userChoice = Promise.resolve({ outcome: 'dismissed' }); dispatchEvent(e) }""")
        install.click()
        assert page.evaluate("window.prompted") == 1
        sync.expect(install).to_be_visible()
        page.evaluate("dispatchEvent(new Event('appinstalled'))")
        sync.expect(page.get_by_text("Installed", exact=True)).to_be_visible()

        page.request.patch(url + "/api/me/profile", headers=auth, data={"nickname": None})
        page.reload()
        sync.expect(bubble).to_have_text("Hey Asha Rao! What's the craving today? 😋")
    finally:
        context.close()


def test_offline(site, chromium):  # noqa: F811
    url, _ = site
    context = chromium.new_context()
    page = context.new_page()
    try:
        page.goto(url)
        page.evaluate("navigator.serviceWorker.ready")
        page.reload()
        assert page.evaluate("!!navigator.serviceWorker.controller")
        page.evaluate("fetch('/api/me')")
        cached = page.evaluate("""async () => (await Promise.all((await caches.keys()).map(async k =>
          (await (await caches.open(k)).keys()).map(r => new URL(r.url).pathname)))).flat()""")
        assert "/offline.html" in cached and not [p for p in cached if p.startswith(("/api", "/mcp"))]
        context.set_offline(True)
        page.reload()
        sync.expect(page.get_by_role("heading", name="You’re offline")).to_be_visible()
        assert page.evaluate("fetch('/api/orders', {method: 'POST'}).then(() => 'sent', () => 'failed')") == "failed"
    finally:
        context.close()
