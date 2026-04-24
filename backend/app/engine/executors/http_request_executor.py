import json
from .base import BaseExecutor


class HttpRequestExecutor(BaseExecutor):
    """
    HTTP 요청 실행기.

    브라우저 컨텍스트의 request API를 사용하여 HTTP 요청을 수행합니다.
    현재 세션의 쿠키와 인증 정보가 자동으로 포함됩니다.

    - url: 요청 URL
    - method: HTTP 메서드 (GET/POST/PUT/DELETE/PATCH, 기본값 GET)
    - headers: 요청 헤더 (JSON 문자열 또는 dict)
    - body: 요청 바디 (JSON 문자열 또는 dict, POST/PUT/PATCH 시 사용)
    - variable_name: 응답을 저장할 변수명 (기본값 "http_response")
    - timeout: 요청 타임아웃 (ms, 기본값 30000)
    """

    async def execute(self, page, params, resolver):
        url = resolver.resolve(params.get("url", ""))
        method = resolver.resolve(params.get("method", "GET")).upper()
        headers_raw = params.get("headers", "")
        body_raw = params.get("body", "")
        variable_name = params.get("variable_name", "http_response")
        timeout = int(params.get("timeout", 30000))

        if not url:
            raise Exception("url 파라미터가 필요합니다")

        # 헤더 파싱
        headers = self._parse_json_param(resolver.resolve(headers_raw) if headers_raw else "", "headers")

        # 바디 파싱
        body = self._parse_json_param(resolver.resolve(body_raw) if body_raw else "", "body")

        print(f"[HttpRequest] {method} {url}")

        # Playwright의 APIRequestContext 사용
        request_context = page.context.request

        # 요청 옵션 구성
        kwargs = {"timeout": timeout}
        if headers:
            kwargs["headers"] = headers

        if method in ("POST", "PUT", "PATCH") and body:
            kwargs["data"] = json.dumps(body) if isinstance(body, dict) else body
            # Content-Type이 없으면 JSON으로 설정
            if headers and "Content-Type" not in headers and "content-type" not in headers:
                kwargs.setdefault("headers", {})["Content-Type"] = "application/json"
            elif not headers:
                kwargs["headers"] = {"Content-Type": "application/json"}

        # HTTP 메서드에 따라 요청
        if method == "GET":
            response = await request_context.get(url, **kwargs)
        elif method == "POST":
            response = await request_context.post(url, **kwargs)
        elif method == "PUT":
            response = await request_context.put(url, **kwargs)
        elif method == "DELETE":
            response = await request_context.delete(url, **kwargs)
        elif method == "PATCH":
            response = await request_context.patch(url, **kwargs)
        else:
            raise Exception(f"지원하지 않는 HTTP 메서드입니다: {method}")

        # 응답 처리
        status_code = response.status
        response_headers = response.headers

        # 응답 바디 파싱 시도
        try:
            response_body = await response.json()
        except Exception:
            try:
                response_body = await response.text()
            except Exception:
                response_body = None

        result_data = {
            "status_code": status_code,
            "headers": dict(response_headers) if response_headers else {},
            "body": response_body,
        }

        resolver.context[variable_name] = result_data

        print(f"[HttpRequest] 응답: {status_code}")

        await response.dispose()

        return {
            "status": "success",
            "action": "http_request",
            "method": method,
            "url": url,
            "status_code": status_code,
            "variable_name": variable_name,
        }

    @staticmethod
    def _parse_json_param(raw, param_name):
        """JSON 문자열 또는 dict를 파싱합니다."""
        if not raw:
            return None
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, str):
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                raise Exception(f"{param_name} 파라미터가 유효한 JSON이 아닙니다: {raw[:100]}")
        return None
