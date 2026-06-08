import re
import time
from datetime import datetime, date
from typing import Any, Dict, List, Optional, Tuple, Union
from urllib.parse import urlparse

from expression_eval import safe_eval_expression, ExpressionError
from i18n import get_message
from models import ValidationRule, ValidationErrorItem, RuleType, StringFormat


DEFAULT_MAX_DEPTH = 20
DEFAULT_VALIDATION_TIMEOUT = 30

PathSegment = Union[str, int]


def parse_path(path_str: str) -> List[PathSegment]:
    if not path_str:
        return []

    segments: List[PathSegment] = []
    current = ""
    i = 0

    while i < len(path_str):
        c = path_str[i]

        if c == ".":
            if current:
                segments.append(current)
                current = ""
            i += 1
        elif c == "[":
            if current:
                segments.append(current)
                current = ""
            j = i + 1
            while j < len(path_str) and path_str[j] != "]":
                j += 1
            if j < len(path_str):
                index_str = path_str[i + 1:j]
                try:
                    segments.append(int(index_str))
                except ValueError:
                    segments.append(index_str)
                i = j + 1
            else:
                i += 1
        else:
            current += c
            i += 1

    if current:
        segments.append(current)

    return segments


def join_path(base: str, segment: Union[str, int]) -> str:
    if isinstance(segment, int):
        return f"{base}[{segment}]" if base else f"[{segment}]"
    else:
        return f"{base}.{segment}" if base else segment


def get_value_by_path(data: Any, path: Union[str, List[PathSegment]]) -> Tuple[bool, Any]:
    if isinstance(path, str):
        segments = parse_path(path)
    else:
        segments = path

    current = data
    for seg in segments:
        if isinstance(seg, int):
            if isinstance(current, list) and 0 <= seg < len(current):
                current = current[seg]
            else:
                return False, None
        else:
            if isinstance(current, dict) and seg in current:
                current = current[seg]
            else:
                return False, None

    return True, current


def path_exists(data: Any, path: Union[str, List[PathSegment]]) -> bool:
    exists, _ = get_value_by_path(data, path)
    return exists


def _is_array_index(seg: PathSegment) -> bool:
    return isinstance(seg, int) or (isinstance(seg, str) and seg.isdigit())


def _set_nested_rule(
    rules_dict: Dict[str, Any],
    segments: List[PathSegment],
    rule: ValidationRule,
) -> None:
    if not segments:
        return

    current = rules_dict
    for i, seg in enumerate(segments[:-1]):
        next_seg = segments[i + 1]

        if isinstance(seg, int) or (isinstance(seg, str) and seg.isdigit()):
            idx = int(seg) if isinstance(seg, str) else seg
            if "items" not in current:
                current["items"] = {}
            current = current["items"]
            if not isinstance(current, dict):
                break
            continue

        seg_str = str(seg)
        if seg_str not in current:
            if isinstance(next_seg, int) or (isinstance(next_seg, str) and str(next_seg).isdigit()):
                current[seg_str] = {"type": "array", "items": {}}
            else:
                current[seg_str] = {"type": "object", "properties": {}}
        else:
            if "properties" not in current[seg_str] and isinstance(next_seg, str) and not str(next_seg).isdigit():
                current[seg_str]["properties"] = {}
            if "items" not in current[seg_str] and (isinstance(next_seg, int) or str(next_seg).isdigit()):
                current[seg_str]["items"] = {}

        if isinstance(next_seg, int) or str(next_seg).isdigit():
            current = current[seg_str].get("items", {})
        else:
            current = current[seg_str].get("properties", {})

    last_seg = segments[-1]
    last_seg_str = str(last_seg)

    if isinstance(last_seg, int) or last_seg_str.isdigit():
        current["type"] = "array"
        current["items"] = rule.model_dump(mode="json")
    else:
        current[last_seg_str] = rule.model_dump(mode="json")


