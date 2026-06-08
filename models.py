from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import datetime
from enum import Enum


class RuleType(str, Enum):
    STRING = "string"
    NUMBER = "number"
    INTEGER = "integer"
    BOOLEAN = "boolean"
    ARRAY = "array"
    OBJECT = "object"
    DATE = "date"
    ANY = "any"


class StringFormat(str, Enum):
    EMAIL = "email"
    URL = "url"
    PHONE = "phone"
    ID_CARD = "id_card"
    NONE = "none"


class FieldDependency(BaseModel):
    field: str
    value: Any
    required_field: str


class ValidationRule(BaseModel):
    type: Optional[RuleType] = None
    required: bool = False
    nullable: bool = False

    min_length: Optional[int] = Field(None, ge=0)
    max_length: Optional[int] = Field(None, ge=0)
    pattern: Optional[str] = None
    enum: Optional[List[Any]] = None
    format: Optional[StringFormat] = None

    minimum: Optional[float] = None
    maximum: Optional[float] = None
    exclusive_minimum: Optional[float] = None
    exclusive_maximum: Optional[float] = None
    multiple_of: Optional[float] = Field(None, gt=0)

    min_items: Optional[int] = Field(None, ge=0)
    max_items: Optional[int] = Field(None, ge=0)
    unique_items: bool = False
    items: Optional["ValidationRule"] = None

    properties: Optional[Dict[str, "ValidationRule"]] = None
    additional_properties: Union[bool, "ValidationRule"] = True
    dependencies: Optional[List[FieldDependency]] = None

    min_date: Optional[str] = None
    max_date: Optional[str] = None

    custom_expression: Optional[str] = None
    description: Optional[str] = None

    @field_validator("pattern")
    @classmethod
    def validate_pattern(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            from expression_eval import is_safe_regex
            if not is_safe_regex(v):
                raise ValueError("Unsafe regex pattern detected (potential ReDoS)")
        return v

    @model_validator(mode="after")
    def check_consistency(self) -> "ValidationRule":
        if self.min_length is not None and self.max_length is not None:
            if self.min_length > self.max_length:
                raise ValueError("min_length must be <= max_length")
        if self.minimum is not None and self.maximum is not None:
            if self.minimum > self.maximum:
                raise ValueError("minimum must be <= maximum")
        if self.min_items is not None and self.max_items is not None:
            if self.min_items > self.max_items:
                raise ValueError("min_items must be <= max_items")
        return self


ValidationRule.model_rebuild()


class RuleSet(BaseModel):
    rule_set_id: str = Field(..., min_length=1, max_length=255)
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    rules: Dict[str, ValidationRule] = Field(default_factory=dict)
    version: str = "1.0.0"
    status: str = "draft"
    deprecated: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    published_at: Optional[datetime] = None
    deprecated_at: Optional[datetime] = None
    created_by: Optional[str] = None
    last_modified_by: Optional[str] = None
    last_modified_at: Optional[datetime] = None


class RuleSetCreate(BaseModel):
    rule_set_id: str = Field(..., min_length=1, max_length=255)
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    rules: Dict[str, ValidationRule] = Field(default_factory=dict)


class RuleSetUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    rules: Optional[Dict[str, ValidationRule]] = None
    status: Optional[str] = None
    deprecated: Optional[bool] = None


class ValidationErrorItem(BaseModel):
    field: str
    code: str
    message: str
    rule: Optional[str] = None


class ValidationResult(BaseModel):
    valid: bool
    errors: List[ValidationErrorItem] = Field(default_factory=list)
    total_errors: int = 0


class ValidateRequest(BaseModel):
    rule_set_id: Optional[str] = None
    rules: Optional[Dict[str, ValidationRule]] = None
    data: Dict[str, Any]

    @model_validator(mode="after")
    def check_rules_source(self) -> "ValidateRequest":
        if self.rule_set_id is None and self.rules is None:
            raise ValueError("Either rule_set_id or rules must be provided")
        return self


class BatchValidateRequest(BaseModel):
    rule_set_id: Optional[str] = None
    rules: Optional[Dict[str, ValidationRule]] = None
    data_list: List[Dict[str, Any]] = Field(..., min_length=1)
    batch_size: Optional[int] = Field(100, ge=1, le=1000)

    @model_validator(mode="after")
    def check_rules_source(self) -> "BatchValidateRequest":
        if self.rule_set_id is None and self.rules is None:
            raise ValueError("Either rule_set_id or rules must be provided")
        return self


class BatchValidationResult(BaseModel):
    total_count: int
    valid_count: int
    invalid_count: int
    pass_rate: float
    results: List[ValidationResult] = Field(default_factory=list)


class RuleSetListResponse(BaseModel):
    items: List[RuleSet] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 20


class ImportRequest(BaseModel):
    rule_sets: List[RuleSetCreate]
    conflict_strategy: str = Field("skip", pattern="^(skip|overwrite|rename)$")


class ImportResult(BaseModel):
    imported: int = 0
    skipped: int = 0
    overwritten: int = 0
    renamed: int = 0
    errors: List[str] = Field(default_factory=list)


class ExportRequest(BaseModel):
    rule_set_ids: Optional[List[str]] = None


class TestCase(BaseModel):
    name: str
    data: Dict[str, Any]
    expected_valid: bool
    expected_error_count: Optional[int] = None


class TestRequest(BaseModel):
    rule_set_id: Optional[str] = None
    rules: Optional[Dict[str, ValidationRule]] = None
    test_cases: List[TestCase] = Field(..., min_length=1)

    @model_validator(mode="after")
    def check_rules_source(self) -> "TestRequest":
        if self.rule_set_id is None and self.rules is None:
            raise ValueError("Either rule_set_id or rules must be provided")
        return self


class TestResultItem(BaseModel):
    name: str
    passed: bool
    actual_valid: bool
    actual_errors: int
    expected_valid: bool
    expected_errors: Optional[int] = None
    errors: List[ValidationErrorItem] = Field(default_factory=list)
    message: Optional[str] = None


class TestResult(BaseModel):
    total: int
    passed: int
    failed: int
    pass_rate: float
    results: List[TestResultItem] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    version: str
    timestamp: datetime
