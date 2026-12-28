"""Check real pixels from the Ruffle stage, not DOM events pretending to play."""
from io import BytesIO
from time import monotonic

from PIL import Image
from playwright.sync_api import expect


def flash_play(page, base, zim, mobile, requests):
    label = "touch" if mobile else "desktop"
    if mobile:
        root = page
    else:
        page.goto(base + "/viewer#" + zim.stem + "/index.html")
        root = page.frame_locator("#content_iframe")
        expect(page).to_have_title("Orbit Arcade · SolZ", timeout=15000)
    cards = root.locator(".card")
    expect(cards).to_have_count(3)
    for img in root.locator(".art img").all():
        expect(img).to_have_js_property("complete", True)
        assert img.evaluate("el => el.src.startsWith('data:image/') && el.naturalWidth > 0")
    assert len(root.locator(".art img").all()) == 3
    page.screenshot(path=zim.parent / f"shelf-{label}.png", full_page=True)
    # Simulate the failed first paint reported on Android. A retry should
    # load the original image from the ZIM without reloading the page.
    image = cards.first.locator("img")
    image.evaluate("el => { el.src = 'data:image/png;base64,AA=='; }")
    expect(image).to_have_attribute("src", "games/g001/orbit.png")
    expect(image).to_have_js_property("complete", True)
    assert image.evaluate("el => el.naturalWidth > 0")
    cards.first.click()
    start = root.locator("#start")
    expect(start).to_be_visible()
    assert not any(url.endswith(".wasm") for url in requests)
    start.tap() if mobile else start.click()
    expect(root.locator("#stage")).to_have_attribute("data-ready", "yes", timeout=30000)
    player = root.locator("ruffle-player")
    assert player.evaluate("p => p.ruffle().metadata.numFrames") == 7
    player.scroll_into_view_if_needed()
    box = player.bounding_box()
    scale = min(box["width"], box["height"]) / 480
    dx = (box["width"] - 480 * scale) / 2
    dy = (box["height"] - 480 * scale) / 2

    def press(x, y):
        point = (box["x"] + dx + x*scale, box["y"] + dy + y*scale)
        if mobile:
            page.touchscreen.tap(*point)
        else:
            page.mouse.click(*point)

    def wait_frame(progress, end=False):
        # Read the five mint progress segments and the yellow restart button.
        deadline = monotonic() + 10
        while monotonic() < deadline:
            # Software rendering may show Ruffle's dismissible performance notice.
            warning = player.locator("#hardware-acceleration-modal")
            if warning.is_visible():
                warning.click(position={"x": 3, "y": 5})
            pic = Image.open(BytesIO(player.screenshot())).convert("RGB")
            def rgb(x, y):
                return pic.getpixel((round(dx + scale*x), round(dy + scale*y)))
            count = sum(rgb(159+40*i, 28)[1] > 180 for i in range(5))
            if (count == progress and (rgb(140, 377)[0] > 200) == end
                    and (end or rgb(240, 171)[0] > 35)):
                return
        raise AssertionError(f"Flash frame did not reach {progress=}, {end=}")

    wait_frame(0)
    page.screenshot(path=zim.parent / f"orbit-{label}.png")
    press(90, 370)
    wait_frame(0, True)
    press(240, 377)
    wait_frame(0)
    for level, x in enumerate((240, 90, 390, 390, 90), 1):
        press(x, 370)
        wait_frame(level, level == 5)
    press(240, 377)
    wait_frame(0)
    assert any("/ruffle/" in u and u.endswith(".wasm") for u in requests)
    assert any(u.endswith("/orbit.swf") for u in requests)
    root.get_by_role("link", name="← Koleksi").click()
    expect(cards).to_have_count(3)
    cards.nth(1).click()
    expect(root.locator("#wasm")).to_have_attribute("data-status", "lulus")
    print(label, "passed: covers, local Ruffle, lose/retry, 5 orbits, win/replay, HTML5 handoff")
