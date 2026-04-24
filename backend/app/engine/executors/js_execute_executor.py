import json
from .base import BaseExecutor


class JsExecuteExecutor(BaseExecutor):
    """
    JavaScript 실행기.

    브라우저 페이지 컨텍스트에서 JavaScript 코드를 실행합니다.

    - script: 실행할 JavaScript 코드
    - variable_name: 실행 결과를 저장할 변수명 (선택적)
    - args: 스크립트에 전달할 인자 (JSON 문자열 또는 리스트, 선택적)
    """

    async def execute(self, page, params, resolver):
        script = resolver.resolve(params.get("script", ""))
        variable_name = params.get("variable_name", "")
        args_raw = params.get("args", "")

        if not script:
            raise Exception("script 파라미터가 필요합니다")

        # 인자 파싱
        args = self._parse_args(resolver.resolve(args_raw) if args_raw else "")

        script_preview = script[:80].replace("\n", " ")
        print(f"[JsExecute] 스크립트 실행: {script_preview}{'...' if len(script) > 80 else ''}")

        # JavaScript 실행
        try:
            if args:
                result = await page.evaluate(script, args)
            else:
                result = await page.evaluate(script)
        except Exception as e:
            raise Exception(f"JavaScript 실행 오류: {str(e)}")

        # 결과 저장
        if variable_name:
            resolver.context[variable_name] = result
            print(f"[JsExecute] 결과를 '{variable_name}'에 저장: {self._preview_result(result)}")

        return {
            "status": "success",
            "action": "js_execute",
            "result": result,
            "variable_name": variable_name or None,
        }

    @staticmethod
    def _parse_args(raw):
        """스크립트 인자를 파싱합니다."""
        if not raw:
            return None
        if isinstance(raw, (list, dict)):
            return raw
        if isinstance(raw, str):
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return None
        return None

    @staticmethod
    def _preview_result(result):
        """결과를 로그용으로 미리보기 형태로 변환합니다."""
        if result is None:
            return "None"
        text = str(result)
        if len(text) > 100:
            return text[:100] + "..."
        return text
