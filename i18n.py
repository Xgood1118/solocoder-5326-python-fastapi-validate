from typing import Dict, Optional

MESSAGES: Dict[str, Dict[str, str]] = {
    "zh": {
        "required": "字段为必填项",
        "type_mismatch": "类型不匹配，期望 {expected_type}，实际为 {actual_type}",
        "string_min_length": "字符串长度不能少于 {min_length} 个字符",
        "string_max_length": "字符串长度不能超过 {max_length} 个字符",
        "string_pattern": "字符串格式不匹配正则表达式 {pattern}",
        "string_enum": "值必须是以下之一: {allowed_values}",
        "number_min": "数值不能小于 {min_value}",
        "number_max": "数值不能大于 {max_value}",
        "number_integer": "数值必须是整数",
        "number_multiple_of": "数值必须是 {multiple_of} 的倍数",
        "number_range": "数值必须在 {min_value} 到 {max_value} 之间",
        "array_min_length": "数组长度不能少于 {min_length}",
        "array_max_length": "数组长度不能超过 {max_length}",
        "array_unique": "数组元素必须唯一，发现重复值: {duplicate}",
        "array_element_type": "数组元素类型不匹配",
        "date_format": "日期格式必须是 ISO 8601 格式",
        "date_min": "日期不能早于 {min_date}",
        "date_max": "日期不能晚于 {max_date}",
        "format_email": "邮箱格式不正确",
        "format_url": "URL 格式不正确",
        "format_phone": "手机号格式不正确",
        "format_id_card": "身份证号格式不正确",
        "custom_expression": "自定义表达式校验失败: {expression}",
        "field_dependency": "当 {dep_field} 为 {dep_value} 时，此字段为必填项",
        "regex_unsafe": "正则表达式过于复杂，存在 ReDoS 风险",
        "expression_invalid": "表达式语法错误: {error}",
        "expression_unsafe": "表达式包含不安全的操作",
        "max_depth_exceeded": "嵌套深度超过最大限制 {max_depth}",
        "validation_timeout": "校验超时",
        "rule_set_not_found": "规则集不存在",
        "rule_set_exists": "规则集已存在",
        "rule_set_deprecated": "规则集已弃用",
        "batch_too_large": "批量校验数据量超过限制 {max_batch_size}",
        "quota_exhausted": "配额已用尽",
        "invalid_rule_format": "无效的规则格式: {detail}",
        "test_failed": "测试用例失败: {case_name}",
        "version_conflict": "版本冲突，请基于最新版本重新编辑",
        "rule_in_use": "规则集正在使用中，无法删除",
    },
    "en": {
        "required": "Field is required",
        "type_mismatch": "Type mismatch, expected {expected_type}, got {actual_type}",
        "string_min_length": "String length must be at least {min_length} characters",
        "string_max_length": "String length must not exceed {max_length} characters",
        "string_pattern": "String does not match pattern {pattern}",
        "string_enum": "Value must be one of: {allowed_values}",
        "number_min": "Number must be at least {min_value}",
        "number_max": "Number must not exceed {max_value}",
        "number_integer": "Number must be an integer",
        "number_multiple_of": "Number must be a multiple of {multiple_of}",
        "number_range": "Number must be between {min_value} and {max_value}",
        "array_min_length": "Array length must be at least {min_length}",
        "array_max_length": "Array length must not exceed {max_length}",
        "array_unique": "Array elements must be unique, duplicate found: {duplicate}",
        "array_element_type": "Array element type mismatch",
        "date_format": "Date must be in ISO 8601 format",
        "date_min": "Date must not be earlier than {min_date}",
        "date_max": "Date must not be later than {max_date}",
        "format_email": "Invalid email format",
        "format_url": "Invalid URL format",
        "format_phone": "Invalid phone number format",
        "format_id_card": "Invalid ID card number format",
        "custom_expression": "Custom expression validation failed: {expression}",
        "field_dependency": "This field is required when {dep_field} is {dep_value}",
        "regex_unsafe": "Regex pattern is too complex, potential ReDoS risk",
        "expression_invalid": "Invalid expression syntax: {error}",
        "expression_unsafe": "Expression contains unsafe operations",
        "max_depth_exceeded": "Nesting depth exceeds maximum limit {max_depth}",
        "validation_timeout": "Validation timed out",
        "rule_set_not_found": "Rule set not found",
        "rule_set_exists": "Rule set already exists",
        "rule_set_deprecated": "Rule set is deprecated",
        "batch_too_large": "Batch size exceeds limit {max_batch_size}",
        "quota_exhausted": "Quota exhausted",
        "invalid_rule_format": "Invalid rule format: {detail}",
        "test_failed": "Test case failed: {case_name}",
        "version_conflict": "Version conflict, please re-edit based on the latest version",
        "rule_in_use": "Rule set is in use and cannot be deleted",
    },
}


def get_message(code: str, language: str = "zh", **kwargs) -> str:
    lang = language if language in MESSAGES else "zh"
    template = MESSAGES[lang].get(code, MESSAGES["zh"].get(code, code))
    try:
        return template.format(**kwargs)
    except (KeyError, ValueError):
        return template


def parse_accept_language(accept_language: Optional[str]) -> str:
    if not accept_language:
        return "zh"
    languages = accept_language.split(",")
    for lang in languages:
        lang = lang.strip().split(";")[0].strip().lower()
        if lang.startswith("zh"):
            return "zh"
        if lang.startswith("en"):
            return "en"
    return "zh"
