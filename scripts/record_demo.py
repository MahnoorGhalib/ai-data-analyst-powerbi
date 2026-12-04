"""Re-record assets/screenshot.png and assets/demo.gif from the running Streamlit app.

Steps (from the repo root):
    pip install playwright pillow
    LLM_PROVIDER=demo streamlit run app.py --server.port 8501     # in a second terminal
    python scripts/record_demo.py [http://localhost:8501]
"""

import asyncio
import io
import sys

from PIL import Image
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"
OUT = "assets"


async def main() -> None:
    frames, durations = [], []
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")
        page = await browser.new_page(viewport={"width": 1400, "height": 900})

        async def snap(ms: int) -> None:
            frames.append(Image.open(io.BytesIO(await page.screenshot())).convert("RGB"))
            durations.append(ms)

        async def ask(button: str) -> None:
            await page.get_by_role("button", name=button).click()
            await page.wait_for_selector("text=Numbers check", timeout=60000)
            await page.wait_for_timeout(2000)

        await page.goto(URL)
        await page.wait_for_selector("text=AI Data Analyst", timeout=30000)
        await page.wait_for_timeout(2000)
        await snap(1500)
        await ask("Revenue by region")
        await snap(3000)
        await page.screenshot(path=f"{OUT}/screenshot.png")
        await page.get_by_text("Code that produced these numbers").click()
        await page.wait_for_timeout(1000)
        await snap(3000)
        await ask("Monthly revenue trend")
        await snap(3000)
        await page.get_by_placeholder("e.g. Which channel brings the most orders?").fill("top 5 products by revenue")
        await page.keyboard.press("Enter")
        await page.wait_for_timeout(4000)
        await snap(3000)
        await browser.close()

    small = [f.resize((1000, int(f.height * 1000 / f.width)), Image.LANCZOS) for f in frames]
    palette = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT) for f in small]
    palette[0].save(f"{OUT}/demo.gif", save_all=True, append_images=palette[1:],
                    duration=durations, loop=0, optimize=True)
    print(f"Saved {len(frames)} frames")


if __name__ == "__main__":
    asyncio.run(main())
