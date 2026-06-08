import requests
import json

BASE_URL = "http://localhost:8000/api/v1"


def test_health_check():
    print("=== Test 1: Health Check ===")
    response = requests.get(f"{BASE_URL}/health")
    print(f"Status: {response.status_code}")
    print(f"Body: {json.dumps(response.json(), indent=2)}")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    print("PASSED\n")


def test_validate_with_rules():
    print("=== Test 2: Validate with inline rules ===")
    payload = {
        "rules": {
            "name": {
                "type": "string",
                "required": True,
                "min_length": 2,
                "max_length": 50
            },
            "email": {
                "type": "string",
                "required": True,
                "format": "email"
            },
            "age": {
                "type": "integer",
                "required": False,
                "minimum": 0,
                "maximum": 150
            }
        },
        "data": {
            "name": "John",
            "email": "john@example.com",
            "age": 25
        }
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    print(f"Status: {response.status_code}")
    result = response.json()
    print(f"Valid: {result['valid']}, Errors: {result['total_errors']}")
    assert response.status_code == 200
    assert result["valid"] is True
    assert result["total_errors"] == 0
    print("PASSED\n")


def test_validate_with_errors():
    print("=== Test 3: Validate with errors ===")
    payload = {
        "rules": {
            "name": {
                "type": "string",
                "required": True,
                "min_length": 2
            },
            "email": {
                "type": "string",
                "required": True,
                "format": "email"
            }
        },
        "data": {
            "name": "J",
            "email": "invalid-email"
        }
    }
    headers = {"Accept-Language": "zh"}
    response = requests.post(f"{BASE_URL}/validate", json=payload, headers=headers)
    print(f"Status: {response.status_code}")
    result = response.json()
    print(f"Valid: {result['valid']}, Errors: {result['total_errors']}")
    for e in result["errors"]:
        print(f"  - {e['field']}: {e['message']} ({e['code']})")
    assert response.status_code == 200
    assert result["valid"] is False
    assert result["total_errors"] >= 2
    print("PASSED\n")


def test_validate_english():
    print("=== Test 4: Validate with English messages ===")
    payload = {
        "rules": {
            "name": {
                "type": "string",
                "required": True
            }
        },
        "data": {}
    }
    headers = {"Accept-Language": "en"}
    response = requests.post(f"{BASE_URL}/validate", json=payload, headers=headers)
    result = response.json()
    print(f"Message: {result['errors'][0]['message']}")
    assert "required" in result["errors"][0]["message"].lower()
    print("PASSED\n")


def test_nested_validation():
    print("=== Test 5: Nested object validation ===")
    payload = {
        "rules": {
            "user": {
                "type": "object",
                "required": True,
                "properties": {
                    "name": {"type": "string", "required": True},
                    "address": {
                        "type": "object",
                        "required": True,
                        "properties": {
                            "city": {"type": "string", "required": True},
                            "zip": {"type": "string"}
                        }
                    }
                }
            }
        },
        "data": {
            "user": {
                "name": "John",
                "address": {
                    "city": "Beijing",
                    "zip": "100000"
                }
            }
        }
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid: {result['valid']}, Errors: {result['total_errors']}")
    assert result["valid"] is True
    print("PASSED\n")


def test_array_validation():
    print("=== Test 6: Array validation ===")
    payload = {
        "rules": {
            "items": {
                "type": "array",
                "required": True,
                "min_items": 1,
                "max_items": 5,
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer", "required": True},
                        "name": {"type": "string", "required": True}
                    }
                }
            }
        },
        "data": {
            "items": [
                {"id": 1, "name": "Item 1"},
                {"id": 2, "name": "Item 2"},
                {"id": 3, "name": "Item 3"}
            ]
        }
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid: {result['valid']}, Errors: {result['total_errors']}")
    assert result["valid"] is True
    print("PASSED\n")


def test_array_field_path():
    print("=== Test 7: Array field paths ===")
    payload = {
        "rules": {
            "items": {
                "type": "array",
                "required": True,
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "required": True}
                    }
                }
            }
        },
        "data": {
            "items": [
                {"name": "Valid"},
                {"name": 123},
                {}
            ]
        }
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid: {result['valid']}, Errors: {result['total_errors']}")
    for e in result["errors"]:
        print(f"  - {e['field']}: {e['message']}")
    assert any("items[1].name" in e["field"] for e in result["errors"])
    assert any("items[2].name" in e["field"] for e in result["errors"])
    print("PASSED\n")


