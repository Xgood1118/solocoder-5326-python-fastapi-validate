import json
from validators import (
    parse_path,
    join_path,
    get_value_by_path,
    path_exists,
    validate_data,
)
from models import ValidationRule, RuleType, FieldDependency


def test_parse_path():
    print("=== Test 1: parse_path ===")

    test_cases = [
        ("", []),
        ("name", ["name"]),
        ("user.name", ["user", "name"]),
        ("user.address.city", ["user", "address", "city"]),
        ("items[0]", ["items", 0]),
        ("items[0].name", ["items", 0, "name"]),
        ("users[2].profile.email", ["users", 2, "profile", "email"]),
        ("data.list[0].nested[1].value", ["data", "list", 0, "nested", 1, "value"]),
    ]

    for path_str, expected in test_cases:
        result = parse_path(path_str)
        status = "PASS" if result == expected else "FAIL"
        print(f"  {status}: '{path_str}' -> {result}")
        assert result == expected, f"Expected {expected}, got {result}"

    print("PASSED\n")


def test_join_path():
    print("=== Test 2: join_path ===")

    test_cases = [
        ("", "name", "name"),
        ("user", "name", "user.name"),
        ("user.address", "city", "user.address.city"),
        ("items", 0, "items[0]"),
        ("items[0]", "name", "items[0].name"),
        ("", 0, "[0]"),
    ]

    for base, segment, expected in test_cases:
        result = join_path(base, segment)
        status = "PASS" if result == expected else "FAIL"
        print(f"  {status}: join_path('{base}', {repr(segment)}) = '{result}'")
        assert result == expected, f"Expected {expected}, got {result}"

    print("PASSED\n")


def test_get_value_by_path():
    print("=== Test 3: get_value_by_path ===")

    data = {
        "name": "John",
        "user": {
            "name": "John Doe",
            "address": {
                "city": "Beijing",
                "zip": "100000"
            }
        },
        "items": [
            {"id": 1, "name": "Item 1"},
            {"id": 2, "name": "Item 2"},
            {"id": 3, "name": "Item 3"},
        ],
        "nested": {
            "list": [
                {"value": "a"},
                {"value": "b"},
            ]
        }
    }

    test_cases = [
        ("name", True, "John"),
        ("user.name", True, "John Doe"),
        ("user.address.city", True, "Beijing"),
        ("user.address.zip", True, "100000"),
        ("items[0].name", True, "Item 1"),
        ("items[1].id", True, 2),
        ("items[2].name", True, "Item 3"),
        ("nested.list[1].value", True, "b"),
        ("nonexistent", False, None),
        ("user.nonexistent", False, None),
        ("items[10].name", False, None),
        ("items[0].nonexistent", False, None),
    ]

    for path, expected_exists, expected_value in test_cases:
        exists, value = get_value_by_path(data, path)
        status = "PASS" if exists == expected_exists and (not expected_exists or value == expected_value) else "FAIL"
        print(f"  {status}: '{path}' -> exists={exists}, value={repr(value)}")
        assert exists == expected_exists, f"Path '{path}': expected exists={expected_exists}"
        if expected_exists:
            assert value == expected_value, f"Path '{path}': expected {expected_value}, got {value}"

    print("PASSED\n")


def test_path_exists():
    print("=== Test 4: path_exists ===")

    data = {"a": {"b": [1, 2, 3]}}

    assert path_exists(data, "a") == True
    assert path_exists(data, "a.b") == True
    assert path_exists(data, "a.b[0]") == True
    assert path_exists(data, "a.b[2]") == True
    assert path_exists(data, "a.b[3]") == False
    assert path_exists(data, "c") == False

    print("PASSED\n")


