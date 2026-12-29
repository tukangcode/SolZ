"""Play the console demos and inspect their audio and rendered screens."""
from io import BytesIO
import json
import re
from time import monotonic

from PIL import Image
from playwright.sync_api import expect


def retro_play(page, base, zim, mobile, requests):
    ps1 = zim.stem == "solz-phase5-1"
    count = 4 if ps1 else 6
    title = "Orbit Arcade 5.1" if ps1 else "Orbit Arcade 4.2"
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
        expect(page).to_have_title(title + " · SolZ", timeout=15000)
    cards = root.locator(".card")
    expect(cards).to_have_count(count)
    for img in root.locator(".card img").all():
        expect(img).to_have_js_property("complete", True)
        assert img.evaluate("img => img.naturalWidth > 0")
    assert not any("/retro/" in url for url in requests)
    page.screenshot(path=zim.parent / f"{zim.stem}-shelf-{label}.png", full_page=True)

    def press(key):
        codes = {"U": ("ArrowUp", 4), "D": ("ArrowDown", 5), "L": ("ArrowLeft", 6),
                 "R": ("ArrowRight", 7), "A": ("x", 8), "B": ("z", 0), "S": ("Enter", 3),
                 "Q": ("q", 10), "E": ("e", 11), "T": ("s", 9), "X": ("a", 1)}
        name, code = codes[key]
        if mobile:
            root.locator(f'button[data-id="{code}"]').tap()
        else:
            page.keyboard.press(name, delay=90)
        # On software WebGL runners, let the core poll the released button
        # before the next step, including two identical consecutive moves.
        button = root.locator(f'button[data-id="{code}"]')
        expect(button).not_to_have_class(re.compile(r"\bdown\b"))
        button.evaluate("""() => new Promise((resolve, reject) => {
            const frame = () => player.gameManager.functions.getFrameNum();
            const start = frame(), deadline = performance.now() + 3000;
            function poll() {
                if (frame() - start >= 3) resolve();
                else if (performance.now() > deadline) reject(Error("Emulator stalled after input"));
                else requestAnimationFrame(poll);
            }
            poll();
        })""")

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
    games = [
        ("Puncak Neon", "pcsx_rearmed", "ps1", "RAUULLBDDDDBRRRRBUUUUB", "S")
    ] if ps1 else [
        ("Teluk Mutiara", "mgba", "gbc", "RRURRDRDDLDLLLULL", "B"),
        ("Lintas Awan", "mgba", "gba", "AQAEAEAAQA", "S"),
        ("Rute Senja", "fceumm", "nes", "RRRUURRRRDDDLLL", "S"),
        ("Kebun Pagi", "gambatte", "gb", "AULARRADDALLA", "B"),
    ]
    for i, (name, core, cart, moves, reset) in enumerate(games):
        expect(cards.nth(i)).to_contain_text(name)
        offset = len(requests)
        activate(cards.nth(i))
        expect(root.locator("#start")).to_contain_text("Mainkan")
        activate(root.locator("#start"))
        expect(root.locator("[role=status]")).to_have_text("Siap", timeout=30000)
        canvas = root.locator("#game canvas.ejs_canvas")
        expect(canvas).to_be_visible()
        expect(root.locator("button.shoulder")).to_have_count({"ps1":4,"gba":2}.get(cart, 0))
        assert canvas.evaluate("c => c.ownerDocument.documentElement.scrollWidth <= c.ownerDocument.defaultView.innerWidth")
        # Inspect the LULUS banner drawn by the cartridge, not the wrapper.
        def check_banner(won):
            deadline = monotonic() + 5
            while monotonic() < deadline:
                frame = Image.open(BytesIO(canvas.screenshot())).convert("RGB")
                if ps1:
                    crop = frame.resize((320, 240)).crop((120, 26, 201, 48))
                elif cart == "gba":
                    crop = frame.resize((240, 160)).crop((89, 134, 150, 152))
                elif cart == "nes":
                    crop = frame.resize((256, 224)).crop((106, 42, 150, 55))
                else:
                    crop = frame.resize((160, 144)).crop((55, 126, 97, 137))
                rgb = crop.get_flattened_data() if hasattr(crop, "get_flattened_data") else crop.getdata()
                pixels = sum(max(p) < 110 if cart == "gb" else min(p) > 155 for p in rgb)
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
        print(label, cart, core, "PCM peak-to-peak", round(peak, 4))
        if ps1:
            pages = {int(u.split(".")[-2]) for u in requests[offset:] if u.endswith(".part")}
            assert {0, 126, 127} <= pages and len(pages) <= 16, pages
            assert not any(u.endswith(".iso") for u in requests[offset:])
            print(label, "PS1 boot pages", sorted(pages), "of 128")
        for asset in (f"{core}-legacy-wasm.data", "game.iso.0.part" if ps1 else f"game.{cart}"):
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
        expect(cards).to_have_count(count)
        activate(cards.nth(i))
        expect(root.locator("#start")).to_contain_text("Lanjutkan")
        expect(root.locator("#last")).to_contain_text("Otomatis")
        click("#start")
        expect(root.locator("#status")).to_have_text("Siap", timeout=30000)
        check_banner(True)
        press(reset)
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
        if ps1:
            press("T")
            click("#library")
            click("#cardOut")
            with page.expect_download() as download:
                click("#download")
            assert download.value.suggested_filename.endswith(".mcr")
            raw = download.value.path().read_bytes()
            assert len(raw) == 131072 and raw[:2] == b"MC" and raw[128] == 0x51
            assert raw[8704:8706] == b"N\x01" and raw[8707] == 15
            click("#cancel")
            click("#close")
            click("#back")
            expect(cards).to_have_count(count)
            activate(cards.nth(i))
            click("#new")
            click("#yes")
            expect(root.locator("#status")).to_have_text("Siap", timeout=30000)
            page.wait_for_timeout(600)
            check_banner(False)
            press("X")
            check_banner(True)
            press(reset)
            press("T")
            check_banner(False)
            click("#library")

            def insert_card(data):
                root.locator("#cardFile").set_input_files({
                    "name":"backup.mcr", "mimeType":"application/octet-stream", "buffer":data,
                })

            insert_card(raw[:129] + b"\x01" + raw[130:])
            expect(msg).to_contain_text("rusak")
            insert_card(raw)
            click("#no")
            insert_card(raw)
            click("#yes")
            expect(msg).to_contain_text("Kartu dimuat")
            click("#close")
            press("X")
            check_banner(True)
            print(label, "passed: native PS1 card, new game, corrupt card rejection, export/import")
        press(reset)
        check_banner(False)
        activate(root.locator("header a"))
        expect(cards).to_have_count(count)
    if ps1:
        if mobile:
            # Simulate a reader with both storage APIs disabled for the CHD.
            page.add_init_script("""if (location.pathname.endsWith('/games/g002/index.html')) {
                for (const key of ['indexedDB', 'localStorage']) {
                    Object.defineProperty(window, key, {get() { throw new Error('storage blocked'); }});
                }
            }""")
        activate(cards.nth(1))
        expect(root.locator("#start")).to_contain_text("Mainkan")
        expect(root.locator("#start")).to_be_enabled()
        root.locator("#bios").set_input_files({"name":"bad.bin", "mimeType":"application/octet-stream",
                                               "buffer": b"too small"})
        expect(root.locator("#note")).to_contain_text("512 KiB")
        if mobile:
            expect(root.locator("#storageNotice")).to_contain_text("Penyimpanan sementara")
        click("#start")
        expect(root.locator("#status")).to_have_text("Siap", timeout=30000)
        page.wait_for_timeout(600)
        press("R")
        assert any(u.endswith("/game.chd") for u in requests)
        assert canvas.evaluate("() => player.gameManager.getSaveFile()[128]") == 0xa0
        click("#back")
        if mobile:
            expect(root.locator("#question")).to_contain_text("belum tersimpan")
            click("#yes")
        expect(cards).to_have_count(count)
    activate(cards.nth(2 if ps1 else len(games)))
    expect(root.locator("#wasm")).to_have_attribute("data-status", "lulus")
    print(label, "passed:", "PS1" if ps1 else "NES, GB, GBC, GBA",
          "HTML5, controls, audio, slots, continue, export/import, 0 external requests")
