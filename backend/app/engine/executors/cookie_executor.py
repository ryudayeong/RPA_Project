import json
from .base import BaseExecutor


class CookieExecutor(BaseExecutor):
    """
    쿠키 관리 실행기.

    - action: "get" / "set" / "clear"
    - name: 쿠키 이름 (get, set 시 사용)
    - value: 쿠키 값 (set 시 사용)
    - domain: 쿠키 도메인 (set 시 사용, clear 시 선택적 필터)
    - path: 쿠키 경로 (set 시 사용, 기본값 "/")
    - variable_name: 결과를 저장할 변수명 (get 시 사용, 기본값 "cookie_value")
    """

    async def execute(self, page, params, resolver):
        action = resolver.resolve(params.get("action", "get")).lower()
        name = resolver.resolve(params.get("name", ""))
        context = page.context

        if action == "get":
            if not name:
                raise Exception("쿠키 조회 시 name 파라미터가 필요합니다")

            variable_name = params.get("variable_name", "cookie_value")

            print(f"[Cookie] 쿠키 조회: {name}")
            cookies = await context.cookies()

            # 이름으로 필터링
            matched = [c for c in cookies if c.get("name") == name]

            if matched:
                cookie = matched[0]
                cookie_value = cookie.get("value", "")
                resolver.context[variable_name] = cookie_value
                print(f"[Cookie] '{name}' = '{cookie_value[:50]}{'...' if len(str(cookie_value)) > 50 else ''}'")
                return {
                    "status": "success",
                    "action": "get_cookie",
                    "name": name,
                    "value": cookie_value,
                    "cookie": cookie,
                }
            else:
                resolver.context[variable_name] = None
                print(f"[Cookie] '{name}' 쿠키를 찾을 수 없습니다")
                return {
                    "status": "success",
                    "action": "get_cookie",
                    "name": name,
                    "value": None,
                    "found": False,
                }

        elif action == "set":
            if not name:
                raise Exception("쿠키 설정 시 name 파라미터가 필요합니다")

            value = resolver.resolve(params.get("value", ""))
            domain = resolver.resolve(params.get("domain", ""))
            path = resolver.resolve(params.get("path", "/"))

            # 도메인이 지정되지 않으면 현재 페이지의 URL에서 추출
            if not domain:
                url = page.url
                from urllib.parse import urlparse
                parsed = urlparse(url)
                domain = parsed.hostname or ""

            cookie_data = {
                "name": name,
                "value": value,
                "domain": domain,
                "path": path,
            }

            # 선택적 속성
            if params.get("httpOnly") is not None:
                cookie_data["httpOnly"] = str(params["httpOnly"]).lower() in ("true", "1", "yes")
            if params.get("secure") is not None:
                cookie_data["secure"] = str(params["secure"]).lower() in ("true", "1", "yes")
            if params.get("expires") is not None:
                cookie_data["expires"] = float(params["expires"])

            print(f"[Cookie] 쿠키 설정: {name}={value[:50]}{'...' if len(str(value)) > 50 else ''} (domain={domain})")
            await context.add_cookies([cookie_data])

            return {
                "status": "success",
                "action": "set_cookie",
                "name": name,
                "domain": domain,
            }

        elif action == "clear":
            print("[Cookie] 쿠키 전체 삭제")
            await context.clear_cookies()

            return {"status": "success", "action": "clear_cookies"}

        else:
            raise Exception(f"지원하지 않는 action입니다: {action} (get, set, clear 사용)")