def test_expression_with_path_access():
    print("=== Test 5: Custom expression with path access to root data ===")

    rules = {
        "user": ValidationRule(
            type=RuleType.OBJECT,
            properties={
                "age": ValidationRule(
                    type=RuleType.INTEGER,
                    custom_expression="value >= data.min_age and value <= data.max_age",
                ),
            },
        ),
        "min_age": ValidationRule(type=RuleType.INTEGER),
        "max_age": ValidationRule(type=RuleType.INTEGER),
    }

    data = {
        "min_age": 18,
        "max_age": 65,
        "user": {
            "age": 25,
        },
    }

    valid, errors = validate_data(data, rules)
    print(f"  age=25 (min=18, max=65): valid={valid}")
    assert valid, f"Expected valid, got errors: {[e.message for e in errors]}"

    data["user"]["age"] = 15
    valid, errors = validate_data(data, rules)
    print(f"  age=15 (min=18, max=65): valid={valid}")
    assert not valid

    print("PASSED\n")


def test_expression_deep_path_access():
    print("=== Test 6: Deep path access in expressions ===")

    rules = {
        "profile": ValidationRule(
            type=RuleType.OBJECT,
            properties={
                "settings": ValidationRule(
                    type=RuleType.OBJECT,
                    properties={
                        "score": ValidationRule(
                            type=RuleType.NUMBER,
                            custom_expression="value >= data.config.min_score and value <= data.config.max_score",
                        ),
                    },
                ),
            },
        ),
        "config": ValidationRule(
            type=RuleType.OBJECT,
            properties={
                "min_score": ValidationRule(type=RuleType.NUMBER),
                "max_score": ValidationRule(type=RuleType.NUMBER),
            },
        ),
    }

    data = {
        "config": {"min_score": 0, "max_score": 100},
        "profile": {"settings": {"score": 75}},
    }

    valid, errors = validate_data(data, rules)
    print(f"  score=75 (min=0, max=100): valid={valid}")
    assert valid

    data["profile"]["settings"]["score"] = 150
    valid, errors = validate_data(data, rules)
    print(f"  score=150 (min=0, max=100): valid={valid}")
    assert not valid

    print("PASSED\n")


def test_cross_level_dependency():
    print("=== Test 7: Cross-level field dependencies ===")

    from models import FieldDependency

    rules = {
        "account_type": ValidationRule(type=RuleType.STRING, required=True),
        "profile": ValidationRule(
            type=RuleType.OBJECT,
            properties={
                "business_name": ValidationRule(type=RuleType.STRING),
                "personal_id": ValidationRule(type=RuleType.STRING),
            },
            dependencies=[
                FieldDependency(field="account_type", value="business", required_field="business_name"),
                FieldDependency(field="account_type", value="personal", required_field="personal_id"),
            ],
        ),
    }

    data_business = {
        "account_type": "business",
        "profile": {
            "business_name": "Acme Corp",
        },
    }
    valid, errors = validate_data(data_business, rules)
    print(f"  Business account with business_name: valid={valid}")
    assert valid, f"Expected valid, got errors: {[e.message for e in errors]}"

    data_business_missing = {
        "account_type": "business",
        "profile": {},
    }
    valid, errors = validate_data(data_business_missing, rules)
    print(f"  Business account missing business_name: valid={valid}")
    for e in errors:
        print(f"    - {e.field}: {e.message}")
    assert not valid
    assert any("business_name" in e.field for e in errors)

    data_personal = {
        "account_type": "personal",
        "profile": {
            "personal_id": "12345",
        },
    }
    valid, errors = validate_data(data_personal, rules)
    print(f"  Personal account with personal_id: valid={valid}")
    assert valid

    print("PASSED\n")


