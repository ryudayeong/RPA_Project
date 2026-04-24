from .base import BaseExecutor


class SelectExecutor(BaseExecutor):
    """
    셀렉트(드롭다운) 옵션 선택 실행기.

    - selector: CSS 셀렉터 (select 요소)
    - value: 옵션의 value 속성으로 선택
    - label: 옵션의 텍스트로 선택 (value가 없을 때 사용)
    - index: 옵션의 인덱스로 선택 (value, label 모두 없을 때 사용)
    """

    async def execute(self, page, params, resolver):
        selector = resolver.resolve(params.get("selector"))
        value = resolver.resolve(params.get("value", ""))
        label = resolver.resolve(params.get("label", ""))
        index = params.get("index")

        if not selector:
            raise Exception("selector 파라미터가 필요합니다")

        if value:
            print(f"[Select] '{selector}' → value='{value}'")
            selected = await page.select_option(selector, value=value)
            return {
                "status": "success",
                "action": "select_by_value",
                "selector": selector,
                "value": value,
                "selected": selected,
            }
        elif label:
            print(f"[Select] '{selector}' → label='{label}'")
            selected = await page.select_option(selector, label=label)
            return {
                "status": "success",
                "action": "select_by_label",
                "selector": selector,
                "label": label,
                "selected": selected,
            }
        elif index is not None:
            idx = int(index)
            print(f"[Select] '{selector}' → index={idx}")
            selected = await page.select_option(selector, index=idx)
            return {
                "status": "success",
                "action": "select_by_index",
                "selector": selector,
                "index": idx,
                "selected": selected,
            }
        else:
            raise Exception("value, label, 또는 index 파라미터 중 하나가 필요합니다")
