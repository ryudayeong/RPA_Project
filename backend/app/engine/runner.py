from .executors.url_navigate_executor import URLNavigateExecutor
from .executors.click_executor import ClickExecutor
from .executors.text_input_executor import TextInputExecutor
from .executors.text_extract_executor import TextExtractExecutor
from .executors.screenshot_executor import ScreenshotExecutor
from .executors.wait_executor import WaitExecutor
from .executors.file_download_executor import FileDownloadExecutor
from .executors.file_upload_executor import FileUploadExecutor
from .executors.excel_read_executor import ExcelReadExecutor
from .executors.excel_write_executor import ExcelWriteExecutor
from .executors.csv_read_executor import CsvReadExecutor
from .executors.condition_executor import ConditionExecutor
from .executors.loop_executor import LoopExecutor
from .executors.save_json_executor import SaveJsonExecutor
from .executors.save_txt_executor import SaveTxtExecutor
from .executors.log_executor import LogExecutor
# ── Advanced executors ──
from .executors.keyboard_executor import KeyboardExecutor
from .executors.select_executor import SelectExecutor
from .executors.hover_executor import HoverExecutor
from .executors.scroll_executor import ScrollExecutor
from .executors.iframe_executor import IframeExecutor
from .executors.cookie_executor import CookieExecutor
from .executors.http_request_executor import HttpRequestExecutor
from .executors.js_execute_executor import JsExecuteExecutor
from .executors.tab_manage_executor import TabManageExecutor
from .executors.alert_handle_executor import AlertHandleExecutor
from .executors.element_exists_executor import ElementExistsExecutor
from .executors.email_send_executor import EmailSendExecutor
from .executors.smart_email_executor import SmartEmailExecutor

EXECUTORS = {
    # ── Core (16) ──
    "url_navigate": URLNavigateExecutor(),
    "click": ClickExecutor(),
    "text_input": TextInputExecutor(),
    "text_extract": TextExtractExecutor(),
    "screenshot": ScreenshotExecutor(),
    "wait": WaitExecutor(),
    "file_download": FileDownloadExecutor(),
    "file_upload": FileUploadExecutor(),
    "excel_read": ExcelReadExecutor(),
    "excel_write": ExcelWriteExecutor(),
    "csv_read": CsvReadExecutor(),
    "condition": ConditionExecutor(),
    "loop": LoopExecutor(),
    "save_json": SaveJsonExecutor(),
    "save_txt": SaveTxtExecutor(),
    "log": LogExecutor(),
    # ── Advanced (11) ──
    "keyboard": KeyboardExecutor(),
    "select_option": SelectExecutor(),
    "hover": HoverExecutor(),
    "scroll": ScrollExecutor(),
    "iframe": IframeExecutor(),
    "cookie": CookieExecutor(),
    "http_request": HttpRequestExecutor(),
    "js_execute": JsExecuteExecutor(),
    "tab_manage": TabManageExecutor(),
    "alert_handle": AlertHandleExecutor(),
    "element_exists": ElementExistsExecutor(),
    # ── Communication (2) ──
    "email_send": EmailSendExecutor(),
    "smart_email_send": SmartEmailExecutor(),
}


async def run_node(node_type, page, params, resolver):
    executor = EXECUTORS.get(node_type)
    if not executor:
        raise Exception(f"지원하지 않는 노드 타입: {node_type}")
    return await executor.execute(page, params, resolver)
