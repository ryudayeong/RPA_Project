import os
import re
import json
import random
from datetime import datetime
from typing import Any, Dict


class VariableResolver:
    """
    변수 해석기 (Enterprise Edition)

    지원 구문:
    - {{variable}}              — 단순 변수 참조
    - {{env.KEY}}               — .env 환경변수 참조
    - {{obj.key.nested}}        — 중첩 객체 접근 (점 표기법)
    - {{arr[0]}}, {{arr[-1]}}   — 배열 인덱싱
    - {{obj.items[0].name}}     — 혼합 접근
    - {{__now__}}               — 현재 시간 (HH:MM:SS)
    - {{__date__}}              — 오늘 날짜 (YYYY-MM-DD)
    - {{__timestamp__}}         — Unix timestamp
    - {{__datetime__}}          — 전체 datetime (YYYY-MM-DD HH:MM:SS)
    - {{__random__}}            — 랜덤 정수 (1000-9999)
    - {{__random_uuid__}}       — 랜덤 UUID4 문자열 (하이픈 없이)
    """

    # 내장 변수 맵 (함수로 정의)
    _BUILTINS = {
        "__now__": lambda: datetime.now().strftime("%H:%M:%S"),
        "__date__": lambda: datetime.now().strftime("%Y-%m-%d"),
        "__timestamp__": lambda: str(int(datetime.now().timestamp())),
        "__datetime__": lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "__random__": lambda: str(random.randint(1000, 9999)),
        "__random_uuid__": lambda: os.urandom(16).hex(),
    }

    def __init__(self, context: Dict[str, Any]):
        self.context = context
        self._load_env()

    def _load_env(self):
        self.context["env"] = {}
        env_path = os.path.join(os.getcwd(), ".env")
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, value = line.split("=", 1)
                        self.context["env"][key.strip()] = value.strip()

    def _resolve_path(self, key: str) -> Any:
        """
        점 표기법 + 배열 인덱싱으로 중첩 값에 접근.

        예: "response.data.items[0].name"
        → context["response"]["data"]["items"][0]["name"]
        """
        # 내장 변수 체크
        if key in self._BUILTINS:
            return self._BUILTINS[key]()

        # env 변수 체크
        if key.startswith("env."):
            env_key = key[4:]
            return self.context.get("env", {}).get(env_key, "")

        # 경로 분해: "a.b[0].c" → ["a", "b", "[0]", "c"]
        tokens = re.split(r'\.(?![^\[]*\])', key)
        parts = []
        for token in tokens:
            # "items[0]" → ["items", 0]
            sub_parts = re.split(r'(\[[^\]]*\])', token)
            for sp in sub_parts:
                if not sp:
                    continue
                if sp.startswith("[") and sp.endswith("]"):
                    idx_str = sp[1:-1].strip()
                    try:
                        parts.append(int(idx_str))
                    except ValueError:
                        parts.append(idx_str)  # 문자열 키
                else:
                    parts.append(sp)

        if not parts:
            return None

        # 첫 번째 키로 컨텍스트 진입
        current = self.context.get(parts[0])
        if current is None:
            return None

        # 나머지 경로 순회
        for part in parts[1:]:
            try:
                if isinstance(part, int):
                    if isinstance(current, (list, tuple)):
                        current = current[part]
                    else:
                        return None
                elif isinstance(current, dict):
                    current = current.get(part)
                    if current is None:
                        return None
                elif isinstance(current, str):
                    # JSON 문자열이면 파싱 시도
                    try:
                        parsed = json.loads(current)
                        if isinstance(parsed, dict):
                            current = parsed.get(part)
                        elif isinstance(parsed, list) and isinstance(part, int):
                            current = parsed[part]
                        else:
                            return None
                    except (json.JSONDecodeError, ValueError):
                        return None
                else:
                    return None
            except (IndexError, KeyError, TypeError):
                return None

        return current

    def resolve(self, value: Any) -> Any:
        """
        문자열 내 {{...}} 패턴을 모두 해석하여 치환.

        반환값:
        - 문자열 전체가 단일 변수 참조이고 결과가 list/dict이면 → 원본 그대로 반환
        - 그 외 → 문자열로 변환
        """
        if not isinstance(value, str):
            return value

        # 전체가 단일 변수 참조인 경우 (e.g., "{{items}}")
        single_match = re.fullmatch(r'\{\{(.*?)\}\}', value.strip())
        if single_match:
            key = single_match.group(1).strip()
            result = self._resolve_path(key)
            if result is not None:
                return result
            # 해석 실패 시 원본 반환
            return value

        # 복합 문자열 (e.g., "https://site.com/{{page}}")
        pattern = r"\{\{(.*?)\}\}"

        def replacer(match):
            key = match.group(1).strip()
            result = self._resolve_path(key)
            if result is None:
                return match.group(0)  # 해석 실패 시 원본 유지
            if isinstance(result, (list, dict)):
                return json.dumps(result, ensure_ascii=False)
            return str(result)

        return re.sub(pattern, replacer, value)

    def resolve_dict(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """딕셔너리 내 모든 문자열 값을 재귀적으로 해석."""
        resolved = {}
        for k, v in params.items():
            if isinstance(v, str):
                resolved[k] = self.resolve(v)
            elif isinstance(v, dict):
                resolved[k] = self.resolve_dict(v)
            elif isinstance(v, list):
                resolved[k] = [self.resolve(item) if isinstance(item, str) else item for item in v]
            else:
                resolved[k] = v
        return resolved
