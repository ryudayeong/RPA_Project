import json
import os

from .base import BaseExecutor

# 최대 반복 횟수 (환경변수로 오버라이드 가능)
MAX_LOOP_ITERATIONS = int(os.getenv("MAX_LOOP_ITERATIONS", "10000"))


class LoopExecutor(BaseExecutor):
    """
    반복 실행기.

    - items: JSON 배열 또는 변수 참조 → 각 항목에 대해 반복
    - count: 정수 → range(count)만큼 반복
    - 최대 반복 횟수: MAX_LOOP_ITERATIONS (기본 10,000)
    - itemVariable: 현재 항목 변수명 (기본 "currentItem")
    - indexVariable: 현재 인덱스 변수명 (기본 "loopIndex")
    """

    async def execute(self, page, params, resolver):
        items_raw = params.get("items")
        count = params.get("count")

        if items_raw:
            resolved = resolver.resolve(items_raw)
            if isinstance(resolved, str):
                try:
                    items = json.loads(resolved)
                except (json.JSONDecodeError, ValueError):
                    # 쉼표로 구분된 문자열 처리
                    if "," in resolved:
                        items = [s.strip() for s in resolved.split(",") if s.strip()]
                    else:
                        items = [resolved] if resolved else []
            elif isinstance(resolved, (list, tuple)):
                items = list(resolved)
            elif isinstance(resolved, dict):
                items = list(resolved.items())
            else:
                items = [resolved] if resolved else []
        elif count is not None:
            try:
                n = int(resolver.resolve(str(count)))
            except (ValueError, TypeError):
                n = 0
            if n < 0:
                n = 0
            items = list(range(n))
        else:
            items = []

        # 안전 제한: 최대 반복 횟수 초과 방지
        if len(items) > MAX_LOOP_ITERATIONS:
            print(f"[Loop] 경고: 반복 횟수 {len(items)} → 최대 {MAX_LOOP_ITERATIONS}으로 제한")
            items = items[:MAX_LOOP_ITERATIONS]

        item_var = params.get("itemVariable", "currentItem")
        index_var = params.get("indexVariable", "loopIndex")

        print(f"[Loop] {len(items)}개 항목 반복 (변수: {item_var}, 인덱스: {index_var})")

        return {
            "status": "success",
            "items": items,
            "item_variable": item_var,
            "index_variable": index_var,
        }
