import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

print("=== Test: 通过规则集 CRUD 使用点号路径 key ===")

# 1. 创建规则集，用点号路径当 key
create_payload = {
    "rule_set_id": "test-flat-path-rules",
    "name": "Test Flat Path Rules",
    "description": "测试点号路径规则",
    "rules": {
        "user.name": {"type": "string", "required": True, "min_length": 2},
        "user.address.city": {"type": "string", "required": True},
        "user.age": {"type": "integer", "minimum": 0}
    }
}

print("\n1. 创建规则集")
response = requests.post(f"{BASE_URL}/rule-sets", json=create_payload)
print(f"   Status: {response.status_code}")
if response.status_code != 201:
    print(f"   Response: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    exit(1)
created = response.json()
print(f"   Created: {created['rule_set_id']}")
print(f"   Rules keys: {list(created['rules'].keys())}")
print(f"   Rules: {json.dumps(created['rules'], indent=2, ensure_ascii=False)[:500]}")

# 2. 获取规则集，确认保存正确
print("\n2. 获取规则集")
response = requests.get(f"{BASE_URL}/rule-sets/test-flat-path-rules")
print(f"   Status: {response.status_code}")
rs = response.json()
print(f"   Rules keys: {list(rs['rules'].keys())}")

# 3. 使用规则集校验 - 有效数据
print("\n3. 使用规则集校验 - 有效数据")
validate_payload = {
    "rule_set_id": "test-flat-path-rules",
    "data": {
        "user": {
            "name": "John Doe",
            "address": {
                "city": "Beijing"
            },
            "age": 30
        }
    }
}
response = requests.post(f"{BASE_URL}/validate", json=validate_payload)
result = response.json()
print(f"   Status: {response.status_code}")
print(f"   Valid: {result['valid']}")
print(f"   Errors: {result['total_errors']}")
for e in result["errors"]:
    print(f"     - {e['field']}: {e['message']}")

# 4. 使用规则集校验 - 缺失必填项
print("\n4. 使用规则集校验 - 缺失必填项")
validate_payload2 = {
    "rule_set_id": "test-flat-path-rules",
    "data": {
        "user": {
            "name": "J",
            "address": {}
        }
    }
}
response = requests.post(f"{BASE_URL}/validate", json=validate_payload2)
result = response.json()
print(f"   Status: {response.status_code}")
print(f"   Valid: {result['valid']}")
print(f"   Errors: {result['total_errors']}")
for e in result["errors"]:
    print(f"     - {e['field']}: {e['message']} ({e['code']})")

# 5. 清理
print("\n5. 清理规则集")
response = requests.delete(f"{BASE_URL}/rule-sets/test-flat-path-rules")
print(f"   Status: {response.status_code}")

print("\n=== Done ===")
