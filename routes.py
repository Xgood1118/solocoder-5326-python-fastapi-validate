import asyncio
import json
from datetime import datetime
from typing import Dict, List, Optional
from fastapi import APIRouter, Header, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse

from models import (
    ValidateRequest,
    BatchValidateRequest,
    BatchValidationResult,
    ValidationResult,
    ValidationErrorItem,
    RuleSet,
    RuleSetCreate,
    RuleSetUpdate,
    RuleSetListResponse,
    ImportRequest,
    ImportResult,
    ExportRequest,
    TestRequest,
    TestResult,
    TestResultItem,
    HealthResponse,
    ValidationRule,
)
from validators import validate_data, validate_data_async, DEFAULT_MAX_DEPTH, DEFAULT_VALIDATION_TIMEOUT
from i18n import parse_accept_language, get_message


router = APIRouter()

rule_sets_store: Dict[str, RuleSet] = {}


def _get_language(accept_language: Optional[str] = None) -> str:
    return parse_accept_language(accept_language)


def _get_rule_set(rule_set_id: str, language: str = "zh") -> RuleSet:
    rule_set = rule_sets_store.get(rule_set_id)
    if rule_set is None:
        msg = get_message("rule_set_not_found", language)
        raise HTTPException(status_code=404, detail=msg)
    return rule_set


def _get_rules_from_request(
    rule_set_id: Optional[str],
    rules: Optional[Dict[str, ValidationRule]],
    language: str,
) -> Dict[str, ValidationRule]:
    if rules is not None:
        return rules
    if rule_set_id is not None:
        rule_set = _get_rule_set(rule_set_id, language)
        if rule_set.deprecated:
            msg = get_message("rule_set_deprecated", language)
            raise HTTPException(status_code=410, detail=msg)
        return rule_set.rules
    raise HTTPException(status_code=400, detail="No rules provided")


@router.get("/health", response_model=HealthResponse, tags=["health"])
async def health_check():
    return HealthResponse(
        status="ok",
        version="1.0.0",
        timestamp=datetime.now(),
    )


@router.post("/validate", response_model=ValidationResult, tags=["validation"])
async def validate(
    request: ValidateRequest,
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)
    rules = _get_rules_from_request(request.rule_set_id, request.rules, language)

    valid, errors = validate_data(
        request.data,
        rules,
        language=language,
        max_depth=DEFAULT_MAX_DEPTH,
        timeout=DEFAULT_VALIDATION_TIMEOUT,
    )

    return ValidationResult(
        valid=valid,
        errors=errors,
        total_errors=len(errors),
    )


@router.post("/validate/batch", response_model=BatchValidationResult, tags=["validation"])
async def batch_validate(
    request: BatchValidateRequest,
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)
    rules = _get_rules_from_request(request.rule_set_id, request.rules, language)

    max_batch = 10000
    if len(request.data_list) > max_batch:
        msg = get_message("batch_too_large", language, max_batch_size=max_batch)
        raise HTTPException(status_code=400, detail=msg)

    batch_size = request.batch_size or 100
    data_list = request.data_list
    results = []

    for i in range(0, len(data_list), batch_size):
        batch = data_list[i:i + batch_size]
        tasks = [
            validate_data_async(
                data,
                rules,
                language=language,
                max_depth=DEFAULT_MAX_DEPTH,
                timeout=DEFAULT_VALIDATION_TIMEOUT,
            )
            for data in batch
        ]
        batch_results = await asyncio.gather(*tasks)
        for valid, errors in batch_results:
            results.append(ValidationResult(
                valid=valid,
                errors=errors,
                total_errors=len(errors),
            ))

    valid_count = sum(1 for r in results if r.valid)
    invalid_count = len(results) - valid_count
    pass_rate = valid_count / len(results) if results else 0.0

    return BatchValidationResult(
        total_count=len(results),
        valid_count=valid_count,
        invalid_count=invalid_count,
        pass_rate=pass_rate,
        results=results,
    )


@router.post("/validate/test", response_model=TestResult, tags=["validation"])
async def test_rules(
    request: TestRequest,
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)
    rules = _get_rules_from_request(request.rule_set_id, request.rules, language)

    test_results = []
    passed_count = 0

    for test_case in request.test_cases:
        valid, errors = validate_data(
            test_case.data,
            rules,
            language=language,
            max_depth=DEFAULT_MAX_DEPTH,
            timeout=DEFAULT_VALIDATION_TIMEOUT,
        )

        case_passed = valid == test_case.expected_valid
        if test_case.expected_error_count is not None:
            case_passed = case_passed and len(errors) == test_case.expected_error_count

        if case_passed:
            passed_count += 1

        test_results.append(TestResultItem(
            name=test_case.name,
            passed=case_passed,
            actual_valid=valid,
            actual_errors=len(errors),
            expected_valid=test_case.expected_valid,
            expected_errors=test_case.expected_error_count,
            errors=errors,
            message=None if case_passed else get_message("test_failed", language, case_name=test_case.name),
        ))

    total = len(test_results)
    failed_count = total - passed_count
    pass_rate = passed_count / total if total > 0 else 0.0

    return TestResult(
        total=total,
        passed=passed_count,
        failed=failed_count,
        pass_rate=pass_rate,
        results=test_results,
    )


