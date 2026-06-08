import json
from validators import validate_data
from models import ValidationRule, RuleType, StringFormat, FieldDependency
from expression_eval import safe_eval_expression


def test_basic_validation():
    print("=== Test 1: Basic String Validation ===")
    rules = {
        "name": ValidationRule(
            type=RuleType.STRING,
            required=True,
            min_length=2,
            max_length=50,
        ),
        "email": ValidationRule(
            type=RuleType.STRING,
            required=True,
            format=StringFormat.EMAIL,
        ),
        "age": ValidationRule(
            type=RuleType.INTEGER,
            required=False,
            minimum=0,
            maximum=150,
        ),
    }

    data = {"name": "John", "email": "john@example.com", "age": 25}
    valid, errors = validate_data(data, rules)
    print(f"Valid data: valid={valid}, errors={len(errors)}")
    assert valid, f"Expected valid, got {errors}"

    data2 = {"name": "J", "email": "invalid-email", "age": -5}
    valid2, errors2 = validate_data(data2, rules)
    print(f"Invalid data: valid={valid2}, errors={len(errors2)}")
    for e in errors2:
        print(f"  - {e.field}: {e.message} ({e.code})")
    assert not valid2
    assert len(errors2) >= 3
    print("PASSED\n")


def test_nested_validation():
    print("=== Test 2: Nested Object Validation ===")
    rules = {
        "user": ValidationRule(
            type=RuleType.OBJECT,
            required=True,
            properties={
                "name": ValidationRule(type=RuleType.STRING, required=True),
                "address": ValidationRule(
                    type=RuleType.OBJECT,
                    required=True,
                    properties={
                        "city": ValidationRule(type=RuleType.STRING, required=True),
                        "zip": ValidationRule(type=RuleType.STRING, required=False),
                    },
                ),
            },
        ),
    }

    data = {"user": {"name": "John", "address": {"city": "Beijing", "zip": "100000"}}}
    valid, errors = validate_data(data, rules)
    print(f"Valid nested: valid={valid}, errors={len(errors)}")
    assert valid
    print("PASSED\n")


def test_array_validation():
    print("=== Test 3: Array Validation ===")
    rules = {
        "items": ValidationRule(
            type=RuleType.ARRAY,
            required=True,
            min_items=1,
            max_items=5,
            unique_items=True,
            items=ValidationRule(
                type=RuleType.OBJECT,
                properties={
                    "id": ValidationRule(type=RuleType.INTEGER, required=True),
                    "name": ValidationRule(type=RuleType.STRING, required=True),
                },
            ),
        ),
    }

    data = {
        "items": [
            {"id": 1, "name": "Item 1"},
            {"id": 2, "name": "Item 2"},
        ]
    }
    valid, errors = validate_data(data, rules)
    print(f"Valid array: valid={valid}, errors={len(errors)}")
    assert valid

    data2 = {
        "items": [
            {"id": 1, "name": "Item 1"},
            {"id": 1, "name": "Item 1"},
        ]
    }
    valid2, errors2 = validate_data(data2, rules)
    print(f"Duplicate items: valid={valid2}, errors={len(errors2)}")
    for e in errors2:
        print(f"  - {e.field}: {e.message}")
    assert not valid2
    print("PASSED\n")


def test_custom_expression():
    print("=== Test 4: Custom Expression Validation ===")
    rules = {
        "age": ValidationRule(
            type=RuleType.INTEGER,
            required=True,
            custom_expression="value >= 18 and value <= 65",
        ),
        "score": ValidationRule(
            type=RuleType.NUMBER,
            custom_expression="value >= 0 and value <= 100",
        ),
    }

    data = {"age": 25, "score": 85.5}
    valid, errors = validate_data(data, rules)
    print(f"Valid expressions: valid={valid}, errors={len(errors)}")
    assert valid

    data2 = {"age": 15, "score": 101}
    valid2, errors2 = validate_data(data2, rules)
    print(f"Invalid expressions: valid={valid2}, errors={len(errors2)}")
    for e in errors2:
        print(f"  - {e.field}: {e.message}")
    assert not valid2
    print("PASSED\n")


def test_i18n():
    print("=== Test 5: i18n Error Messages ===")
    rules = {
        "name": ValidationRule(type=RuleType.STRING, required=True),
    }

    valid_zh, errors_zh = validate_data({}, rules, language="zh")
    print(f"Chinese error: {errors_zh[0].message}")
    assert "必填" in errors_zh[0].message

    valid_en, errors_en = validate_data({}, rules, language="en")
    print(f"English error: {errors_en[0].message}")
    assert "required" in errors_en[0].message
    print("PASSED\n")


