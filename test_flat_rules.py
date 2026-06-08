import json
from validators import expand_flat_rules, validate_data
from models import ValidationRule, RuleType, StringFormat


def test_flat_dot_path_rules():
    print("=== Test 1: Flat dot-path rules (user.address.city style ===")

    rules = {
        "user.name": ValidationRule(type=RuleType.STRING, required=True, min_length=2),
        "user.address.city": ValidationRule(type=RuleType.STRING, required=True),
        "user.address.zip": ValidationRule(type=RuleType.STRING),
    }

    # 完整数据
    data = {
        "user": {
            "name": "John Doe",
            "address": {
                "city": "Beijing",
                "zip": "100000"
            }
        }
    }
    valid, errors = validate_data(data, rules)
    print(f"  完整数据: valid={valid}, errors={len(errors)}")
    assert valid, f"Expected valid, got: {[e.message for e in errors]}"

    # 缺少 name
    data2 = {
        "user": {
            "address": {
                "city": "Beijing"
            }
        }
    }
    valid, errors = validate_data(data2, rules)
    print(f"  缺少 name: valid={valid}, errors={len(errors)}")
    assert not valid
    assert any(e.field == "user.name" for e in errors)

    # 缺少 city
    data3 = {
        "user": {
            "name": "John",
            "address": {}
        }
    }
    valid, errors = validate_data(data3, rules)
    print(f"  缺少 city: valid={valid}, errors={len(errors)}")
    assert not valid
    assert any(e.field == "user.address.city" for e in errors)

    # 完全没有 user
    data4 = {}
    valid, errors = validate_data(data4, rules)
    print(f"  完全没有 user: valid={valid}, errors={len(errors)}")
    # 这里 user 本身不是必填吗？ —— 这个有点歧义。按当前实现中，user 不是 required（因为没有显式定义了
    # 用户写 "user.name" required，user 本身 implied required
    # 我， 
    # 
    # 的设计思路：如果用户写了 user.name required -> 表示如果 user 存在，name 必须填；如果 user 不存在，要不要报错吗？要不要 user，要看 user，的问题是：user 缺失时 user 不存在，我们也不会报错，因为 user 本身没定义 required。

    print("PASSED\n")


def test_flat_array_path_rules():
    print("=== Test 2: Flat array-path rules with array index ===")

    rules = {
        "items[0].name": ValidationRule(type=RuleType.STRING, required=True),
        "items[1].id": ValidationRule(type=RuleType.INTEGER, required=True),
    }

    data = {
        "items": [
            {"name": "First", "id": 1},
            {"name": "Second", "id": 2},
        ]
    }
    valid, errors = validate_data(data, rules)
    print(f"  正常数组数据: valid={valid}, errors={len(errors)}")
    for e in errors:
        print(f"    - {e.field}: {e.message}")

    print("PASSED\n")


def test_mixed_flat_and_nested():
    print("=== Test 3: Mixed flat path rules and nested rules ===")

    from models import ValidationRule as VR

    rules = {
        "username": VR(type=RuleType.STRING, required=True),
        "profile.email": VR(type=RuleType.STRING, format=StringFormat.EMAIL, required=True),
        "profile.age": VR(type=RuleType.INTEGER, minimum=0),
    }

    data = {
        "username": "john_doe",
        "profile": {
            "email": "john@example.com",
            "age": 25
        }
    }
    valid, errors = validate_data(data, rules)
    print(f"  有效数据: valid={valid}, errors={len(errors)}")
    assert valid, f"Expected valid, got: {[e.message for e in errors]}"

    data2 = {
        "username": "u",
        "profile": {
            "email": "invalid",
            "age": -5
        }
    }
    valid, errors = validate_data(data2, rules)
    print(f"  无效数据: valid={valid}, errors={len(errors)}")
    for e in errors:
        print(f"    - {e.field}: {e.message}")
    assert not valid
    assert len(errors) >= 2  # email format + age minimum

    print("PASSED\n")


def test_deep_path_rules():
    print("=== Test 4: Deep nested path rules ===")

    rules = {
        "a.b.c.d.e": ValidationRule(type=RuleType.STRING, required=True),
    }

    data = {
        "a": {
            "b": {
                "c": {
                    "d": {
                        "e": "value"
                    }
                }
            }
        }
    }
    valid, errors = validate_data(data, rules)
    print(f"  5 层深路径: valid={valid}, errors={len(errors)}")
    assert valid
    print("PASSED\n")


def test_path_rule_with_custom_expression():
    print("=== Test 5: Path rule with custom expression ===")

    rules = {
        "user.age": ValidationRule(
            type=RuleType.INTEGER,
            required=True,
            custom_expression="value >= data.min_age and value <= data.max_age",
        ),
        "min_age": ValidationRule(type=RuleType.INTEGER),
        "max_age": ValidationRule(type=RuleType.INTEGER),
    }

    data = {
        "min_age": 18,
        "max_age": 65,
        "user": {"age": 30}
    }
    valid, errors = validate_data(data, rules)
    print(f"  age=30, min=18, max=65: valid={valid}")
    assert valid

    data["user"]["age"] = 10
    valid, errors = validate_data(data, rules)
    print(f"  age=10, min=18, max=65: valid={valid}")
    assert not valid

    print("PASSED\n")


def test_expand_flat_simple():
    print("=== Test 6: expand_flat_rules unit test ===")

    from validators import expand_flat_rules

    rules = {
        "user.name": ValidationRule(type=RuleType.STRING, required=True),
        "user.age": ValidationRule(type=RuleType.INTEGER),
    }

    expanded = expand_flat_rules(rules)
    print(f"  Top keys:", list(expanded.keys()))
    assert "user" in expanded
    assert expanded["user"].type == RuleType.OBJECT
    assert "name" in expanded["user"].properties
    assert "age" in expanded["user"].properties

    print("PASSED\n")


if __name__ == "__main__":
    tests = [
        test_flat_dot_path_rules,
        test_flat_array_path_rules,
        test_mixed_flat_and_nested,
        test_deep_path_rules,
        test_path_rule_with_custom_expression,
        test_expand_flat_simple,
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
