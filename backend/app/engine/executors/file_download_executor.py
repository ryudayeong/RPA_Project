import os
from .base import BaseExecutor


class FileDownloadExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        """
        지정된 경로에 파일이 존재하는지 확인하고 경로를 반환.
        프론트엔드에서 다운로드 링크로 활용하기 위한 노드.
        """
        file_path = resolver.resolve(params.get("filePath", ""))

        # filePath가 상대경로면 output_path 기준으로 해석
        if file_path and not os.path.isabs(file_path):
            output_path = resolver.context.get("__output_path__", "")
            if output_path:
                file_path = os.path.join(output_path, file_path)

        if not file_path:
            raise Exception("filePath 파라미터가 지정되지 않았습니다")

        if not os.path.exists(file_path):
            raise Exception(f"파일이 존재하지 않습니다: {file_path}")

        return {
            "status": "success",
            "action": "download",
            "file_path": file_path,
            "file_name": os.path.basename(file_path),
            "file_size": os.path.getsize(file_path),
        }