@router.get("/rule-sets", response_model=RuleSetListResponse, tags=["rule-sets"])
async def list_rule_sets(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    include_deprecated: bool = Query(False),
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)
    items = list(rule_sets_store.values())

    if not include_deprecated:
        items = [rs for rs in items if not rs.deprecated]

    total = len(items)
    start = (page - 1) * page_size
    end = start + page_size
    paginated = items[start:end]

    return RuleSetListResponse(
        items=paginated,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/rule-sets/{rule_set_id}", response_model=RuleSet, tags=["rule-sets"])
async def get_rule_set(
    rule_set_id: str,
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)
    return _get_rule_set(rule_set_id, language)


@router.post("/rule-sets", response_model=RuleSet, status_code=201, tags=["rule-sets"])
async def create_rule_set(
    request: RuleSetCreate,
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)

    if request.rule_set_id in rule_sets_store:
        msg = get_message("rule_set_exists", language)
        raise HTTPException(status_code=409, detail=msg)

    now = datetime.now()
    rule_set = RuleSet(
        rule_set_id=request.rule_set_id,
        name=request.name,
        description=request.description,
        rules=request.rules,
        created_at=now,
        updated_at=now,
        last_modified_at=now,
    )
    rule_sets_store[request.rule_set_id] = rule_set
    return rule_set


@router.put("/rule-sets/{rule_set_id}", response_model=RuleSet, tags=["rule-sets"])
async def update_rule_set(
    rule_set_id: str,
    request: RuleSetUpdate,
    accept_language: Optional[str] = Header(None),
    if_match: Optional[str] = Header(None),
):
    language = _get_language(accept_language)
    rule_set = _get_rule_set(rule_set_id, language)

    now = datetime.now()

    if request.name is not None:
        rule_set.name = request.name
    if request.description is not None:
        rule_set.description = request.description
    if request.rules is not None:
        rule_set.rules = request.rules
    if request.status is not None:
        rule_set.status = request.status
    if request.deprecated is not None:
        rule_set.deprecated = request.deprecated
        if request.deprecated:
            rule_set.deprecated_at = now
        else:
            rule_set.deprecated_at = None

    rule_set.updated_at = now
    rule_set.last_modified_at = now

    return rule_set


@router.delete("/rule-sets/{rule_set_id}", status_code=204, tags=["rule-sets"])
async def delete_rule_set(
    rule_set_id: str,
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)
    _get_rule_set(rule_set_id, language)

    del rule_sets_store[rule_set_id]
    return Response(status_code=204)


@router.post("/rule-sets/import", response_model=ImportResult, tags=["rule-sets"])
async def import_rule_sets(
    request: ImportRequest,
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)
    result = ImportResult()

    for rs_create in request.rule_sets:
        try:
            existing = rule_sets_store.get(rs_create.rule_set_id)

            if existing is not None:
                if request.conflict_strategy == "skip":
                    result.skipped += 1
                    continue
                elif request.conflict_strategy == "overwrite":
                    now = datetime.now()
                    rule_set = RuleSet(
                        rule_set_id=rs_create.rule_set_id,
                        name=rs_create.name,
                        description=rs_create.description,
                        rules=rs_create.rules,
                        created_at=existing.created_at,
                        updated_at=now,
                        last_modified_at=now,
                    )
                    rule_sets_store[rs_create.rule_set_id] = rule_set
                    result.overwritten += 1
                    continue
                elif request.conflict_strategy == "rename":
                    new_id = f"{rs_create.rule_set_id} (imported)"
                    counter = 1
                    while new_id in rule_sets_store:
                        new_id = f"{rs_create.rule_set_id} (imported {counter})"
                        counter += 1
                    now = datetime.now()
                    rule_set = RuleSet(
                        rule_set_id=new_id,
                        name=f"{rs_create.name} (imported)",
                        description=rs_create.description,
                        rules=rs_create.rules,
                        created_at=now,
                        updated_at=now,
                        last_modified_at=now,
                    )
                    rule_sets_store[new_id] = rule_set
                    result.renamed += 1
                    continue
            else:
                now = datetime.now()
                rule_set = RuleSet(
                    rule_set_id=rs_create.rule_set_id,
                    name=rs_create.name,
                    description=rs_create.description,
                    rules=rs_create.rules,
                    created_at=now,
                    updated_at=now,
                    last_modified_at=now,
                )
                rule_sets_store[rs_create.rule_set_id] = rule_set
                result.imported += 1
        except Exception as e:
            result.errors.append(f"{rs_create.rule_set_id}: {str(e)}")

    return result


@router.post("/rule-sets/export", tags=["rule-sets"])
async def export_rule_sets(
    request: ExportRequest,
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)

    if request.rule_set_ids:
        export_list = []
        for rs_id in request.rule_set_ids:
            if rs_id in rule_sets_store:
                export_list.append(rule_sets_store[rs_id])
    else:
        export_list = list(rule_sets_store.values())

    export_data = [rs.model_dump(mode="json") for rs in export_list]

    return JSONResponse(content={"rule_sets": export_data})


@router.post("/rule-sets/dump", tags=["rule-sets"])
async def dump_rule_sets_to_file(
    filepath: str = Query(..., description="File path to dump to"),
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)

    try:
        export_data = {}
        for rs_id, rs in rule_sets_store.items():
            export_data[rs_id] = rs.model_dump(mode="json")

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)

        return {"status": "success", "count": len(export_data), "filepath": filepath}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to dump: {str(e)}")


@router.post("/rule-sets/restore", tags=["rule-sets"])
async def restore_rule_sets_from_file(
    filepath: str = Query(..., description="File path to restore from"),
    accept_language: Optional[str] = Header(None),
):
    language = _get_language(accept_language)

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        restored = 0
        for rs_id, rs_data in data.items():
            try:
                rule_set = RuleSet(**rs_data)
                rule_sets_store[rs_id] = rule_set
                restored += 1
            except Exception:
                pass

        return {"status": "success", "restored": restored, "filepath": filepath}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="File not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to restore: {str(e)}")
