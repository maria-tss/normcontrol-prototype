"""Публичные контрактные типы API; реализация правил от них не зависит."""
from typing import Literal
from pydantic import BaseModel

class Summary(BaseModel):
    blocked: int
    rules: int
    passed: int
    skipped: int
    evidence: int
    issues: int
    errors: int
    warnings: int
    fixable: int

class Source(BaseModel):
    source_id: str
    source: str
    clause: str
    rule_id: str
    value: str
    fixable: bool

class ResolvedEntry(BaseModel):
    key: str
    rule_id: str
    title: str
    category: str
    status: Literal["active","merged","conflict"]
    fixable: bool
    sources: list[Source]
    clause: str

class Conflict(ResolvedEntry):
    reason: str

class Resolution(BaseModel):
    scenario: str
    title: str
    description: str
    ruleset_id: str
    source_count: int
    merged_count: int
    effective_count: int
    entries: list[ResolvedEntry]
    conflicts: list[Conflict]

class Finding(BaseModel):
    id: str
    rule_id: str
    title: str
    clause: str
    source: str
    category: str
    location: str
    expected: str
    actual: str
    severity: Literal["error", "warning"]
    fixable: bool
    kind: Literal["violation", "manual_review"]
    excerpt: str | None
    sources: list[Source]

class Check(BaseModel):
    rule_id: str
    clause: str
    title: str
    category: str
    status: Literal["passed","issues","review","skipped","evidence","blocked"]
    findings: int

class ProfileInfo(BaseModel):
    id: str
    version: str
    title: str
    description: str

class Heading(BaseModel):
    paragraph: int
    level: int
    title: str

class Structure(BaseModel):
    sections: int
    paragraphs: int
    tables: int
    figures: int
    headings: list[Heading]

class Analysis(BaseModel):
    filename: str
    summary: Summary
    diagnostics: list[Finding]
    checks: list[Check]
    profile: ProfileInfo
    document: Structure
    resolution: Resolution
    elapsed_ms: float
    sha256: str

class FieldEdit(BaseModel):
    rule_id: str
    location: str
    before_mm: float | None
    after_mm: float

class Correction(BaseModel):
    filename: str
    before: Summary
    after: Analysis
    changes: list[FieldEdit]
    original_sha256: str
    document_b64: str
