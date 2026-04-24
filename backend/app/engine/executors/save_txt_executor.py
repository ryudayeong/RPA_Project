import os
from .base import BaseExecutor


class SaveTxtExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        text = resolver.resolve(params.get("text", ""))

        # 실행별 output 경로 사용
        output_path = resolver.context.get("__output_path__", "")
        default_path = os.path.join(output_path, "result.txt") if output_path else "output/result.txt"
        file_path = resolver.resolve(params.get("filePath", default_path))

        # 상대 경로이면 output_path 기준으로 변환
        if output_path and not os.path.isabs(file_path):
            file_path = os.path.join(output_path, os.path.basename(file_path))

        os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(str(text))

        return {"status": "success", "file_path": file_path}
