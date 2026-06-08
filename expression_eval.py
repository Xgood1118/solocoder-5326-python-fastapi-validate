import ast
import operator
from typing import Any, Dict, Optional


class ExpressionError(Exception):
    pass


class ExpressionSecurityError(ExpressionError):
    pass


class ExpressionSyntaxError(ExpressionError):
    pass


SAFE_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

SAFE_UNARYOPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Not: operator.not_,
}

SAFE_COMPAREOPS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}

SAFE_BOOTOPS = {
    ast.And: all,
    ast.Or: any,
}

ALLOWED_NAMES = {"value", "data", "True", "False", "None", "len", "str", "int", "float", "bool"}


def safe_eval_expression(
    expression: str,
    value: Any = None,
    data: Optional[Dict[str, Any]] = None,
    max_depth: int = 20,
) -> Any:
    if data is None:
        data = {}

    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as e:
        raise ExpressionSyntaxError(f"Syntax error: {e}")

    _validate_ast(tree, max_depth)

    return _eval_node(tree.body, value, data)


def _validate_ast(node: ast.AST, max_depth: int, current_depth: int = 0) -> None:
    if current_depth > max_depth:
        raise ExpressionSecurityError("Expression too deeply nested")

    allowed_nodes = (
        ast.Expression,
        ast.BinOp,
        ast.UnaryOp,
        ast.BoolOp,
        ast.Compare,
        ast.Constant,
        ast.Name,
        ast.Attribute,
        ast.Subscript,
        ast.List,
        ast.Tuple,
        ast.Dict,
        ast.IfExp,
        ast.Call,
        ast.Load,
        ast.Store,
        ast.Del,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.FloorDiv,
        ast.Mod,
        ast.Pow,
        ast.UAdd,
        ast.USub,
        ast.Not,
        ast.And,
        ast.Or,
        ast.Eq,
        ast.NotEq,
        ast.Lt,
        ast.LtE,
        ast.Gt,
        ast.GtE,
        ast.In,
        ast.NotIn,
        ast.keyword,
        ast.Slice,
    )

    if not isinstance(node, allowed_nodes):
        raise ExpressionSecurityError(f"Unsafe node type: {type(node).__name__}")

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise ExpressionSecurityError("Only simple function calls are allowed")
        if node.func.id not in ALLOWED_NAMES or node.func.id in {"value", "data"}:
            raise ExpressionSecurityError(f"Unsafe function call: {node.func.id}")
        for arg in node.args:
            _validate_ast(arg, max_depth, current_depth + 1)
        for kw in node.keywords:
            _validate_ast(kw.value, max_depth, current_depth + 1)

    for child in ast.iter_child_nodes(node):
        _validate_ast(child, max_depth, current_depth + 1)


