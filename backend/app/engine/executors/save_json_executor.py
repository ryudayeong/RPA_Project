import json
import os
from .base import BaseExecutor


class SaveJsonExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        data_raw = resolver.resolve(params.get("data", "{}"))

        # 실행별 output 경로 사용
        output_path = resolver.context.get("__output_path__", "")
        default_path = os.path.join(output_path, "result.json") if output_path else "output/result.json"
        file_path = resolver.resolve(params.get("filePath", default_path))

        # 상대 경로이면 output_path 기준으로 변환
        if output_path and not os.path.isabs(file_path):
            file_path = os.path.join(output_path, os.path.basename(file_path))

        if isinstance(data_raw, str):
            try:
                data = json.loads(data_raw)
            except (json.JSONDecodeError, ValueError):
                data = {"value": data_raw}
        else:
            data = data_raw

        os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        return {"status": "success", "file_path": file_path}
