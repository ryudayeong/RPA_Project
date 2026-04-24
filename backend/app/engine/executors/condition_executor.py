import ast
import operator

from .base import BaseExecutor

# 허용된 연산자 매핑
_SAFE_OPS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Mod: operator.mod,
    ast.And: lambda a, b: a and b,
    ast.Or: lambda a, b: a or b,
    ast.Not: operator.not_,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}

# 허용된 내장 함수
_SAFE_FUNCS = {
    "len": len,
    "int": int,
    "float": float,
    "str": str,
    "bool": bool,
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
    "isinstance": isinstance,
}


class _SafeEvaluator(ast.NodeVisitor):
    """
    AST 기반 안전한 표현식 평가기.

    eval()을 사용하지 않고 AST를 직접 순회하여
    허용된 연산만 수행한다. 임의 코드 실행 불가.
    """

    def __init__(self, variables: dict):
        self.variables = variables

    def evaluate(self, expr: str):
        tree = ast.parse(expr.strip(), mode="eval")
        return self.visit(tree.body)

    def visit_Expression(self, node):
        return self.visit(node.body)

    def visit_Constant(self, node):
        return node.value

    def visit_Num(self, node):  # Python 3.7 호환
        return node.n

    def visit_Str(self, node):  # Python 3.7 호환
        return node.s

    def visit_NameConstant(self, node):  # Python 3.7 호환
        return node.value

    def visit_Name(self, node):
        name = node.id
        if name in ("True", "true"):
            return True
        if name in ("False", "false"):
            return False
        if name in ("None", "null"):
            return None
        if name in self.variables:
            return self.variables[name]
        if name in _SAFE_FUNCS:
            return _SAFE_FUNCS[name]
        raise NameError(f"허용되지 않은 변수: '{name}'")

    def visit_BoolOp(self, node):
        op_func = _SAFE_OPS.get(type(node.op))
        if not op_func:
            raise ValueError(f"허용되지 않은 연산자: {type(node.op).__name__}")
        result = self.visit(node.values[0])
        for val in node.values[1:]:
            result = op_func(result, self.visit(val))
        return result

    def visit_UnaryOp(self, node):
        operand = self.visit(node.operand)
        if isinstance(node.op, ast.Not):
            return not operand
        if isinstance(node.op, ast.USub):
            return -operand
        if isinstance(node.op, ast.UAdd):
            return +operand
        raise ValueError(f"허용되지 않은 단항 연산자: {type(node.op).__name__}")

    def visit_BinOp(self, node):
        left = self.visit(node.left)
        right = self.visit(node.right)
        op_func = _SAFE_OPS.get(type(node.op))
        if not op_func:
            raise ValueError(f"허용되지 않은 이항 연산자: {type(node.op).__name__}")
        return op_func(left, right)

    def visit_Compare(self, node):
        left = self.visit(node.left)
        for op, comparator in zip(node.ops, node.comparators):
            right = self.visit(comparator)
            op_func = _SAFE_OPS.get(type(op))
            if not op_func:
                raise ValueError(f"허용되지 않은 비교 연산자: {type(op).__name__}")
            if not op_func(left, right):
                return False
            left = right
        return True

    def visit_IfExp(self, node):
        test = self.visit(node.test)
        return self.visit(node.body) if test else self.visit(node.orelse)

    def visit_Call(self, node):
        func = self.visit(node.func)
        if func not in _SAFE_FUNCS.values():
            raise ValueError(f"허용되지 않은 함수 호출")
        args = [self.visit(a) for a in node.args]
        return func(*args)

    def visit_Subscript(self, node):
        value = self.visit(node.value)
        if isinstance(node.slice, ast.Index):  # Python 3.8 이하
            idx = self.visit(node.slice.value)
        else:
            idx = self.visit(node.slice)
        return value[idx]

    def visit_Attribute(self, node):
        value = self.visit(node.value)
        attr = node.attr
        # 안전한 속성만 허용
        if attr in ("lower", "upper", "strip", "startswith", "endswith", "replace", "split", "join", "count", "find"):
            return getattr(value, attr)
        raise AttributeError(f"허용되지 않은 속성: '{attr}'")

    def visit_List(self, node):
        return [self.visit(el) for el in node.elts]

    def visit_Tuple(self, node):
        return tuple(self.visit(el) for el in node.elts)

    def visit_Dict(self, node):
        return {self.visit(k): self.visit(v) for k, v in zip(node.keys, node.values)}

    def generic_visit(self, node):
        raise ValueError(f"허용되지 않은 표현식: {type(node).__name__}")


class ConditionExecutor(BaseExecutor):
    """
    조건 분기 실행기.

    AST 기반 안전한 표현식 평가를 사용하여 eval() 없이 조건을 평가한다.
    허용된 연산: 비교(==, !=, <, >, <=, >=), 논리(and, or, not),
    산술(+, -, *, %), 함수(len, int, float, str, bool, abs, min, max),
    문자열 메서드(lower, upper, strip, startswith, endswith 등).
    """

    async def execute(self, page, params, resolver):
        condition_expr = resolver.resolve(params.get("condition", "True"))

        # 컨텍스트 변수를 평가기에 전달
        variables = dict(resolver.context) if hasattr(resolver, "context") else {}

        try:
            evaluator = _SafeEvaluator(variables)
            result = bool(evaluator.evaluate(str(condition_expr)))
        except Exception as e:
            print(f"[Condition] 조건 평가 실패: {condition_expr!r} -> {e}")
            result = False

        print(f"[Condition] {condition_expr!r} => {result}")
        return {"status": "success", "result": result}
