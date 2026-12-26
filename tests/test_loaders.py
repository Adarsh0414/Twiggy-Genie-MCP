"""Loader states: slow requests, failures with retry, reduced motion."""
import pytest
from test_auth import client  # noqa: F401
from test_cart import lunchtime  # noqa: F401
from test_ui import Journey, chromium, signup_and_onboarding, site  # noqa: F401

MENU = "**/api/restaurants/*/menu"


@pytest.mark.parametrize("width,height", [(390, 844), (1440, 900)])
def test_loaders(site, chromium, width, height):  # noqa: F811
    url, engine = site
    j = Journey(chromium, url, engine, width, height)
    page = j.page
    try:
        signup_and_onboarding(j)
        # The shared journey leaves the in-app switch on, which would hide all motion.
        page.evaluate("localStorage.removeItem('display-settings')")
        page.reload()
        page.locator(".topbar, .side").first.wait_for()
        page.emulate_media(reduced_motion="no-preference")

        def held_then_released(pattern, go, loader, name):
            held = []
            page.route(pattern, lambda r: held.append(r))
            go()
            page.locator(loader).first.wait_for()
            page.screenshot(path=f"/tmp/loader-{name}-{width}.png")
            assert page.eval_on_selector_all(
                f"{loader}, {loader} *",
                "els => els.some(e => getComputedStyle(e).animationName !== 'none')"), f"{name} does not animate"
            page.emulate_media(reduced_motion="reduce")
            moving = page.eval_on_selector_all(
                f"{loader}, {loader} *",
                "els => els.filter(e => getComputedStyle(e).animationName !== 'none').length")
            assert moving == 0, f"{name} still animates with reduced motion"
            page.emulate_media(reduced_motion="no-preference")
            size = lambda sel: page.evaluate("s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)] }", sel)
            cards = lambda sel: page.eval_on_selector_all(sel, "es => es.map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)] })")
            fake = cards(".featured-grid .skplace") if name == "browse" else size(".skcard")
            for r in held:
                r.continue_()
            page.unroute(pattern)
            page.locator(loader).first.wait_for(state="detached")
            real = {"home": ".cards a", "browse": ".place > a", "menu": ".dish"}.get(name)
            if real:
                page.locator(real).first.wait_for()
                print("SIZE", width, name, "skeleton", fake, "real", cards(".featured-grid .place > a") if name == "browse" else size(real))

        def fails_then_retries(pattern, go, loader, name):
            page.route(pattern, lambda r: r.abort())
            go()
            retry = page.get_by_role("button", name="Try again")
            retry.wait_for()
            assert page.locator(loader).count() == 0, f"{name} loader stayed after failure"
            page.unroute(pattern)
            retry.click()
            retry.wait_for(state="detached")

        def visit(route):
            def go():
                page.goto(f"{url}#/profile")
                page.get_by_role("heading", name="Profile", level=1).wait_for()
                page.goto(f"{url}#/{route}")
            return go

        held_then_released("**/api/me", page.reload, ".lampwake", "lamp")
        for route, pattern, loader in [
            ("home", "**/api/browse", ".skgrid"), ("browse", "**/api/browse", ".skgrid"),
            ("orders", "**/api/orders", ".loadbox"), ("game-zone", "**/api/browse", ".loadbox"),
        ]:
            held_then_released(pattern, visit(route), loader, route)
            fails_then_retries(pattern, visit(route), loader, route)
        page.goto(f"{url}#/browse")
        href = page.locator("a[href^='#/browse/']").first.get_attribute("href")
        menu = visit(href[2:])
        held_then_released(MENU, menu, ".skgrid", "menu")
        fails_then_retries(MENU, menu, ".skgrid", "menu")
    finally:
        j.context.close()


@pytest.mark.parametrize("width,height", [(390, 844), (1440, 900)])
def test_pending_states(site, chromium, width, height):  # noqa: F811
    url, engine = site
    j = Journey(chromium, url, engine, width, height)
    page = j.page
    still = lambda sel: page.eval_on_selector_all(
        sel, "els => els.every(e => getComputedStyle(e).animationName === 'none')")

    def slow_then_failed(pattern, press, check):
        for fail in (True, False):
            held = []
            page.route(pattern, lambda r: held.append(r))
            press()
            check(True)
            for r in held:
                r.abort() if fail else r.continue_()
            page.unroute(pattern)
            check(False)

    try:
        signup_and_onboarding(j)
        # The shared journey leaves the in-app switch on, which would hide all motion.
        page.evaluate("localStorage.removeItem('display-settings')")
        page.reload()
        page.locator(".topbar, .side").first.wait_for()
        page.emulate_media(reduced_motion="no-preference")

        # Adding: label while pending, button restored after a failure.
        page.goto(f"{url}#/browse")
        page.locator("a[href^='#/browse/']").first.click()
        add = page.locator(".dishes button[aria-label^='Add ']:enabled").first
        add.wait_for()
        busy = page.locator("button[aria-busy=true]")

        def adding(pending):
            if pending:
                busy.wait_for()
                assert busy.inner_text() == "Adding…" and busy.is_disabled()
            else:
                busy.wait_for(state="detached")
        slow_then_failed("**/api/cart/items", add.click, adding)

        # Saving.
        page.goto(f"{url}#/profile")
        page.get_by_role("button", name="Edit a little about you").click()
        saving = page.get_by_role("button", name="Saving…")

        def check_saving(pending):
            if pending:
                saving.wait_for()
                assert saving.is_disabled()
            else:
                saving.wait_for(state="detached")
        slow_then_failed("**/api/me/profile", lambda: page.get_by_role("button", name="Save changes", exact=True).click(), check_saving)

        # Cooking pot: still under reduced motion, gone with an error after a failure.
        page.goto(f"{url}#/chat")
        held = []
        page.route("**/api/chat/stream", lambda r: held.append(r))
        page.get_by_label("Your message").fill("hello")
        page.get_by_label("Your message").press("Enter")
        page.locator(".cooking").wait_for()
        page.screenshot(path=f"/tmp/cooking-{width}.png")
        assert not still(".cooking path")
        page.emulate_media(reduced_motion="reduce")
        assert still(".cooking, .cooking *")
        page.emulate_media(reduced_motion="no-preference")
        for r in held:
            r.abort()
        page.unroute("**/api/chat/stream")
        page.locator(".cooking").wait_for(state="detached")
        page.locator(".reply [role=alert]").last.wait_for()

        # The in-app Reduce motion switch also stills the loaders.
        page.goto(f"{url}#/profile")
        page.get_by_label("Reduce motion").check()
        for route, pattern, loader in [("browse", "**/api/browse", ".skgrid"), ("orders", "**/api/orders", ".loadbox"),
                                       ("game-zone", "**/api/browse", ".loadbox")]:
            held = []
            page.route(pattern, lambda r: held.append(r))
            page.goto(f"{url}#/{route}")
            page.locator(loader).wait_for()
            assert still(f"{loader}, {loader} *"), route
            for r in held:
                r.continue_()
            page.unroute(pattern)
            page.locator(loader).wait_for(state="detached")
    finally:
        j.context.close()
