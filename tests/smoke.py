"""Exercise the actual ZIM through Kiwix Serve. No web source directory is served."""
import argparse
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import time
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]



def collection(page, label):
    cards = page.locator(".card")
    expect(cards).to_have_count(2)
    expect(page.locator("input")).to_be_visible()
    page.wait_for_function("Array.from(document.images).every(img => img.naturalWidth > 0)")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.screenshot(path=ROOT / f"dist/catalog-{label}.png", full_page=True)
    search = page.locator("input")
    search.fill("xyz")
    expect(page.locator("[role=status]")).to_be_visible()
    search.fill("surut")
    expect(cards.first).to_be_hidden()
    cards.last.click()
    expect(page.locator(".board button")).to_have_count(8)
    page.locator(".board button").first.click()
    page.locator(".board button").nth(1).click()
    expect(page.locator("#status")).to_contain_text("1 langkah")
    page.locator("#again").click()
    expect(page.locator("#status")).to_contain_text("0 langkah")
    page.go_back()
    page.locator("input").fill("")
    cards.first.click()


def play(browser, base, mobile, zim):
    context = browser.new_context(
        viewport={"width": 390, "height": 844} if mobile else {"width": 1200, "height": 900},
        has_touch=mobile, service_workers="block",
    )
    errors = []
    requests = []
    early_frame_loads = []

    def local_only(route):
        url = route.request.url
        if url.startswith(base + "/"):
            requests.append(url)
            route.continue_()
        else:
            errors.append("External request: " + url)
            route.abort()

    context.route("**/*", local_only)
    page = context.new_page()

    def browser_error(error):
        # Kiwix polls its toolbar every 250 ms even between iframe documents.
        # Distinguish its transient scroll read from errors inside the archive.
        stack = error.stack or ""
        if ("scrollTop" in str(error) and "updateToolbarVisibilityState" in stack
                and base + "/skin/viewer.js" in stack):
            print("Kiwix toolbar warning during navigation:", stack)
        elif ("on_content_load is not defined" in str(error)
              and "HTMLIFrameElement.onload (" + base + "/viewer#" + zim.stem + "/index.html:" in stack
              and not early_frame_loads):
            # Kiwix attaches onload to its empty iframe before deferred viewer.js
            # defines the callback. Confirm the viewer actually recovered below.
            early_frame_loads.append(stack)
            print("Kiwix initial iframe warning:", stack)
        else:
            errors.append(stack or str(error))

    def verify_browser():
        if early_frame_loads:
            page.wait_for_function("""stem => typeof window.on_content_load === 'function'
                && document.querySelector('#content_iframe')?.contentWindow.location.pathname
                    .startsWith('/content/' + stem + '/')""", arg=zim.stem)
        assert not errors, errors

    page.on("pageerror", browser_error)
    page.on("console", lambda msg: print(msg.text) if msg.type == "error" else None)
    page.set_default_timeout(8000)
    label = "touch" if mobile else "desktop"
    try:
        page.goto(base + "/content/" + zim.stem + "/")
        if zim.stem in ("solz-phase4-2", "solz-phase5-1"):
            from retro_play import retro_play
            retro_play(page, base, zim, mobile, requests)
            verify_browser()
            return
        if zim.stem == "solz-phase3-input":
            from dos_play import dos_play
            dos_play(page, base, zim, mobile, requests)
            verify_browser()
            return
        if zim.stem == "solz-phase2":
            from flash_play import flash_play
            flash_play(page, base, zim, mobile, requests)
            verify_browser()
            return
        if zim.stem == "solz-phase1":
            collection(page, label)
        for probe in ["js", "wasm", "worker", "storage", "db"]:
            expect(page.locator("#" + probe)).to_have_attribute("data-status", "lulus")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        cells = page.locator("#board button")
        expect(cells).to_have_count(9)
        page.screenshot(path=ROOT / f"dist/{label}.png", full_page=True)
        before = cells.evaluate_all("bs => bs.map(b => b.ariaPressed)")
        if mobile:
            cells.first.tap()
        else:
            cells.first.press("Enter")
        expect(page.locator("#moves")).to_have_text("01")
        expect(page.locator("#audio")).to_have_attribute("data-status", "lulus")
        after = cells.evaluate_all("bs => bs.map(b => b.ariaPressed)")
        assert [i for i in range(9) if before[i] != after[i]] == [0, 1, 3]
        page.reload()
        expect(page.locator("#moves")).to_have_text("01")
        assert cells.evaluate_all("bs => bs.map(b => b.ariaPressed)") == after
        page.locator("#reset").click()
        for level, count in enumerate([3, 5, 7], 1):
            expect(page.locator("#stage")).to_have_text(f"ORBIT {level:02} / 03")
            for _ in range(count):
                page.locator("#hint").click()
                page.locator("#board .hint").click()
            expect(page.locator("#next")).to_be_visible()
            expect(page.locator("#best")).to_have_text(f"{count:02}")
            page.locator("#next").click()
        page.reload()
        expect(page.locator("#best")).to_have_text("03")
        expect(page.locator("#moves")).to_have_text("00")
        # Also check the iframe route used by the Kiwix library.
        page.goto(base + "/viewer#" + zim.stem + "/index.html")
        viewer = page.frame_locator("#content_iframe")
        if zim.stem == "solz-phase1":
            # Let Kiwix synchronize the iframe with its own toolbar before
            # following links. Early clicks can race the initial hash update.
            expect(page).to_have_title("Orbit Arcade · SolZ", timeout=15000)
            expect(viewer.locator("input")).to_be_visible()
            viewer.get_by_role("link", name="Sun Circuit", exact=False).press("Enter")
        expect(viewer.locator("#best")).to_have_text("03")
        expect(viewer.locator("#worker")).to_have_attribute("data-status", "lulus")
        expect(viewer.locator("#wasm")).to_have_attribute("data-status", "lulus")
        viewer.locator("#board button").first.click()
        expect(viewer.locator("#moves")).to_have_text("01")
        expect(viewer.locator("#audio")).to_have_attribute("data-status", "lulus")
        for item in ("style.css", "app.js", "hints.js", "flip.wasm"):
            assert any(u.endswith("/" + item) for u in requests), item
        verify_browser()
        print(label, "passed: viewer, 3 orbits, audio, IndexedDB, reload, worker, WASM, 0 external requests")
    except Exception:
        print(errors, page.url, page.locator("body").inner_text()[:1000])
        page.screenshot(path=ROOT / f"dist/error-{label}.png", full_page=True)
        raise
    finally:
        context.close()