def test_custom_expression():
    print("=== Test 8: Custom expression validation ===")
    payload = {
        "rules": {
            "age": {
                "type": "integer",
                "required": True,
                "custom_expression": "value >= 18 and value <= 65"
            }
        },
        "data": {"age": 25}
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid (age=25): {result['valid']}")
    assert result["valid"] is True

    payload["data"]["age"] = 15
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid (age=15): {result['valid']}")
    assert result["valid"] is False
    print("PASSED\n")


def test_rule_set_crud():
    print("=== Test 9: Rule Set CRUD ===")

    create_payload = {
        "rule_set_id": "test-user-rules",
        "name": "Test User Validation Rules",
        "description": "Test rules for user validation",
        "rules": {
            "username": {
                "type": "string",
                "required": True,
                "min_length": 3,
                "max_length": 20
            },
            "email": {
                "type": "string",
                "required": True,
                "format": "email"
            }
        }
    }

    response = requests.post(f"{BASE_URL}/rule-sets", json=create_payload)
    print(f"Create status: {response.status_code}")
    assert response.status_code == 201
    created = response.json()
    print(f"Created rule set: {created['rule_set_id']}")

    response = requests.get(f"{BASE_URL}/rule-sets/test-user-rules")
    print(f"Get status: {response.status_code}")
    assert response.status_code == 200

    response = requests.get(f"{BASE_URL}/rule-sets")
    print(f"List status: {response.status_code}, total: {response.json()['total']}")
    assert response.status_code == 200
    assert response.json()["total"] >= 1

    update_payload = {
        "name": "Updated User Rules",
        "description": "Updated description"
    }
    response = requests.put(f"{BASE_URL}/rule-sets/test-user-rules", json=update_payload)
    print(f"Update status: {response.status_code}")
    assert response.status_code == 200

    print("PASSED\n")


def test_validate_with_rule_set():
    print("=== Test 10: Validate using stored rule set ===")
    payload = {
        "rule_set_id": "test-user-rules",
        "data": {
            "username": "john_doe",
            "email": "john@example.com"
        }
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid: {result['valid']}, Errors: {result['total_errors']}")
    assert result["valid"] is True
    print("PASSED\n")


def test_batch_validate():
    print("=== Test 11: Batch validation ===")
    data_list = [
        {"username": "user1", "email": "user1@example.com"},
        {"username": "u", "email": "invalid"},
        {"username": "user3", "email": "user3@example.com"},
        {"username": "", "email": "user4@example.com"},
    ]
    payload = {
        "rule_set_id": "test-user-rules",
        "data_list": data_list,
        "batch_size": 2
    }
    response = requests.post(f"{BASE_URL}/validate/batch", json=payload)
    result = response.json()
    print(f"Total: {result['total_count']}")
    print(f"Valid: {result['valid_count']}")
    print(f"Invalid: {result['invalid_count']}")
    print(f"Pass rate: {result['pass_rate']:.2%}")
    assert result["total_count"] == 4
    assert result["valid_count"] == 2
    assert result["invalid_count"] == 2
    print("PASSED\n")


def test_date_validation():
    print("=== Test 12: Date validation ===")
    payload = {
        "rules": {
            "birthday": {
                "type": "date",
                "required": True,
                "min_date": "1900-01-01",
                "max_date": "2024-12-31"
            }
        },
        "data": {"birthday": "1990-05-15"}
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid date: {result['valid']}")
    assert result["valid"] is True

    payload["data"]["birthday"] = "not-a-date"
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Invalid date: {result['valid']}")
    assert result["valid"] is False
    print("PASSED\n")


def test_phone_validation():
    print("=== Test 13: Phone number validation ===")
    payload = {
        "rules": {
            "phone": {
                "type": "string",
                "required": True,
                "format": "phone"
            }
        },
        "data": {"phone": "13812345678"}
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid phone (11-digit): {result['valid']}")
    assert result["valid"] is True

    payload["data"]["phone"] = "+86 138 1234 5678"
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid phone (+86 with spaces): {result['valid']}")
    assert result["valid"] is True

    payload["data"]["phone"] = "12345"
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Invalid phone: {result['valid']}")
    assert result["valid"] is False
    print("PASSED\n")


def test_id_card_validation():
    print("=== Test 14: ID card validation ===")
    payload = {
        "rules": {
            "id_card": {
                "type": "string",
                "required": True,
                "format": "id_card"
            }
        },
        "data": {"id_card": "110101199001010015"}
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid ID card: {result['valid']}")
    assert result["valid"] is True

    payload["data"]["id_card"] = "123456789012345678"
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Invalid ID card: {result['valid']}")
    assert result["valid"] is False
    print("PASSED\n")


def test_request_validation_error():
    print("=== Test 15: Request validation (422 error) ===")
    payload = {
        "data": {"name": "test"}
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    print(f"Status: {response.status_code}")
    result = response.json()
    print(f"Detail: {result.get('detail', '')}")
    print(f"Errors count: {len(result.get('errors', []))}")
    assert response.status_code == 422
    print("PASSED\n")


def test_test_rules():
    print("=== Test 16: Test rules with test cases ===")
    payload = {
        "rule_set_id": "test-user-rules",
        "test_cases": [
            {
                "name": "Valid user",
                "data": {"username": "valid_user", "email": "valid@example.com"},
                "expected_valid": True
            },
            {
                "name": "Invalid email",
                "data": {"username": "test", "email": "not-an-email"},
                "expected_valid": False
            }
        ]
    }
    response = requests.post(f"{BASE_URL}/validate/test", json=payload)
    result = response.json()
    print(f"Total: {result['total']}, Passed: {result['passed']}, Failed: {result['failed']}")
    print(f"Pass rate: {result['pass_rate']:.2%}")
    for t in result["results"]:
        print(f"  - {t['name']}: {'PASS' if t['passed'] else 'FAIL'}")
    assert result["total"] == 2
    assert result["passed"] == 2
    print("PASSED\n")


def test_import_export():
    print("=== Test 17: Import/Export rule sets ===")

    export_payload = {"rule_set_ids": ["test-user-rules"]}
    response = requests.post(f"{BASE_URL}/rule-sets/export", json=export_payload)
    print(f"Export status: {response.status_code}")
    export_data = response.json()
    assert response.status_code == 200
    assert "rule_sets" in export_data
    assert len(export_data["rule_sets"]) == 1
    print(f"Exported {len(export_data['rule_sets'])} rule set(s)")

    print("PASSED\n")


def test_enum_validation():
    print("=== Test 18: Enum validation ===")
    payload = {
        "rules": {
            "status": {
                "type": "string",
                "required": True,
                "enum": ["pending", "active", "completed"]
            }
        },
        "data": {"status": "active"}
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid enum: {result['valid']}")
    assert result["valid"] is True

    payload["data"]["status"] = "invalid_status"
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Invalid enum: {result['valid']}")
    assert result["valid"] is False
    print("PASSED\n")


def test_url_validation():
    print("=== Test 19: URL validation ===")
    payload = {
        "rules": {
            "website": {
                "type": "string",
                "required": True,
                "format": "url"
            }
        },
        "data": {"website": "https://www.example.com"}
    }
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Valid URL: {result['valid']}")
    assert result["valid"] is True

    payload["data"]["website"] = "not-a-url"
    response = requests.post(f"{BASE_URL}/validate", json=payload)
    result = response.json()
    print(f"Invalid URL: {result['valid']}")
    assert result["valid"] is False
    print("PASSED\n")


def test_delete_rule_set():
    print("=== Test 20: Delete rule set ===")
    response = requests.delete(f"{BASE_URL}/rule-sets/test-user-rules")
    print(f"Delete status: {response.status_code}")
    assert response.status_code == 204

    response = requests.get(f"{BASE_URL}/rule-sets/test-user-rules")
    print(f"Get after delete: {response.status_code}")
    assert response.status_code == 404
    print("PASSED\n")


if __name__ == "__main__":
    tests = [
        test_health_check,
        test_validate_with_rules,
        test_validate_with_errors,
        test_validate_english,
        test_nested_validation,
        test_array_validation,
        test_array_field_path,
        test_custom_expression,
        test_rule_set_crud,
        test_validate_with_rule_set,
        test_batch_validate,
        test_date_validation,
        test_phone_validation,
        test_id_card_validation,
        test_request_validation_error,
        test_test_rules,
        test_import_export,
        test_enum_validation,
        test_url_validation,
        test_delete_rule_set,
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
            print(f"FAILED: {e}\n")

    print("=" * 60)
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)} tests")
    if failed_tests:
        print("\nFailed tests:")
        for name, error in failed_tests:
            print(f"  - {name}: {error}")
    print("=" * 60)
