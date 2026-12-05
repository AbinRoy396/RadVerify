from pathlib import Path
from time import monotonic, sleep
import os

import requests
from playwright.sync_api import expect, sync_playwright

out = Path("output/radverify-release")
base = f"http://127.0.0.1:{int(os.getenv("RADVERIFY_API_PORT", "8000"))}"
key = os.environ.get("RADVERIFY_API_KEY")
if not key:
    raise RuntimeError("Set the same local API key used to start the servers")
out.mkdir(parents=True, exist_ok=True)
deadline = monotonic() + 80
while True:
    try:
        requests.get(base + "/health", timeout=2).raise_for_status()
        break
    except requests.RequestException:
        if monotonic() > deadline:
            raise
        sleep(1)
with sync_playwright() as browser:
    chromium = browser.chromium.launch(channel="msedge", headless=True)
    page = chromium.new_page(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
    page.goto(os.getenv("RADVERIFY_SMOKE_UI_URL", "http://127.0.0.1:8501/"))
    expect(page.get_by_role("heading", name="RadVerify", exact=True)).to_be_visible(timeout=30000)
    page.screenshot(path=out/"workspace.png", full_page=True)
    page.locator("input[type=file]").first.set_input_files("data/release/public_hc18_demo.dcm")
    page.get_by_role("textbox", name="Radiology report").fill("Software demonstration. The reported head circumference is 175 mm.")
    page.get_by_text("I reviewed this frame", exact=False).click()
    page.get_by_role("button", name="Start analysis").click()
    refresh = page.get_by_role("button", name="Refresh analysis status")
    expect(refresh).to_be_visible(timeout=15000)
    for _ in range(27):
        if page.get_by_role("heading", name="Verification evidence").is_visible():
            break
        page.wait_for_timeout(3000)
        refresh.click()
    expect(page.get_by_role("heading", name="Verification evidence")).to_be_visible(timeout=10000)
    page.get_by_text("Experimental head circumference", exact=True).click()
    page.screenshot(path=out/"workspace-result.png", full_page=True)
    for name, signature in (("PDF", b"%PDF-"), ("JSON", b"{")):
        with page.expect_download() as download:
            page.get_by_role("button", name="Download " + name).click()
        assert Path(download.value.path()).read_bytes().startswith(signature)
    page.get_by_role("button", name="Delete analysis").click()
    expect(page.get_by_role("heading", name="Verification evidence")).to_have_count(0)
    chromium.close()
print("Browser workflow passed: public upload, native analysis, JSON/PDF download and deletion.")