def run(args):
    zim = ROOT / "dist" / ("solz-phase1.zim" if args.collection else "solz-phase0.zim")
    wasm = "/games/g001/flip.wasm" if args.collection else "/flip.wasm"
    if args.flash:
        zim = ROOT / "dist/solz-phase2.zim"
        wasm = "/games/g002/flip.wasm"
    if args.dos:
        zim = ROOT / "dist/solz-phase3-input.zim"
        wasm = "/dos/wdosbox.wasm"
    if args.retro:
        zim = ROOT / "dist/solz-phase4-2.zim"
        wasm = "/games/g005/flip.wasm"
    if args.ps1:
        zim = ROOT / "dist/solz-phase5-1.zim"
        wasm = "/games/g003/flip.wasm"
    with zim.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    command = [args.kiwix, "--address=" + args.address, f"--port={port}", str(zim)]
    server = subprocess.Popen(command, cwd=zim.parent)
    try:
        for _ in range(80):
            if server.poll() is not None:
                raise RuntimeError("kiwix-serve exited before startup")
            try:
                with urlopen(base + "/content/" + zim.stem + wasm, timeout=2) as response:
                    assert response.headers.get_content_type() == "application/wasm"
                break
            except OSError:
                time.sleep(.1)
        else:
            raise TimeoutError("kiwix-serve did not return the module")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=args.chrome,
                                        args=["--enable-unsafe-swiftshader"] if args.retro or args.ps1 else [])
            try:
                for mobile in (False, True):
                    play(browser, base, mobile, zim)
                result = {"browser": browser.version, "sha256": digest, "profiles": ["desktop", "touch"]}
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
    with zim.open("rb") as stream:
        assert digest == hashlib.file_digest(stream, "sha256").hexdigest()
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kiwix", default="kiwix-serve")
    parser.add_argument("--chrome", help="Path to a Chromium-based browser")
    parser.add_argument("--address", default="127.0.0.1", choices=["127.0.0.1", "ipv4"],
                        help="Use ipv4 only in an isolated test container without interface enumeration")
    parser.add_argument("--collection", action="store_true")
    parser.add_argument("--flash", action="store_true")
    parser.add_argument("--dos", action="store_true")
    parser.add_argument("--retro", action="store_true")
    parser.add_argument("--ps1", action="store_true")
    run(parser.parse_args())
