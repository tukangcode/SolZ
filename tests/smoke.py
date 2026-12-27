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
ZIM = ROOT / "dist" / "solz-phase0.zim"


def play(browser, base, mobile):
    context = browser.new_context(
        viewport={"width": 390, "height": 844} if mobile else {"width": 1200, "height": 900},
        has_touch=mobile, service_workers="block",
    )
    errors = []
    requests = []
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
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: print(msg.text) if msg.type == "error" else None)
    page.set_default_timeout(8000)
    label = "touch" if mobile else "desktop"
    try:
        page.goto(base + "/content/" + ZIM.stem + "/")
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
        page.goto(base + "/viewer#" + ZIM.stem + "/index.html")
        viewer = page.frame_locator("#content_iframe")
        expect(viewer.locator("#best")).to_have_text("03")
        expect(viewer.locator("#worker")).to_have_attribute("data-status", "lulus")
        expect(viewer.locator("#wasm")).to_have_attribute("data-status", "lulus")
        viewer.locator("#board button").first.click()
        expect(viewer.locator("#moves")).to_have_text("01")
        expect(viewer.locator("#audio")).to_have_attribute("data-status", "lulus")
        for item in ("style.css", "app.js", "hints.js", "flip.wasm"):
            assert any(u.endswith("/" + item) for u in requests), item
        assert not errors, errors
        print(label, "passed: viewer, 3 orbits, audio, IndexedDB, reload, worker, WASM, 0 external requests")
    except Exception:
        print(errors, page.url, page.locator("body").inner_text()[:1000])
        page.screenshot(path=ROOT / f"dist/error-{label}.png", full_page=True)
        raise
    finally:
        context.close()


def run(args):
    digest = hashlib.sha256(ZIM.read_bytes()).hexdigest()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    command = [args.kiwix, "--address=" + args.address, f"--port={port}", str(ZIM)]
    server = subprocess.Popen(command, cwd=ZIM.parent)
    try:
        for _ in range(80):
            if server.poll() is not None:
                raise RuntimeError("kiwix-serve exited before startup")
            try:
                with urlopen(base + "/content/" + ZIM.stem + "/flip.wasm", timeout=2) as response:
                    assert response.headers.get_content_type() == "application/wasm"
                break
            except OSError:
                time.sleep(.1)
        else:
            raise TimeoutError("kiwix-serve did not return the module")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=args.chrome)
            try:
                for mobile in (False, True):
                    play(browser, base, mobile)
                result = {"browser": browser.version, "sha256": digest, "profiles": ["desktop", "touch"]}
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
    assert digest == hashlib.sha256(ZIM.read_bytes()).hexdigest()
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kiwix", default="kiwix-serve")
    parser.add_argument("--chrome", help="Path to a Chromium-based browser")
    parser.add_argument("--address", default="127.0.0.1", choices=["127.0.0.1", "ipv4"],
                        help="Use ipv4 only in an isolated test container without interface enumeration")
    run(parser.parse_args())
