"""Play the original DOS program through its VGA framebuffer."""
from pathlib import Path
import time

from playwright.sync_api import expect


def dos_play(page, base, zim, mobile, requests):
    label = "touch" if mobile else "desktop"
    root = page
    if not mobile:
        page.goto(base + "/viewer#" + zim.stem + "/index.html")
        root = page.frame_locator("#content_iframe")
        expect(page).to_have_title("Orbit Arcade · SolZ", timeout=15000)
    cards = root.locator(".card")
    expect(cards).to_have_count(3)
    expect(cards.first).to_contain_text("Kargo Bulan")
    for img in root.locator(".card img").all():
        expect(img).to_have_js_property("complete", True)
        assert img.evaluate("el => el.naturalWidth > 0")
    assert not any("/dos/" in url for url in requests)

    def activate(button):
        if mobile:
            button.tap()
        else:
            button.click()

    activate(cards.first)
    activate(root.locator("#start"))
    expect(root.locator("[role=status]")).to_have_text("DOSBox aktif", timeout=20000)
    canvas = root.locator("canvas")
    assert canvas.evaluate("c => c.ownerDocument.documentElement.scrollWidth <= c.ownerDocument.defaultView.innerWidth")

    def wait_pixel(x, y, green=False):
        end = time.monotonic() + 10
        while time.monotonic() < end:
            rgb = canvas.evaluate("""(c, [x, y]) =>
                Array.from(c.getContext('2d').getImageData(x,y,1,1).data).slice(0,3)""", [x, y])
            is_green = rgb[1] > 120 and rgb[0] < 30 and rgb[2] < 30
            if (green and is_green) or (not green and min(rgb) > 230):
                return
            page.wait_for_timeout(35)
        raise AssertionError(f"Unexpected VGA pixel at {x},{y}: {rgb}")

    def rover(col, row):
        wait_pixel(32 * col + 14, 24 * row + 29)

    def press(key):
        codes = {"U": ("ArrowUp", 265), "D": ("ArrowDown", 264), "L": ("ArrowLeft", 263),
                 "R": ("ArrowRight", 262), "S": ("Space", 32), "E": ("Enter", 257)}
        name, code = codes[key]
        if mobile:
            root.locator(f'[data-key="{code}"]').tap()
        else:
            page.keyboard.press(name)

    rover(2, 3)
    page.screenshot(path=Path(zim).parent / f"dos-{label}.png", full_page=True)
    pause = root.locator("#pause")
    activate(pause)
    expect(pause).to_have_text("Lanjut")
    activate(pause)
    press("R")
    rover(3, 3)
    press("S")
    rover(2, 3)
    for col, row, moves, following in [
        (2, 3, "RRRR", (3, 5)),
        (3, 5, "UULURRRR", (7, 4)),
        (7, 4, "LLDLUURULL", None),
    ]:
        for move in moves[:-1]:
            press(move)
            col += (move == "R") - (move == "L")
            row += (move == "D") - (move == "U")
            rover(col, row)
        press(moves[-1])
        if following:
            rover(*following)
    wait_pixel(0, 0, green=True)
    press("E")
    rover(2, 3)
    for asset in ("game.jsdos", "dos/emulators.js", "dos/wdosbox.js", "dos/wdosbox.wasm"):
        assert any(url.endswith("/" + asset) for url in requests), asset
    assert not any("/ruffle/" in url for url in requests)
    activate(root.locator("header a"))
    activate(cards.nth(1))
    expect(root.locator("#wasm")).to_have_attribute("data-status", "lulus")
    print(label, "passed: DOSBox, 3 deliveries, pause, reset, replay, HTML5, 0 external requests")