def _merge_rules_dict(target: Dict[str, Any], source: Dict[str, Any]) -> Dict[str, Any]:
    for key, src_val in source.items():
        if key not in target:
            target[key] = src_val
        else:
            tgt_val = target[key]
            if isinstance(tgt_val, dict) and isinstance(src_val, dict):
                if "properties" in src_val or "items" in src_val or "type" in src_val:
                    if "properties" in src_val and "properties" in tgt_val:
                        _merge_rules_dict(tgt_val["properties"], src_val["properties"])
                    elif "properties" in src_val:
                        tgt_val["properties"] = src_val["properties"]
                    if "items" in src_val and "items" in tgt_val:
                        if isinstance(tgt_val["items"], dict) and isinstance(src_val["items"], dict):
                            _merge_rules_dict(tgt_val["items"], src_val["items"])
                    elif "items" in src_val:
                        tgt_val["items"] = src_val["items"]
                    for k in ("type", "required", "nullable", "min_length", "max_length",
                              "pattern", "enum", "format", "minimum", "maximum",
                              "exclusive_minimum", "exclusive_maximum", "multiple_of",
                              "min_items", "max_items", "unique_items", "min_date", "max_date",
                              "custom_expression", "description", "dependencies"):
                        if k in src_val and k not in tgt_val:
                            tgt_val[k] = src_val[k]
    return target


def expand_flat_rules(flat_rules: Dict[str, ValidationRule]) -> Dict[str, ValidationRule]:
    direct_rules: Dict[str, ValidationRule] = {}
    path_rules: Dict[str, ValidationRule] = {}

    for key, rule in flat_rules.items():
        if "." in key or "[" in key:
            path_rules[key] = rule
        else:
            direct_rules[key] = rule

    if not path_rules:
        return direct_rules

    expanded_dict: Dict[str, Any] = {}
    for key, rule in path_rules.items():
        segments = parse_path(key)
        if not segments:
            continue
        _set_nested_rule(expanded_dict, segments, rule)

    for key, rule in direct_rules.items():
        if key in expanded_dict:
            existing = expanded_dict[key]
            merged = {**rule.model_dump(mode="json"), **existing}
            expanded_dict[key] = merged
        else:
            expanded_dict[key] = rule.model_dump(mode="json")

    result: Dict[str, ValidationRule] = {}
    for key, val in expanded_dict.items():
        if isinstance(val, dict):
            result[key] = ValidationRule(**val)
        else:
            result[key] = val

    return result


class ValidationContext:
    def __init__(
        self,
        language: str = "zh",
        max_depth: int = DEFAULT_MAX_DEPTH,
        timeout: float = DEFAULT_VALIDATION_TIMEOUT,
    ):
        self.language = language
        self.max_depth = max_depth
        self.timeout = timeout
        self.start_time = time.time()
        self.errors: List[ValidationErrorItem] = []
        self._depth = 0

    def add_error(self, field: str, code: str, rule: Optional[str] = None, **kwargs):
        message = get_message(code, self.language, **kwargs)
        self.errors.append(ValidationErrorItem(field=field, code=code, message=message, rule=rule))

    def check_timeout(self):
        if time.time() - self.start_time > self.timeout:
            raise TimeoutError("Validation timeout")

    def push_depth(self):
        self._depth += 1
        if self._depth > self.max_depth:
            raise ValueError(f"Max depth exceeded: {self.max_depth}")

    def pop_depth(self):
        self._depth -= 1


