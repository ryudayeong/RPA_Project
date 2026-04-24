from .base import BaseExecutor


class URLNavigateExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        url = resolver.resolve(params.get("url"))
        await page.goto(url)
        return {"status": "success", "url": url}


class ClickExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        selector = resolver.resolve(params.get("selector"))
        await page.click(selector)
        return {"status": "success", "selector": selector}