def test_array_element_path_in_errors():
    print("=== Test 8: Array element paths in error messages ===")

    rules = {
        "users": ValidationRule(
            type=RuleType.ARRAY,
            items=ValidationRule(
                type=RuleType.OBJECT,
                properties={
                    "name": ValidationRule(type=RuleType.STRING, required=True, min_length=2),
                    "age": ValidationRule(type=RuleType.INTEGER, minimum=0),
                },
            ),
        ),
    }

    data = {
        "users": [
            {"name": "Alice", "age": 30},
            {"name": "B", "age": 25},
            {"name": "Charlie", "age": -5},
            {"age": 20},
        ],
    }

    valid, errors = validate_data(data, rules)
    print(f"  Valid: {valid}, errors: {len(errors)}")
    for e in errors:
        print(f"    - {e.field}: {e.message}")

    expected_paths = ["users[1].name", "users[2].age", "users[3].name"]
    for expected_path in expected_paths:
        assert any(e.field == expected_path for e in errors), f"Missing error for path: {expected_path}"
        print(f"    ✓ Found error for '{expected_path}'")

    print("PASSED\n")


def test_deeply_nested_object_paths():
    print("=== Test 9: Deeply nested object paths ===")

    rules = {
        "a": ValidationRule(
            type=RuleType.OBJECT,
            properties={
                "b": ValidationRule(
                    type=RuleType.OBJECT,
                    properties={
                        "c": ValidationRule(
                            type=RuleType.OBJECT,
                            properties={
                                "d": ValidationRule(
                                    type=RuleType.OBJECT,
                                    properties={
                                        "e": ValidationRule(type=RuleType.STRING, required=True),
                                    },
                                ),
                            },
                        ),
                    },
                ),
            },
        ),
    }

    data = {"a": {"b": {"c": {"d": {}}}}}

    valid, errors = validate_data(data, rules)
    print(f"  Valid: {valid}, errors: {len(errors)}")
    for e in errors:
        print(f"    - {e.field}: {e.message}")

    assert any(e.field == "a.b.c.d.e" for e in errors), "Expected error at path 'a.b.c.d.e'"
    print("    ✓ Found error at 'a.b.c.d.e'")

    print("PASSED\n")


def test_mixed_array_object_paths():
    print("=== Test 10: Mixed array and object paths ===")

    rules = {
        "groups": ValidationRule(
            type=RuleType.ARRAY,
            items=ValidationRule(
                type=RuleType.OBJECT,
                properties={
                    "name": ValidationRule(type=RuleType.STRING, required=True),
                    "members": ValidationRule(
                        type=RuleType.ARRAY,
                        items=ValidationRule(
                            type=RuleType.OBJECT,
                            properties={
                                "username": ValidationRule(type=RuleType.STRING, required=True, min_length=3),
                            },
                        ),
                    ),
                },
            ),
        ),
    }

    data = {
        "groups": [
            {
                "name": "Admins",
                "members": [
                    {"username": "admin"},
                    {"username": "ab"},
                ],
            },
            {
                "members": [
                    {"username": "user1"},
                ],
            },
        ],
    }

    valid, errors = validate_data(data, rules)
    print(f"  Valid: {valid}, errors: {len(errors)}")
    for e in errors:
        print(f"    - {e.field}: {e.message}")

    expected_paths = [
        "groups[0].members[1].username",
        "groups[1].name",
    ]
    for expected_path in expected_paths:
        assert any(e.field == expected_path for e in errors), f"Missing error for path: {expected_path}"
        print(f"    ✓ Found error for '{expected_path}'")

    print("PASSED\n")


if __name__ == "__main__":
    tests = [
        test_parse_path,
        test_join_path,
        test_get_value_by_path,
        test_path_exists,
        test_expression_with_path_access,
        test_expression_deep_path_access,
        test_cross_level_dependency,
        test_array_element_path_in_errors,
        test_deeply_nested_object_paths,
        test_mixed_array_object_paths,
    ]

    passed = 0
    failed = 0
    failed_tests = []

    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            failed += 1
            failed_tests.append((test.__name__, str(e)))
            import traceback
            traceback.print_exc()
            print(f"FAILED: {e}\n")

    print("=" * 60)
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)} tests")
    if failed_tests:
        print("\nFailed tests:")
        for name, error in failed_tests:
            print(f"  - {name}: {error}")
    print("=" * 60)
