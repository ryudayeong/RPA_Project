"""
WorkflowValidator -- 생성된 워크플로우 정의(definition)의 유효성 검증.

검증 항목:
1. manual_trigger 노드 존재 여부
2. 노드 타입 유효성 (27개 지원 타입)
3. 필수 파라미터 존재 여부
4. Edge source/target 유효성
5. condition/loop의 분기 edge 존재 여부
"""

# 각 노드 타입의 필수/선택 파라미터 정의 (전체 27종)
NODE_TYPE_SCHEMA = {
    # 시작
    "manual_trigger": {"required": [], "optional": []},
    # 웹 브라우저 - 기본
    "url_navigate":   {"required": ["url"], "optional": []},
    "click":          {"required": ["selector"], "optional": ["click_type", "delay_before", "delay_after"]},
    "text_input":     {"required": ["selector", "value"], "optional": ["delay", "clear"]},
    "text_extract":   {"required": ["selector"], "optional": ["variable_name", "all", "attribute"]},
    "screenshot":     {"required": [], "optional": ["fileName", "selector", "full_page"]},
    "wait":           {"required": [], "optional": ["selector", "ms", "mode"]},
    # 웹 브라우저 - 고급
    "keyboard":       {"required": [], "optional": ["key", "text", "delay"]},
    "select_option":  {"required": ["selector"], "optional": ["value", "label"]},
    "hover":          {"required": ["selector"], "optional": []},
    "scroll":         {"required": [], "optional": ["direction", "amount", "selector"]},
    "iframe":         {"required": [], "optional": ["selector", "action"]},
    "element_exists": {"required": ["selector"], "optional": ["variable_name", "timeout"]},
    "alert_handle":   {"required": [], "optional": ["action", "text"]},
    "tab_manage":     {"required": ["action"], "optional": ["url", "index"]},
    # 데이터/네트워크
    "http_request":   {"required": ["url"], "optional": ["method", "headers", "body", "variable_name"]},
    "js_execute":     {"required": ["script"], "optional": ["variable_name"]},
    "cookie":         {"required": ["action"], "optional": ["name", "value", "domain", "variable_name"]},
    # 파일 I/O
    "file_upload":    {"required": ["selector", "filePath"], "optional": []},
    "file_download":  {"required": [], "optional": ["filePath"]},
    "excel_read":     {"required": ["file_path"], "optional": ["sheet_name"]},
    "excel_write":    {"required": ["filePath", "data"], "optional": ["sheet"]},
    "csv_read":       {"required": ["filePath"], "optional": ["outputVariable"]},
    "save_json":      {"required": ["data"], "optional": ["filePath"]},
    "save_txt":       {"required": ["text"], "optional": ["filePath"]},
    # 흐름 제어
    "condition":      {"required": ["condition"], "optional": []},
    "loop":           {"required": [], "optional": ["items", "count", "itemVariable", "indexVariable"]},
    # 유틸리티
    "log":            {"required": ["message"], "optional": ["level"]},
    # 커뮤니케이션
    "email_send":     {"required": ["to", "subject", "body"], "optional": ["attachments", "from_name", "body_type"]},
    "smart_email_send": {"required": ["to"], "optional": ["topic", "subject", "body", "attachments", "attach_all", "tone", "language", "from_name", "body_type", "variable_name"]},
}


class WorkflowValidator:
    """워크플로우 definition의 구조적 유효성을 검증한다."""

    def validate(self, definition: dict) -> tuple:
        """
        워크플로우 definition을 검증한다.

        Returns:
            (is_valid: bool, errors: list[str])
        """
        errors = []

        nodes = definition.get("nodes", [])
        edges = definition.get("edges", [])

        if not nodes:
            errors.append("노드가 하나도 없습니다")
            return (False, errors)

        # 1. manual_trigger 존재 확인
        trigger_count = sum(1 for n in nodes if n.get("type") == "manual_trigger")
        if trigger_count == 0:
            errors.append("manual_trigger 노드가 없습니다 (워크플로우 시작점 필수)")
        elif trigger_count > 1:
            errors.append(f"manual_trigger 노드가 {trigger_count}개 있습니다 (1개만 허용)")

        # 노드 ID 맵 구성
        node_ids = set()
        for node in nodes:
            node_id = node.get("id")
            if not node_id:
                errors.append("id가 없는 노드가 있습니다")
                continue
            if node_id in node_ids:
                errors.append(f"중복된 노드 ID: {node_id[:8]}")
            node_ids.add(node_id)

        # 2. 각 노드 타입 및 파라미터 검증
        condition_node_ids = set()
        loop_node_ids = set()

        for node in nodes:
            node_type = node.get("type", "")
            node_id = node.get("id", "unknown")
            label = node.get("data", {}).get("label", node_type)

            if node_type not in NODE_TYPE_SCHEMA:
                errors.append(f"[{label}] 알 수 없는 노드 타입: '{node_type}'")
                continue

            if node_type == "manual_trigger":
                continue

            if node_type == "condition":
                condition_node_ids.add(node_id)
            elif node_type == "loop":
                loop_node_ids.add(node_id)

            # 필수 파라미터 확인
            schema = NODE_TYPE_SCHEMA[node_type]
            params = node.get("data", {}).get("params", {})

            for req_param in schema["required"]:
                if req_param not in params or params[req_param] is None or params[req_param] == "":
                    errors.append(f"[{label}] 필수 파라미터 '{req_param}'이(가) 없습니다")

            # position 확인
            if "position" not in node:
                errors.append(f"[{label}] position이 없습니다")

        # 3. Edge 유효성 확인
        for edge in edges:
            source = edge.get("source")
            target = edge.get("target")

            if not source or not target:
                errors.append("source 또는 target이 없는 edge가 있습니다")
                continue

            if source not in node_ids:
                errors.append(f"edge의 source '{source[:8]}'가 존재하지 않는 노드입니다")
            if target not in node_ids:
                errors.append(f"edge의 target '{target[:8]}'가 존재하지 않는 노드입니다")

        # 4. condition 노드의 true/false edge 확인
        for cond_id in condition_node_ids:
            cond_edges = [e for e in edges if e.get("source") == cond_id]
            handles = {e.get("sourceHandle") for e in cond_edges}

            if "true" not in handles:
                errors.append(f"condition 노드({cond_id[:8]})에 'true' 분기 edge가 없습니다")
            if "false" not in handles:
                errors.append(f"condition 노드({cond_id[:8]})에 'false' 분기 edge가 없습니다")

        # 5. loop 노드의 loop_body edge 확인
        for loop_id in loop_node_ids:
            loop_edges = [e for e in edges if e.get("source") == loop_id]
            handles = {e.get("sourceHandle") for e in loop_edges}

            if "loop_body" not in handles:
                errors.append(f"loop 노드({loop_id[:8]})에 'loop_body' 분기 edge가 없습니다")

        return (len(errors) == 0, errors)
