"""Browser smoke test for the primary local UI, with external requests blocked."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from time import monotonic, sleep

import requests
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8762"
OFFLINE_SERVER = """
import ipaddress
import sys
def block_outbound(event, args):
    if event == "socket.connect":
        address = args[1]
        if isinstance(address, tuple) and not ipaddress.ip_address(address[0]).is_loopback:
            print("Blocked backend outbound socket.connect", flush=True)
            raise OSError("Outbound connections disabled for offline smoke test")
sys.addaudithook(block_outbound)
import uvicorn
uvicorn.run("api_server:app", host="127.0.0.1", port=8762)
"""


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--python", type=Path, required=True)
    args.add_argument("--scan", type=Path, default=ROOT/"data/release/public_hc18_demo.dcm")
    args.add_argument("--output", type=Path, default=ROOT/"output/radverify-release/frontend-2.0.1")
    args.add_argument("--baseline", type=Path)
    options = args.parse_args()
    out = options.output
    out.mkdir(parents=True, exist_ok=True)
    key = secrets.token_urlsafe(32)
    database = ROOT / "data/recovery" / f"browser-{secrets.token_hex(8)}.db"
    env = dict(os.environ, RADVERIFY_API_KEY=key, RADVERIFY_DEVICE="cuda",
               RADVERIFY_ENABLE_GEMINI="0", RADVERIFY_RETAIN_CASES="0", RADVERIFY_CASE_DB=str(database))
    with (out/"backend.log").open("wb") as log:
        api = subprocess.Popen([str(options.python.resolve()), "-c", OFFLINE_SERVER],
                               cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = monotonic()+120
            while True:
                try:
                    if requests.get(URL+"/health", timeout=2).ok:
                        break
                except requests.RequestException:
                    pass
                if api.poll() is not None or monotonic() > deadline:
                    raise RuntimeError("Local API did not start")
                sleep(.5)
            browser_test(out, options.scan, key, options.baseline)
        finally:
            api.terminate()
            api.wait(timeout=20)
    assert b"Blocked backend outbound socket.connect" not in (out/"backend.log").read_bytes()


def browser_test(out, scan, key, baseline):
    errors, blocked, responses = [], [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width":1440,"height":960},accept_downloads=True)
        def route(handler):
            url = handler.request.url
            if url.startswith(("http://127.0.0.1:", "data:", "blob:")):
                handler.continue_()
            else:
                blocked.append(url)
                handler.abort()
        if baseline:
            handler = partial(SimpleHTTPRequestHandler, directory=str(baseline.resolve()))
            with ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
                thread=threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    page.goto(f"http://127.0.0.1:{server.server_port}/")
                    expect(page.locator("#scanInput")).to_have_count(1)
                    page.evaluate("document.fonts.ready")
                    page.screenshot(path=out/"before.png",full_page=True)
                finally:
                    server.shutdown()
        page.route("**/*",route)
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.on("console",lambda message: errors.append(message.text) if message.type=="error" and
                "415" not in message.text else None)
        page.on("response",lambda response: responses.append((response.request.method,response.url,response.status)))
        page.goto(URL)
        expect(page.locator("#backendStatus")).to_contain_text("online")
        page.evaluate("document.fonts.ready")
        page.screenshot(path=out/"after.png",full_page=True)
        page.locator("#openSignIn").click()
        page.locator("#localKey").fill(key)
        page.locator("#loginOk").click()
        expect(page.locator("#backendStatus")).to_contain_text("phase3")
        expect(page.locator("#backendStatus")).to_contain_text("CUDA")
        expect(page.locator("#backendStatus")).to_contain_text("ready")
        page.locator("#reportFile").set_input_files({"name":"report.txt","mimeType":"text/plain",
            "buffer": b"Synthetic research demonstration. HC: 175 mm. BPD: 45 mm. AC: 150 mm. FL: 32 mm."})
        page.locator("#scanInput").set_input_files({"name":"invalid.png","mimeType":"image/png","buffer":b"invalid image signature"})
        page.locator("#startBtn").click()
        expect(page.locator("#analysisMessage")).to_contain_text("signature",timeout=20000)
        page.locator("#scanInput").set_input_files(scan)
        page.locator("#planeReviewed").check()
        page.locator("#startBtn").click()
        expect(page.get_by_text("Experimental Phase 3 classification",exact=False)).to_be_visible(timeout=150000)
        expect(page.get_by_text("Experimental Phase 3 classification",exact=False)).to_contain_text("CUDA")
        expect(page.get_by_text("OOD gate unavailable",exact=True)).to_be_visible()
        page.screenshot(path=out/"analysis.png",full_page=True)
        page.locator("#nav-discrepancy").click()
        expect(page.get_by_text("Unverifiable",exact=True)).to_have_count(4)
        page.screenshot(path=out/"evidence.png",full_page=True)
        page.locator("#nav-export").click()
        for kind in ("Json","Pdf"):
            with page.expect_download() as event:
                page.locator("#download"+kind).click()
            downloaded = Path(event.value.path()).read_bytes()
            (out/("analysis."+kind.lower())).write_bytes(downloaded)
            if kind=="Pdf":
                assert downloaded.startswith(b"%PDF")
            else:
                result=json.loads(downloaded)
                assert result["research"]["classification"]["device"]=="cuda"
                assert result["research"]["ood"]["status"]=="unavailable"
                assert all(value["finding_status"]=="unverifiable" for value in result["findings"].values())
                assert b"Synthetic research demonstration" not in downloaded
        page.locator("#nav-history").click()
        expect(page.locator("#openCase-0")).to_be_visible()
        page.locator("#openCase-0").click()
        expect(page.get_by_text("OOD gate unavailable",exact=True)).to_be_visible()
        page.locator("#nav-history").click()
        page.once("dialog",lambda dialog:dialog.accept())
        page.locator("#deleteCase-0").click()
        expect(page.get_by_text("No analyses available.")).to_be_visible()
        mobile=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        mobile.route("**/*",route)
        mobile.goto(URL)
        mobile.locator("#sidebarToggle").click()
        expect(mobile.locator(".sidebar")).to_have_attribute("data-open", "true")
        mobile.locator("#nav-history").click()
        expect(mobile.get_by_role("heading", name="History & Archive")).to_be_visible()
        mobile.screenshot(path=out/"mobile.png",full_page=True)
        browser.close()
    (out/"browser-results.json").write_text(json.dumps(dict(errors=errors,blocked_external=blocked,
        responses=responses), indent=2),encoding="utf-8")
    assert not errors, errors
    assert not blocked, blocked
    assert not [row for row in responses if row[2]>=400 and row[2]!=415], responses
    print("Browser workflow passed with external browser requests blocked.")


if __name__=="__main__":
    main()