def _eval_node(node: ast.AST, value: Any, data: Dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value

    if isinstance(node, ast.Name):
        name = node.id
        if name == "value":
            return value
        if name == "data":
            return data
        if name == "True":
            return True
        if name == "False":
            return False
        if name == "None":
            return None
        if name == "len":
            return _safe_len
        if name == "str":
            return str
        if name == "int":
            return int
        if name == "float":
            return float
        if name == "bool":
            return bool
        if isinstance(data, dict) and name in data:
            return data[name]
        raise ExpressionSecurityError(f"Undefined variable: {name}")

    if isinstance(node, ast.Attribute):
        obj = _eval_node(node.value, value, data)
        if isinstance(obj, dict):
            if node.attr in obj:
                return obj[node.attr]
            return None
        try:
            return getattr(obj, node.attr)
        except AttributeError:
            return None

    if isinstance(node, ast.Subscript):
        obj = _eval_node(node.value, value, data)
        if isinstance(node.slice, ast.Constant):
            key = node.slice.value
        elif isinstance(node.slice, ast.Name):
            key = _eval_node(node.slice, value, data)
        else:
            key = _eval_node(node.slice, value, data)
        try:
            return obj[key]
        except (KeyError, IndexError, TypeError):
            return None

    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, value, data)
        right = _eval_node(node.right, value, data)
        op_func = SAFE_BINOPS.get(type(node.op))
        if op_func is None:
            raise ExpressionSecurityError(f"Unsafe binary operation: {type(node.op).__name__}")
        try:
            return op_func(left, right)
        except Exception as e:
            raise ExpressionError(f"Operation error: {e}")

    if isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.operand, value, data)
        op_func = SAFE_UNARYOPS.get(type(node.op))
        if op_func is None:
            raise ExpressionSecurityError(f"Unsafe unary operation: {type(node.op).__name__}")
        try:
            return op_func(operand)
        except Exception as e:
            raise ExpressionError(f"Operation error: {e}")

    if isinstance(node, ast.BoolOp):
        values = [_eval_node(v, value, data) for v in node.values]
        op_func = SAFE_BOOTOPS.get(type(node.op))
        if op_func is None:
            raise ExpressionSecurityError(f"Unsafe boolean operation: {type(node.op).__name__}")
        return op_func(values)

    if isinstance(node, ast.Compare):
        left = _eval_node(node.left, value, data)
        result = True
        current = left
        for op, comp in zip(node.ops, node.comparators):
            right = _eval_node(comp, value, data)
            op_func = SAFE_COMPAREOPS.get(type(op))
            if op_func is None:
                raise ExpressionSecurityError(f"Unsafe comparison: {type(op).__name__}")
            try:
                result = op_func(current, right)
            except Exception as e:
                raise ExpressionError(f"Comparison error: {e}")
            if not result:
                return False
            current = right
        return result

    if isinstance(node, ast.IfExp):
        test = _eval_node(node.test, value, data)
        if test:
            return _eval_node(node.body, value, data)
        else:
            return _eval_node(node.orelse, value, data)

    if isinstance(node, ast.List):
        return [_eval_node(elt, value, data) for elt in node.elts]

    if isinstance(node, ast.Tuple):
        return tuple(_eval_node(elt, value, data) for elt in node.elts)

    if isinstance(node, ast.Dict):
        result = {}
        for key, val in zip(node.keys, node.values):
            k = _eval_node(key, value, data) if key else None
            v = _eval_node(val, value, data)
            result[k] = v
        return result

    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name):
            func = _eval_node(node.func, value, data)
            args = [_eval_node(a, value, data) for a in node.args]
            kwargs = {kw.arg: _eval_node(kw.value, value, data) for kw in node.keywords}
            try:
                return func(*args, **kwargs)
            except Exception as e:
                raise ExpressionError(f"Function call error: {e}")

    raise ExpressionSecurityError(f"Unsupported node type: {type(node).__name__}")


def _safe_len(obj: Any) -> int:
    if hasattr(obj, "__len__"):
        try:
            length = len(obj)
            if length > 1000000:
                raise ExpressionError("Object too large for len()")
            return length
        except Exception:
            raise ExpressionError("Cannot get length of object")
    raise ExpressionError("Object has no length")


def is_safe_regex(pattern: str, max_repeat_depth: int = 3, max_total_length: int = 1000) -> bool:
    if len(pattern) > max_total_length:
        return False

    depth = 0
    max_depth = 0
    i = 0
    while i < len(pattern):
        c = pattern[i]
        if c == "(":
            if i + 1 < len(pattern) and pattern[i + 1] == "?":
                i += 1
            depth += 1
            max_depth = max(max_depth, depth)
        elif c == ")":
            depth -= 1
        elif c in "+*":
            prev_depth = depth
            j = i - 1
            while j >= 0 and pattern[j] in "+*?":
                j -= 1
            repeat_count = 0
            k = i
            while k < len(pattern) and pattern[k] in "+*?":
                repeat_count += 1
                k += 1
            if repeat_count >= max_repeat_depth:
                return False
        i += 1

    dangerous_patterns = [
        "(a+)+",
        "(a|a)+",
        "(a?)*",
        "(.*)*",
        "(.+)+",
        "(.*)+",
        "(.+)*",
    ]
    import re
    for dp in dangerous_patterns:
        if dp.replace("a", ".") in pattern or dp in pattern:
            return False

    return True
