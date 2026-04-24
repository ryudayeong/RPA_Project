from .base import BaseExecutor


class KeyboardExecutor(BaseExecutor):
    """
    키보드 입력 실행기.

    - key: 누를 키 (예: "Enter", "Tab", "Escape", "Control+A", "Shift+ArrowDown")
    - text: 타이핑할 텍스트 (key보다 우선하지 않으며, key가 없을 때 사용)
    - delay: 타이핑 시 키 입력 간격 (ms, 기본값 0)
    """

    async def execute(self, page, params, resolver):
        key = resolver.resolve(params.get("key", ""))
        text = resolver.resolve(params.get("text", ""))
        delay = int(params.get("delay", 0))

        if not key and not text:
            raise Exception("key 또는 text 파라미터가 필요합니다")

        # iframe(Frame) 안에서도 keyboard 접근 가능하도록 Page 객체 탐색
        keyboard_owner = page
        if not hasattr(page, 'keyboard'):
            # Frame 객체인 경우: resolver context에서 원본 page 참조
            original_page = resolver.context.get("__original_page__")
            if original_page and hasattr(original_page, 'keyboard'):
                keyboard_owner = original_page
            elif hasattr(page, 'page'):
                keyboard_owner = page.page
            else:
                try:
                    keyboard_owner = page._page if hasattr(page, '_page') else page
                except Exception:
                    pass

        if key:
            print(f"[Keyboard] 키 입력: {key}")
            await keyboard_owner.keyboard.press(key)
            return {"status": "success", "action": "key_press", "key": key}
        else:
            print(f"[Keyboard] 텍스트 타이핑: {text[:50]}{'...' if len(text) > 50 else ''}")
            await keyboard_owner.keyboard.type(text, delay=delay)
            return {"status": "success", "action": "type_text", "text_length": len(text)}