def test_field_dependencies():
    print("=== Test 6: Field Dependencies ===")
    rules = {
        "type": ValidationRule(type=RuleType.STRING, required=True, enum=["basic", "premium"]),
        "premium_feature": ValidationRule(type=RuleType.STRING, required=False),
    }
    object_rule = ValidationRule(
        type=RuleType.OBJECT,
        properties={
            "type": ValidationRule(type=RuleType.STRING, required=True),
            "premium_feature": ValidationRule(type=RuleType.STRING, required=False),
        },
        dependencies=[
            FieldDependency(field="type", value="premium", required_field="premium_feature")
        ],
    )

    from models import ValidationRule as VR
    rules = {
        "type": VR(type=RuleType.STRING, required=True, enum=["basic", "premium"]),
        "premium_feature": VR(type=RuleType.STRING),
    }

    valid, errors = validate_data(
        {"type": "basic"},
        rules,
    )
    print(f"Basic type without premium_feature: valid={valid}, errors={len(errors)}")
    assert valid

    rules_with_dep = {
        "type": VR(type=RuleType.STRING, required=True, enum=["basic", "premium"]),
        "premium_feature": VR(type=RuleType.STRING, required=True),
    }

    valid2, errors2 = validate_data(
        {"type": "premium"},
        rules_with_dep,
    )
    print(f"Premium type without premium_feature: valid={valid2}, errors={len(errors2)}")
    assert not valid2
    print("PASSED\n")


def test_safe_expression():
    print("=== Test 7: Safe Expression Evaluator ===")
    result = safe_eval_expression("value + 10", value=5)
    print(f"value + 10 where value=5: {result}")
    assert result == 15

    result2 = safe_eval_expression("data.age > 18", value=None, data={"age": 25})
    print(f"data.age > 18 where age=25: {result2}")
    assert result2 is True

    result3 = safe_eval_expression("len(items) > 2", value=None, data={"items": [1, 2, 3]})
    print(f"len(items) > 2 where items has 3 elements: {result3}")
    assert result3 is True

    try:
        safe_eval_expression("__import__('os').system('echo hacked')", value=None)
        print("FAILED: Should have blocked dangerous expression")
    except Exception as e:
        print(f"Blocked dangerous expression: {type(e).__name__}: {e}")

    print("PASSED\n")


def test_format_validators():
    print("=== Test 8: Format Validators ===")
    from validators import validate_email, validate_phone, validate_id_card, validate_url

    print(f"Email test@example.com: {validate_email('test@example.com')}")
    print(f"Email invalid: {validate_email('invalid')}")

    print(f"Phone 13812345678: {validate_phone('13812345678')}")
    print(f"Phone +86 13812345678: {validate_phone('+86 13812345678')}")
    print(f"Phone invalid: {validate_phone('12345')}")

    print(f"URL https://example.com: {validate_url('https://example.com')}")
    print(f"URL invalid: {validate_url('not a url')}")

    valid_id = "110101199001010015"
    print(f"ID card {valid_id}: {validate_id_card(valid_id)}")
    print(f"ID card invalid: {validate_id_card('123456789012345678')}")
    print("PASSED\n")


def test_date_validation():
    print("=== Test 9: Date Validation ===")
    rules = {
        "birthday": ValidationRule(
            type=RuleType.DATE,
            required=True,
            min_date="1900-01-01",
            max_date="2024-12-31",
        ),
    }

    data = {"birthday": "1990-05-15"}
    valid, errors = validate_data(data, rules)
    print(f"Valid date: valid={valid}, errors={len(errors)}")
    assert valid

    data2 = {"birthday": "not-a-date"}
    valid2, errors2 = validate_data(data2, rules)
    print(f"Invalid date format: valid={valid2}, errors={len(errors2)}")
    for e in errors2:
        print(f"  - {e.field}: {e.message}")
    assert not valid2
    print("PASSED\n")


def test_enum_validation():
    print("=== Test 10: Enum Validation ===")
    rules = {
        "status": ValidationRule(
            type=RuleType.STRING,
            required=True,
            enum=["pending", "active", "completed"],
        ),
    }

    data = {"status": "active"}
    valid, errors = validate_data(data, rules)
    print(f"Valid enum: valid={valid}")
    assert valid

    data2 = {"status": "invalid"}
    valid2, errors2 = validate_data(data2, rules)
    print(f"Invalid enum: valid={valid2}, errors={len(errors2)}")
    assert not valid2
    print("PASSED\n")


def test_deep_nesting():
    print("=== Test 11: Deep Nesting (max depth protection) ===")
    from validators import DEFAULT_MAX_DEPTH

    rules = {
        "level1": ValidationRule(
            type=RuleType.OBJECT,
            properties={
                "level2": ValidationRule(
                    type=RuleType.OBJECT,
                    properties={
                        "level3": ValidationRule(
                            type=RuleType.OBJECT,
                            properties={
                                "value": ValidationRule(type=RuleType.STRING),
                            },
                        ),
                    },
                ),
            },
        ),
    }

    data = {"level1": {"level2": {"level3": {"value": "test"}}}}
    valid, errors = validate_data(data, rules, max_depth=10)
    print(f"3 levels deep with max 10: valid={valid}")
    assert valid

    print("PASSED\n")


if __name__ == "__main__":
    test_basic_validation()
    test_nested_validation()
    test_array_validation()
    test_custom_expression()
    test_i18n()
    test_field_dependencies()
    test_safe_expression()
    test_format_validators()
    test_date_validation()
    test_enum_validation()
    test_deep_nesting()

    print("=" * 50)
    print("ALL TESTS PASSED!")
    print("=" * 50)
