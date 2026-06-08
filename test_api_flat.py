import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

print("=== Test 1: 点号路径规则，嵌套数据 ===")
payload = {
    "rules": {
        "user.name": {"type": "string", "required": True, "min_length": 2},
        "user.address.city": {"type": "string", "required": True},
        "user.address.zip": {"type": "string"}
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
print(f"  Status: {response.status_code}")
print(f"  Valid: {result['valid']}")
print(f"  Errors: {result['total_errors']}")
for e in result["errors"]:
    print(f"    - {e['field']}: {e['message']}")
print()

print("=== Test 2: 缺失嵌套必填字段 ===")
payload["data"] = {
    "user": {
        "name": "J",
        "address": {}
    }
}
response = requests.post(f"{BASE_URL}/validate", json=payload)
result = response.json()
print(f"  Status: {response.status_code}")
print(f"  Valid: {result['valid']}")
print(f"  Errors: {result['total_errors']}")
for e in result["errors"]:
    print(f"    - {e['field']}: {e['message']} ({e['code']})")
print()

print("=== Test 3: 完全没有 user 对象 ===")
payload["data"] = {}
response = requests.post(f"{BASE_URL}/validate", json=payload)
result = response.json()
print(f"  Status: {response.status_code}")
print(f"  Valid: {result['valid']}")
print(f"  Errors: {result['total_errors']}")
for e in result["errors"]:
    print(f"    - {e['field']}: {e['message']}")
print()

print("=== Test 4: 数组路径规则 ===")
payload2 = {
    "rules": {
        "items[0].name": {"type": "string", "required": True},
        "items[1].id": {"type": "integer", "required": True}
    },
    "data": {
        "items": [
            {"name": "First"},
            {"name": "Second"}
        ]
    }
}
response = requests.post(f"{BASE_URL}/validate", json=payload2)
result = response.json()
print(f"  Status: {response.status_code}")
print(f"  Valid: {result['valid']}")
print(f"  Errors: {result['total_errors']}")
for e in result["errors"]:
    print(f"    - {e['field']}: {e['message']}")
print()

print("=== Test 5: 深度嵌套路径 ===")
payload3 = {
    "rules": {
        "a.b.c.d.e": {"type": "string", "required": True}
    },
    "data": {
        "a": {
            "b": {
                "c": {
                    "d": {
                        "e": "hello"
                    }
                }
            }
        }
    }
}
response = requests.post(f"{BASE_URL}/validate", json=payload3)
result = response.json()
print(f"  Status: {response.status_code}")
print(f"  Valid: {result['valid']}")
print(f"  Errors: {result['total_errors']}")
for e in result["errors"]:
    print(f"    - {e['field']}: {e['message']}")
print()

print("=== Test 6: 混合 flat + nested 规则 ===")
payload4 = {
    "rules": {
        "username": {"type": "string", "required": True},
        "profile.email": {"type": "string", "format": "email", "required": True}
    },
    "data": {
        "username": "john",
        "profile": {
            "email": "john@example.com"
        }
    }
}
response = requests.post(f"{BASE_URL}/validate", json=payload4)
result = response.json()
print(f"  Status: {response.status_code}")
print(f"  Valid: {result['valid']}")
print(f"  Errors: {result['total_errors']}")
for e in result["errors"]:
    print(f"    - {e['field']}: {e['message']}")
print()

print("=== Test 7: 自定义表达式 + 路径访问根数据 ===")
payload5 = {
    "rules": {
        "user.age": {
            "type": "integer",
            "required": True,
            "custom_expression": "value >= data.min_age and value <= data.max_age"
        },
        "min_age": {"type": "integer"},
        "max_age": {"type": "integer"}
    },
    "data": {
        "min_age": 18,
        "max_age": 65,
        "user": {"age": 30}
    }
}
response = requests.post(f"{BASE_URL}/validate", json=payload5)
result = response.json()
print(f"  Status: {response.status_code}")
print(f"  Valid: {result['valid']}")
print(f"  Errors: {result['total_errors']}")
for e in result["errors"]:
    print(f"    - {e['field']}: {e['message']}")
print()
