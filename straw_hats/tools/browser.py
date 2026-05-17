"""Browser automation tools using Playwright."""
from __future__ import annotations
from straw_hats.tools.base import BaseTool, ToolResult

class BrowserNavigateTool(BaseTool):
    name = "browser_navigate"
    description = "Navigate to a URL and return page content as text."
    parameters = {"type": "object", "properties": {
        "url": {"type": "string"}, "wait_for": {"type": "string", "description": "CSS selector to wait for"},
    }, "required": ["url"]}

    async def execute(self, **kwargs) -> ToolResult:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(kwargs["url"], timeout=15000)
            if kwargs.get("wait_for"):
                await page.wait_for_selector(kwargs["wait_for"], timeout=5000)
            content = await page.content()
            text = await page.inner_text("body")
            await browser.close()
            return ToolResult(success=True, output=text[:10000])

class BrowserScreenshotTool(BaseTool):
    name = "browser_screenshot"
    description = "Take a screenshot of a web page."
    parameters = {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}

    async def execute(self, **kwargs) -> ToolResult:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(kwargs["url"], timeout=15000)
            path = f"/tmp/screenshot_{hash(kwargs['url'])}.png"
            await page.screenshot(path=path)
            await browser.close()
            return ToolResult(success=True, output=f"Screenshot saved: {path}", metadata={"path": path})
