from .base import BaseExecutor


class LogExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        message = resolver.resolve(params.get("message", ""))
        level = params.get("level", "info")
        print(f"[{level.upper()}] {message}")
        return {"status": "success", "level": level, "message": message}
