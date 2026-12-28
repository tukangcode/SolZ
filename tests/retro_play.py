"""Play both cartridge programs and inspect the rendered game screens."""
from io import BytesIO
from time import monotonic

from PIL import Image
from playwright.sync_api import expect


def retro_play(page, base, zim, mobile, requests):
    root = page
    label = "touch" if mobile else "desktop"
    if not mobile:
        page.goto(base + "/viewer#" + zim.stem + "/index.html")
        root = page.frame_locator("#content_iframe")
        expect(page).to_have_title("Orbit Arcade · SolZ", timeout=15000)
    cards = root.locator(".card")
    expect(cards).to_have_count(4)
    for img in root.locator(".card img").all():
        expect(img).to_have_js_property("complete", True)
        assert img.evaluate("img => img.naturalWidth > 0")
    assert not any("/retro/" in url for url in requests)
    page.screenshot(path=zim.parent / f"retro-shelf-{label}.png", full_page=True)

    def press(key):
        codes = {"U": ("ArrowUp", 4), "D": ("ArrowDown", 5), "L": ("ArrowLeft", 6),
                 "R": ("ArrowRight", 7), "A": ("x", 8), "B": ("z", 0), "S": ("Enter", 3)}
        name, code = codes[key]
        if mobile:
            root.locator(f'button[data-id="{code}"]').tap()
        else:
            page.keyboard.press(name, delay=90)
        page.wait_for_timeout(135)

    def activate(locator):
        if mobile:
            locator.tap()
        else:
            locator.click()

    for i, (name, core, cart, moves) in enumerate([
        ("Rute Senja", "fceumm", "nes", "RRRUURRRRDDDLLL"),
        ("Kebun Pagi", "gambatte", "gb", "AULARRADDALLA"),
    ]):
        expect(cards.nth(i)).to_contain_text(name)
        offset = len(requests)
        activate(cards.nth(i))
        activate(root.locator("#start"))
        expect(root.locator("[role=status]")).to_have_text("Siap", timeout=30000)
        canvas = root.locator("#game canvas.ejs_canvas")
        expect(canvas).to_be_visible()
        assert canvas.evaluate("c => c.ownerDocument.documentElement.scrollWidth <= c.ownerDocument.defaultView.innerWidth")
        # Inspect the LULUS banner drawn by the cartridge, not the wrapper.
        def check_banner(won):
            deadline = monotonic() + 5
            while monotonic() < deadline:
                frame = Image.open(BytesIO(canvas.screenshot())).convert("RGB")
                if cart == "nes":
                    crop = frame.resize((256, 224)).crop((106, 42, 150, 55))
                    pixels = sum(1 for r,g,b in crop.getdata() if min(r,g,b) > 155)
                else:
                    crop = frame.resize((160, 144)).crop((55, 126, 97, 137))
                    pixels = sum(1 for r,g,b in crop.getdata() if max(r,g,b) < 110)
                if (pixels > 30 if won else pixels < 10):
                    return
                page.wait_for_timeout(100)
            raise AssertionError(f"{cart}: expected win banner {won}, found {pixels} pixels")

        page.wait_for_timeout(1100)
        check_banner(False)
        pause = root.locator("#pause")
        activate(pause)
        expect(pause).to_have_text("Lanjut")
        activate(pause)
        page.wait_for_timeout(300)
        page.screenshot(path=zim.parent / f"{cart}-{label}.png", full_page=True)
        for key in moves:
            press(key)
        page.wait_for_timeout(350)
        page.screenshot(path=zim.parent / f"{cart}-won-{label}.png", full_page=True)
        check_banner(True)
        for asset in (f"{core}-legacy-wasm.data", f"game.{cart}"):
            assert any(url.endswith("/" + asset) for url in requests[offset:]), requests[offset:]
        assert not any(u.endswith(".data") and core not in u for u in requests[offset:])
        press("S" if not i else "B")
        check_banner(False)
        activate(root.locator("header a"))
        expect(cards).to_have_count(4)
    activate(cards.nth(2))
    expect(root.locator("#wasm")).to_have_attribute("data-status", "lulus")
    print(label, "passed: NES, GB, HTML5, pause, controls, 0 external requests")
