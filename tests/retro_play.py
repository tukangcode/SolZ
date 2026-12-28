"""Play both cartridge programs and inspect the rendered game screens."""
from io import BytesIO
import json
from time import monotonic

from PIL import Image
from playwright.sync_api import expect


def retro_play(page, base, zim, mobile, requests):
    root = page
    label = "touch" if mobile else "desktop"
    # Measure real PCM submitted by the core. The diagnostic oscillator does
    # not use AudioBufferSourceNode and cannot make this assertion pass.
    page.add_init_script("""{
        const original = AudioBufferSourceNode.prototype.start;
        window.pcmPeak = 0;
        AudioBufferSourceNode.prototype.start = function(...args) {
            if (this.buffer) {
                const samples = this.buffer.getChannelData(0);
                let lo = 1, hi = -1;
                for (const sample of samples) {
                    lo = Math.min(lo, sample);
                    hi = Math.max(hi, sample);
                }
                window.pcmPeak = Math.max(window.pcmPeak, hi - lo);
            }
            return original.apply(this, args);
        };
    }""")
    if not mobile:
        page.goto(base + "/viewer#" + zim.stem + "/index.html")
        root = page.frame_locator("#content_iframe")
        expect(page).to_have_title("Orbit Arcade 4.1 · SolZ", timeout=15000)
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

    def click(selector):
        activate(root.locator(selector))

    def upload(raw):
        root.locator("#file").set_input_files({
            "name": "test.solzsave", "mimeType": "application/octet-stream", "buffer": raw,
        })
        click("#apply")

    previous = None
    for i, (name, core, cart, moves) in enumerate([
        ("Rute Senja", "fceumm", "nes", "RRRUURRRRDDDLLL"),
        ("Kebun Pagi", "gambatte", "gb", "AULARRADDALLA"),
    ]):
        expect(cards.nth(i)).to_contain_text(name)
        offset = len(requests)
        activate(cards.nth(i))
        expect(root.locator("#start")).to_contain_text("Mainkan")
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
        def mixer():
            return canvas.evaluate("""() => {
                const ctx = player.Module.AL.currentCtx;
                return [ctx.audioCtx.state, Object.values(ctx.sources)[0].gain.gain.value];
            }""")

        assert canvas.evaluate("() => player.gameManager.getSaveFilePath().includes(document.body.dataset.digest)")
        click("#mute")
        assert mixer()[1] == 0
        click("#mute")
        click("#test")
        expect(root.locator("#note")).to_contain_text("Tes audio terkirim")
        state, volume = mixer()
        assert state == "running" and .59 < volume < .61
        pause = root.locator("#pause")
        activate(pause)
        expect(pause).to_have_text("Lanjut")
        activate(pause)
        page.wait_for_timeout(300)
        page.screenshot(path=zim.parent / f"{cart}-{label}.png", full_page=True)
        canvas.evaluate("() => { window.pcmPeak = 0; }")
        for key in moves:
            press(key)
        page.wait_for_timeout(350)
        page.screenshot(path=zim.parent / f"{cart}-won-{label}.png", full_page=True)
        check_banner(True)
        peak = canvas.evaluate("() => window.pcmPeak")
        assert peak > .005, (core, "no cartridge audio", peak)
        print(label, core, "PCM peak-to-peak", round(peak, 4))
        for asset in (f"{core}-legacy-wasm.data", f"game.{cart}"):
            assert any(url.endswith("/" + asset) for url in requests[offset:]), requests[offset:]
        assert not any(u.endswith(".data") and core not in u for u in requests[offset:])
        click("#library")
        slot1, slot2 = '[data-slot="1"] ', '[data-slot="2"] '
        click(slot1 + ".write")
        msg = root.locator("#message")
        expect(msg).to_have_text("Slot 1 tersimpan.")
        click(slot1 + ".write")
        click("#no")
        click(slot1 + ".send")
        with page.expect_download() as download:
            click("#download")
        assert download.value.suggested_filename.endswith(".solzsave")
        backup = download.value.path().read_bytes()
        assert json.loads(backup)["core"] == core
        click("#cancel")
        click("#close")
        # A fresh emulator must restore the win on re-entry. An emulator
        # teardown can otherwise silently replace the autosave with a reset.
        click("#back")
        expect(cards).to_have_count(4)
        activate(cards.nth(i))
        expect(root.locator("#start")).to_contain_text("Lanjutkan")
        expect(root.locator("#last")).to_contain_text("Otomatis")
        click("#start")
        expect(root.locator("#status")).to_have_text("Siap", timeout=30000)
        check_banner(True)
        press("S" if not i else "B")
        check_banner(False)
        click("#library")
        click("#import")
        if previous:
            upload(previous)
            expect(msg).to_contain_text("kartrid lain")
        broken = json.loads(backup)
        broken["time"] += 1
        upload(json.dumps(broken).encode())
        expect(msg).to_contain_text("rusak")
        if mobile:
            click("#alternate summary")
            root.locator("#code").fill(backup.decode())
            click("#apply")
        else:
            upload(backup)
        previous = backup
        expect(msg).to_have_text("Slot 2 tersimpan.")
        page.screenshot(path=zim.parent / f"{cart}-saves-{label}.png", full_page=True)
        click(slot2 + ".read")
        click("#yes")
        check_banner(True)
        press("S" if not i else "B")
        check_banner(False)
        activate(root.locator("header a"))
        expect(cards).to_have_count(4)
    activate(cards.nth(2))
    expect(root.locator("#wasm")).to_have_attribute("data-status", "lulus")
    print(label, "passed: NES, GB, HTML5, controls, audio, slots, continue, export/import, 0 external requests")
