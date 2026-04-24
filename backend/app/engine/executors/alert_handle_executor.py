import asyncio
from .base import BaseExecutor


class AlertHandleExecutor(BaseExecutor):
    """
    다이얼로그(alert/confirm/prompt) 처리 실행기.

    브라우저의 alert, confirm, prompt 대화상자를 처리합니다.

    - action: "accept" (확인) / "dismiss" (취소/닫기)
    - text: prompt 대화상자에 입력할 텍스트 (선택적)
    - variable_name: 다이얼로그 메시지를 저장할 변수명 (선택적)
    - wait_timeout: 다이얼로그 대기 시간 (ms, 기본값 5000)
    """

    async def execute(self, page, params, resolver):
        action = resolver.resolve(params.get("action", "accept")).lower()
        text = resolver.resolve(params.get("text", ""))
        variable_name = params.get("variable_name", "")
        wait_timeout = int(params.get("wait_timeout", 5000))

        if action not in ("accept", "dismiss"):
            raise Exception(f"지원하지 않는 action입니다: {action} (accept 또는 dismiss 사용)")

        print(f"[AlertHandle] 다이얼로그 핸들러 설정: action={action}")

        dialog_info = {"handled": False, "message": None, "type": None}

        async def handle_dialog(dialog):
            dialog_info["message"] = dialog.message
            dialog_info["type"] = dialog.type

            print(f"[AlertHandle] 다이얼로그 감지: type={dialog.type}, message='{dialog.message}'")

            try:
                if action == "accept":
                    if text and dialog.type == "prompt":
                        await dialog.accept(text)
                        print(f"[AlertHandle] prompt에 '{text}' 입력 후 확인")
                    else:
                        await dialog.accept()
                        print("[AlertHandle] 다이얼로그 확인(accept)")
                else:
                    await dialog.dismiss()
                    print("[AlertHandle] 다이얼로그 취소(dismiss)")

                dialog_info["handled"] = True
            except Exception as e:
                print(f"[AlertHandle] 다이얼로그 처리 오류: {e}")

        # 다이얼로그 핸들러 등록
        page.on("dialog", handle_dialog)

        # 다이얼로그가 이미 발생했거나 곧 발생할 수 있으므로 잠시 대기
        wait_seconds = wait_timeout / 1000
        elapsed = 0
        interval = 0.2

        while elapsed < wait_seconds:
            if dialog_info["handled"]:
                break
            await asyncio.sleep(interval)
            elapsed += interval

        # 핸들러 제거
        page.remove_listener("dialog", handle_dialog)

        # 결과 저장
        if variable_name and dialog_info["message"] is not None:
            resolver.context[variable_name] = dialog_info["message"]
            print(f"[AlertHandle] 다이얼로그 메시지를 '{variable_name}'에 저장")

        if dialog_info["handled"]:
            return {
                "status": "success",
                "action": f"dialog_{action}",
                "dialog_type": dialog_info["type"],
                "message": dialog_info["message"],
                "text_entered": text if text and dialog_info["type"] == "prompt" else None,
            }
        else:
            print(f"[AlertHandle] {wait_timeout}ms 내에 다이얼로그가 발생하지 않았습니다")
            return {
                "status": "success",
                "action": f"dialog_{action}",
                "dialog_type": None,
                "message": None,
                "warning": f"{wait_timeout}ms 내에 다이얼로그가 발생하지 않았습니다",
            }