def get_type_name(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def check_type(value: Any, expected_type: RuleType) -> bool:
    if expected_type == RuleType.ANY:
        return True
    if expected_type == RuleType.STRING:
        return isinstance(value, str)
    if expected_type == RuleType.NUMBER:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == RuleType.INTEGER:
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == RuleType.BOOLEAN:
        return isinstance(value, bool)
    if expected_type == RuleType.ARRAY:
        return isinstance(value, list)
    if expected_type == RuleType.OBJECT:
        return isinstance(value, dict)
    if expected_type == RuleType.DATE:
        if isinstance(value, str):
            try:
                parse_iso_date(value)
                return True
            except ValueError:
                return False
        return isinstance(value, (datetime, date))
    return True


def parse_iso_date(value: str) -> datetime:
    try:
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"
        return datetime.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValueError(f"Invalid ISO 8601 date: {value}")


def validate_email(value: str) -> bool:
    if not isinstance(value, str):
        return False
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if len(value) > 254:
        return False
    return bool(re.match(pattern, value))


def validate_url(value: str) -> bool:
    if not isinstance(value, str):
        return False
    try:
        result = urlparse(value)
        return all([result.scheme, result.netloc]) and result.scheme in ("http", "https", "ftp", "ftps")
    except Exception:
        return False


def validate_phone(value: str) -> bool:
    if not isinstance(value, str):
        return False
    cleaned = re.sub(r'[\s\-\(\)]', '', value)
    if cleaned.startswith('+86'):
        cleaned = cleaned[3:]
    elif cleaned.startswith('86'):
        cleaned = cleaned[2:]
    pattern = r'^1[3-9]\d{9}$'
    return bool(re.match(pattern, cleaned))


def validate_id_card(value: str) -> bool:
    if not isinstance(value, str):
        return False
    if len(value) != 18:
        return False
    if not re.match(r'^\d{17}[\dXx]$', value):
        return False

    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    check_codes = ['1', '0', 'X', '9', '8', '7', '6', '5', '4', '3', '2']

    total = 0
    for i in range(17):
        total += int(value[i]) * weights[i]

    remainder = total % 11
    expected = check_codes[remainder]

    return value[17].upper() == expected


def normalize_phone(value: str) -> str:
    cleaned = re.sub(r'[\s\-\(\)]', '', value)
    if cleaned.startswith('+86'):
        cleaned = '86' + cleaned[3:]
    elif not cleaned.startswith('86'):
        cleaned = '86' + cleaned
    return cleaned


def validate_field(
    value: Any,
    rule: ValidationRule,
    field_path: str,
    ctx: ValidationContext,
    root_data: Optional[Any] = None,
    parent_data: Optional[Dict[str, Any]] = None,
) -> None:
    ctx.check_timeout()

    if root_data is None:
        root_data = value if isinstance(value, dict) else {}

    if value is None:
        if rule.nullable:
            return
        if rule.required:
            ctx.add_error(field_path, "required", "required")
        return

    if rule.type is not None:
        if not check_type(value, rule.type):
            ctx.add_error(
                field_path,
                "type_mismatch",
                "type",
                expected_type=rule.type.value,
                actual_type=get_type_name(value),
            )
            return

    _validate_by_type(value, rule, field_path, ctx, root_data)

    if rule.custom_expression:
        _validate_custom_expression(value, rule, field_path, ctx, root_data, parent_data)


def _validate_by_type(
    value: Any,
    rule: ValidationRule,
    field_path: str,
    ctx: ValidationContext,
    root_data: Any = None,
) -> None:
    if isinstance(value, str):
        _validate_string(value, rule, field_path, ctx)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        _validate_number(value, rule, field_path, ctx)
    elif isinstance(value, list):
        _validate_array(value, rule, field_path, ctx, root_data)
    elif isinstance(value, dict):
        _validate_object(value, rule, field_path, ctx, root_data)


def _validate_string(
    value: str,
    rule: ValidationRule,
    field_path: str,
    ctx: ValidationContext,
) -> None:
    if rule.min_length is not None and len(value) < rule.min_length:
        ctx.add_error(field_path, "string_min_length", "min_length", min_length=rule.min_length)

    if rule.max_length is not None and len(value) > rule.max_length:
        ctx.add_error(field_path, "string_max_length", "max_length", max_length=rule.max_length)

    if rule.pattern:
        try:
            if not re.match(rule.pattern, value):
                ctx.add_error(field_path, "string_pattern", "pattern", pattern=rule.pattern)
        except re.error:
            ctx.add_error(field_path, "string_pattern", "pattern", pattern=rule.pattern)

    if rule.enum is not None:
        if value not in rule.enum:
            ctx.add_error(
                field_path,
                "string_enum",
                "enum",
                allowed_values=", ".join(str(v) for v in rule.enum),
            )

    if rule.format:
        _validate_format(value, rule.format, field_path, ctx)

    if rule.type == RuleType.DATE:
        _validate_date(value, rule, field_path, ctx)


def _validate_format(
    value: str,
    fmt: StringFormat,
    field_path: str,
    ctx: ValidationContext,
) -> None:
    if fmt == StringFormat.EMAIL:
        if not validate_email(value):
            ctx.add_error(field_path, "format_email", "format")
    elif fmt == StringFormat.URL:
        if not validate_url(value):
            ctx.add_error(field_path, "format_url", "format")
    elif fmt == StringFormat.PHONE:
        if not validate_phone(value):
            ctx.add_error(field_path, "format_phone", "format")
    elif fmt == StringFormat.ID_CARD:
        if not validate_id_card(value):
            ctx.add_error(field_path, "format_id_card", "format")


def _validate_number(
    value: float,
    rule: ValidationRule,
    field_path: str,
    ctx: ValidationContext,
) -> None:
    if rule.type == RuleType.INTEGER:
        if isinstance(value, float) and not value.is_integer():
            ctx.add_error(field_path, "number_integer", "integer")

    if rule.minimum is not None:
        if value < rule.minimum:
            ctx.add_error(field_path, "number_min", "minimum", min_value=rule.minimum)

    if rule.exclusive_minimum is not None:
        if value <= rule.exclusive_minimum:
            ctx.add_error(field_path, "number_min", "exclusive_minimum", min_value=rule.exclusive_minimum)

    if rule.maximum is not None:
        if value > rule.maximum:
            ctx.add_error(field_path, "number_max", "maximum", max_value=rule.maximum)

    if rule.exclusive_maximum is not None:
        if value >= rule.exclusive_maximum:
            ctx.add_error(field_path, "number_max", "exclusive_maximum", max_value=rule.exclusive_maximum)

    if rule.multiple_of is not None:
        if value % rule.multiple_of != 0:
            ctx.add_error(field_path, "number_multiple_of", "multiple_of", multiple_of=rule.multiple_of)

    if rule.enum is not None:
        if value not in rule.enum:
            ctx.add_error(
                field_path,
                "string_enum",
                "enum",
                allowed_values=", ".join(str(v) for v in rule.enum),
            )


def _validate_array(
    value: List[Any],
    rule: ValidationRule,
    field_path: str,
    ctx: ValidationContext,
    root_data: Any = None,
) -> None:
    if rule.min_items is not None and len(value) < rule.min_items:
        ctx.add_error(field_path, "array_min_length", "min_items", min_length=rule.min_items)

    if rule.max_items is not None and len(value) > rule.max_items:
        ctx.add_error(field_path, "array_max_length", "max_items", max_length=rule.max_items)

    if rule.unique_items:
        seen = []
        for item in value:
            if _is_hashable(item):
                if item in seen:
                    ctx.add_error(field_path, "array_unique", "unique_items", duplicate=str(item))
                    break
                seen.append(item)
            else:
                for s in seen:
                    if s == item:
                        ctx.add_error(field_path, "array_unique", "unique_items", duplicate=str(item))
                        break
                else:
                    seen.append(item)
                    continue
                break

    if rule.items is not None:
        ctx.push_depth()
        try:
            for i, item in enumerate(value):
                item_path = f"{field_path}[{i}]"
                validate_field(item, rule.items, item_path, ctx, root_data, None)
        finally:
            ctx.pop_depth()


def _is_hashable(obj: Any) -> bool:
    try:
        hash(obj)
        return True
    except TypeError:
        return False


def _validate_object(
    value: Dict[str, Any],
    rule: ValidationRule,
    field_path: str,
    ctx: ValidationContext,
    root_data: Any = None,
) -> None:
    if root_data is None:
        root_data = value

    if rule.properties is not None:
        ctx.push_depth()
        try:
            for field_name, field_rule in rule.properties.items():
                child_path = f"{field_path}.{field_name}" if field_path else field_name
                field_value = value.get(field_name)

                if field_name not in value:
                    if field_rule.required:
                        if not _check_dependency_skip(field_name, field_rule, rule, value, root_data, ctx, child_path, field_path):
                            ctx.add_error(child_path, "required", "required")
                    continue

                validate_field(field_value, field_rule, child_path, ctx, root_data, value)

            if rule.dependencies:
                _validate_dependencies(value, rule.dependencies, field_path, ctx, rule, root_data)
        finally:
            ctx.pop_depth()


def _resolve_dependency_value(
    dep_field: str,
    local_data: Dict[str, Any],
    root_data: Any,
) -> Tuple[bool, Any]:
    if "." in dep_field or "[" in dep_field:
        return get_value_by_path(root_data, dep_field)
    else:
        if dep_field in local_data:
            return True, local_data[dep_field]
        else:
            return get_value_by_path(root_data, dep_field)


def _check_dependency_skip(
    field_name: str,
    field_rule: ValidationRule,
    object_rule: ValidationRule,
    local_data: Dict[str, Any],
    root_data: Any,
    ctx: ValidationContext,
    field_path: str,
    object_path: str,
) -> bool:
    if not object_rule.dependencies:
        return False

    for dep in object_rule.dependencies:
        if dep.required_field == field_name:
            dep_field = dep.field
            exists, dep_value = _resolve_dependency_value(dep_field, local_data, root_data)
            if not exists:
                dep_value = None

            if dep_value != dep.value:
                return True
    return False


def _validate_dependencies(
    local_data: Dict[str, Any],
    dependencies: List[Any],
    field_path: str,
    ctx: ValidationContext,
    object_rule: ValidationRule,
    root_data: Any = None,
) -> None:
    if root_data is None:
        root_data = local_data

    for dep in dependencies:
        dep_field = dep.field
        dep_value = dep.value
        required_field = dep.required_field

        exists, current_value = _resolve_dependency_value(dep_field, local_data, root_data)
        if not exists:
            current_value = None

        if current_value == dep_value:
            if "." in required_field or "[" in required_field:
                req_exists, req_value = get_value_by_path(root_data, required_field)
                if not req_exists or req_value is None:
                    ctx.add_error(
                        required_field,
                        "field_dependency",
                        "dependencies",
                        dep_field=dep_field,
                        dep_value=str(dep_value),
                    )
            else:
                if required_field not in local_data or local_data[required_field] is None:
                    full_path = f"{field_path}.{required_field}" if field_path else required_field
                    ctx.add_error(
                        full_path,
                        "field_dependency",
                        "dependencies",
                        dep_field=dep_field,
                        dep_value=str(dep_value),
                    )


def _validate_date(
    value: str,
    rule: ValidationRule,
    field_path: str,
    ctx: ValidationContext,
) -> None:
    try:
        dt = parse_iso_date(value)
    except ValueError:
        ctx.add_error(field_path, "date_format", "type")
        return

    if rule.min_date:
        try:
            min_dt = parse_iso_date(rule.min_date)
            if dt < min_dt:
                ctx.add_error(field_path, "date_min", "min_date", min_date=rule.min_date)
        except ValueError:
            pass

    if rule.max_date:
        try:
            max_dt = parse_iso_date(rule.max_date)
            if dt > max_dt:
                ctx.add_error(field_path, "date_max", "max_date", max_date=rule.max_date)
        except ValueError:
            pass


def _validate_custom_expression(
    value: Any,
    rule: ValidationRule,
    field_path: str,
    ctx: ValidationContext,
    root_data: Any = None,
    parent_data: Optional[Dict[str, Any]] = None,
) -> None:
    try:
        result = safe_eval_expression(
            rule.custom_expression or "",
            value=value,
            data=root_data if root_data is not None else (parent_data or {}),
        )
        if not result:
            ctx.add_error(
                field_path,
                "custom_expression",
                "custom_expression",
                expression=rule.custom_expression,
            )
    except ExpressionError as e:
        ctx.add_error(
            field_path,
            "expression_invalid",
            "custom_expression",
            error=str(e),
        )


def validate_data(
    data: Dict[str, Any],
    rules: Dict[str, ValidationRule],
    language: str = "zh",
    max_depth: int = DEFAULT_MAX_DEPTH,
    timeout: float = DEFAULT_VALIDATION_TIMEOUT,
) -> Tuple[bool, List[ValidationErrorItem]]:
    ctx = ValidationContext(language=language, max_depth=max_depth, timeout=timeout)

    try:
        expanded_rules = expand_flat_rules(rules)
        object_rule = ValidationRule(
            type=RuleType.OBJECT,
            properties=expanded_rules,
        )
        validate_field(data, object_rule, "", ctx)
    except TimeoutError:
        ctx.add_error("", "validation_timeout", "timeout")
    except ValueError as e:
        if "Max depth exceeded" in str(e):
            ctx.add_error("", "max_depth_exceeded", "max_depth", max_depth=max_depth)
        else:
            raise

    return len(ctx.errors) == 0, ctx.errors


async def validate_data_async(
    data: Dict[str, Any],
    rules: Dict[str, ValidationRule],
    language: str = "zh",
    max_depth: int = DEFAULT_MAX_DEPTH,
    timeout: float = DEFAULT_VALIDATION_TIMEOUT,
) -> Tuple[bool, List[ValidationErrorItem]]:
    import asyncio
    return await asyncio.to_thread(
        validate_data,
        data,
        rules,
        language,
        max_depth,
        timeout,
    )
