"""Automated CDP screenshot capture script for the running Streamlit app at http://localhost:8501."""

import asyncio
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import websockets

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
STREAMLIT_URL = "http://localhost:8501"
OUTPUT_DIR = r"C:\Users\gawths\.gemini\antigravity-ide\brain\cc43ec47-a242-4aca-957c-392172a94b47"
TEMP_PROFILE = os.path.join(tempfile.gettempdir(), "chrome_cdp_profile_v3")


async def send_cdp(ws, method, params=None, msg_id=1):
    req = {"id": msg_id, "method": method, "params": params or {}}
    await ws.send(json.dumps(req))
    while True:
        resp = await ws.recv()
        data = json.loads(resp)
        if data.get("id") == msg_id:
            return data.get("result", {})


async def evaluate_js(ws, expr, msg_id=1):
    res = await send_cdp(ws, "Runtime.evaluate", {"expression": expr, "returnByValue": True}, msg_id)
    return res.get("result", {}).get("value")


async def capture_screenshot(ws, filename, msg_id=1):
    res = await send_cdp(ws, "Page.captureScreenshot", {"format": "png"}, msg_id)
    data = res.get("data")
    if data:
        img_bytes = base64.b64decode(data)
        out_path = os.path.join(OUTPUT_DIR, filename)
        with open(out_path, "wb") as f:
            f.write(img_bytes)
        print(f"Captured: {out_path} ({len(img_bytes)} bytes)")
        return out_path
    return None


async def scroll_to_text(ws, search_text, msg_id=1):
    js_code = f"""
    (() => {{
        const allElements = Array.from(document.querySelectorAll('h1, h2, h3, h4, h5, [data-testid="stHeading"], [data-testid="stMetric"], [data-testid="stDataFrame"], .badge-pill'));
        const el = allElements.find(e => e.innerText && e.innerText.includes("{search_text}"));
        if (el) {{
            el.scrollIntoView({{ behavior: 'instant', block: 'start' }});
            return true;
        }}
        const container = document.querySelector('[data-testid="stAppViewContainer"]') || document.querySelector('section[data-testid="stMain"]');
        if (container) {{
            container.scrollTop += 500;
            return true;
        }}
        return false;
    }})()
    """
    return await evaluate_js(ws, js_code, msg_id)


async def main():
    print("Launching headless Chrome with remote debugging on port 9222...")
    proc = subprocess.Popen(
        [
            CHROME_PATH,
            "--headless=new",
            "--remote-debugging-port=9222",
            f"--user-data-dir={TEMP_PROFILE}",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        # Wait for debugging port
        for _ in range(15):
            time.sleep(1)
            try:
                with urllib.request.urlopen("http://localhost:9222/json/version") as r:
                    if r.status == 200:
                        break
            except Exception:
                continue

        # Open tab to Streamlit
        req = urllib.request.Request(
            f"http://localhost:9222/json/new?{STREAMLIT_URL}",
            data=b"",
            method="PUT",
        )
        with urllib.request.urlopen(req) as resp:
            tab_info = json.loads(resp.read().decode())
        ws_url = tab_info["webSocketDebuggerUrl"]
        print(f"Connected to tab: {ws_url}")

        async with websockets.connect(ws_url, max_size=20 * 1024 * 1024) as ws:
            # Enable Page
            await send_cdp(ws, "Page.enable", msg_id=1)
            await send_cdp(ws, "DOM.enable", msg_id=2)

            # 1. 1920x1080 Viewport
            await send_cdp(
                ws,
                "Emulation.setDeviceMetricsOverride",
                {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False},
                msg_id=3,
            )

            # Wait for textarea to appear (complete hydration)
            print("Waiting for Streamlit form hydration...")
            for _ in range(30):
                await asyncio.sleep(1)
                has_textarea = await evaluate_js(ws, "Boolean(document.querySelector('textarea'))", msg_id=10)
                if has_textarea:
                    print("Form elements hydrated!")
                    break

            await asyncio.sleep(2)

            # Capture 01: New Evaluation Page (1920x1080)
            await capture_screenshot(ws, "01_new_evaluation_page_1920.png", msg_id=20)

            # Capture 02: 1366x768 Viewport
            await send_cdp(
                ws,
                "Emulation.setDeviceMetricsOverride",
                {"width": 1366, "height": 768, "deviceScaleFactor": 1, "mobile": False},
                msg_id=21,
            )
            await asyncio.sleep(1)
            await capture_screenshot(ws, "02_viewport_1366x768.png", msg_id=22)

            # Reset back to 1920x1080
            await send_cdp(
                ws,
                "Emulation.setDeviceMetricsOverride",
                {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False},
                msg_id=23,
            )
            await asyncio.sleep(1)

            # 3. Switch to Evaluation History in Sidebar
            print("Switching to Evaluation History...")
            await evaluate_js(
                ws,
                """
                (() => {
                    const labels = Array.from(document.querySelectorAll('label'));
                    const historyLabel = labels.find(el => el.innerText.includes('Evaluation History'));
                    if (historyLabel) {
                        historyLabel.click();
                        return true;
                    }
                    return false;
                })()
                """,
                msg_id=30,
            )
            await asyncio.sleep(3)

            # Capture 03: Saved Evaluation History with Dark Sidebar
            await capture_screenshot(ws, "03_saved_evaluation_history.png", msg_id=31)

            # Capture 04: Active Job Header & Upload Section (Completed Mode)
            await capture_screenshot(ws, "04_saved_job_active.png", msg_id=32)

            # 5. Scroll to Candidate Comparison
            print("Scrolling to Candidate Comparison...")
            await scroll_to_text(ws, "Candidate Comparison", msg_id=40)
            await asyncio.sleep(1)
            await capture_screenshot(ws, "05_candidate_comparison_dashboard.png", msg_id=41)

            # 6. Scroll to Detailed Candidate Evaluation
            print("Scrolling to Detailed Candidate Evaluation...")
            await scroll_to_text(ws, "Candidate Evaluation:", msg_id=50)
            await asyncio.sleep(1)
            await capture_screenshot(ws, "06_detailed_candidate_evaluation.png", msg_id=51)

            # 7. Scroll to Skills Assessment & Interview Guide
            print("Scrolling to Skills & Interview Guide...")
            await scroll_to_text(ws, "Skills Assessment", msg_id=60)
            await asyncio.sleep(1)
            await capture_screenshot(ws, "07_skills_and_interview_guide.png", msg_id=61)

            # 8. Scroll to Evaluation Report (PDF)
            print("Scrolling to Evaluation Report (PDF)...")
            await scroll_to_text(ws, "Evaluation Report (PDF)", msg_id=70)
            await asyncio.sleep(1)
            await capture_screenshot(ws, "08_pdf_report_action.png", msg_id=71)

            # 9. Test Job Deletion Confirmation in Sidebar
            print("Testing Delete Confirmation in Sidebar...")
            await evaluate_js(
                ws,
                """
                (() => {
                    const sidebar = document.querySelector('[data-testid="stSidebar"]');
                    if (sidebar) sidebar.scrollTop = 0;
                    const btns = Array.from(document.querySelectorAll('button'));
                    const delBtn = btns.find(b => b.innerText.includes('Delete Evaluation'));
                    if (delBtn) {
                        delBtn.click();
                        return true;
                    }
                    return false;
                })()
                """,
                msg_id=80,
            )
            await asyncio.sleep(2)
            await capture_screenshot(ws, "09_job_deletion_confirmation.png", msg_id=81)

            print("All live screenshots captured successfully!")

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    asyncio.run(main())
