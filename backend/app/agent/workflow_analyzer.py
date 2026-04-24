"""
WorkflowAnalyzer — 워크플로우 정의에서 파라미터 스키마 추출 + LLM용 요약 생성
"""

import re
from typing import Dict, Any, List


def extract_parameters(definition: dict, variables: dict = None) -> List[Dict[str, Any]]:
    """
    워크플로우 definition(nodes)에서 {{변수}} 패턴을 추출.
    env., __로 시작하는 내부 변수는 제외.
    variables dict에서 기본값 참조.
    """
    pattern = r"\{\{(.*?)\}\}"
    found = set()

    for node in definition.get("nodes", []):
        params = node.get("data", {}).get("params", {})
        for key, value in params.items():
            if isinstance(value, str):
                matches = re.findall(pattern, value)
                for m in matches:
                    var_name = m.strip()
                    if not var_name.startswith("env.") and not var_name.startswith("__"):
                        found.add(var_name)

    variables = variables or {}
    result = []
    for name in sorted(found):
        param = {"name": name}
        if name in variables:
            param["default"] = variables[name]
        result.append(param)

    return result


def build_workflow_summary(workflow) -> Dict[str, Any]:
    """
    워크플로우 ORM 객체를 LLM에 전달할 요약 딕셔너리로 변환.
    """
    definition = workflow.definition or {}
    variables = workflow.variables or {}
    nodes = definition.get("nodes", [])

    node_types = []
    for n in nodes:
        ntype = n.get("type", "unknown")
        if ntype != "manual_trigger":
            node_types.append(ntype)

    params = extract_parameters(definition, variables)

    return {
        "id": workflow.id,
        "name": workflow.name,
        "description": workflow.description or "",
        "node_types": node_types,
        "parameters": params,
    }
