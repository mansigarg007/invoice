from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str
    quantity: float = 1.0
    unit_price: float = 0.0
    line_total: float = 0.0
    confidence: float = 0.95


class FieldCitation(BaseModel):
    field_name: str
    label: str
    value: str
    confidence: float = 0.95
    page: int = 1
    bbox: Optional[list[float]] = None  # Normalized [x0, y0, x1, y1] in 0..1 page coordinates
    snippet: Optional[str] = None


class ExtractedInvoice(BaseModel):
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    vendor_name: Optional[str] = None
    vendor_tax_id: Optional[str] = None
    po_number: Optional[str] = None
    currency: str = "USD"
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    tax_rate_pct: Optional[float] = None
    total_amount: Optional[float] = None
    notes: Optional[str] = None
    line_items: list[LineItem] = Field(default_factory=list)
    document_type: Literal["DIGITAL_PDF", "SCANNED_PDF", "IMAGE"] = "DIGITAL_PDF"
    extraction_method: str = "PyMuPDF Structural Parser"
    ocr_applied: bool = False
    skew_angle_deg: float = 0.0
    overall_confidence: float = 0.95
    citations: list[FieldCitation] = Field(default_factory=list)
    raw_text: str = ""


class PoCandidate(BaseModel):
    po_number: str
    vendor_id: str
    vendor_name: str
    description: str
    total_amount: float
    committed_amount: float
    remaining_balance: float
    status: str
    match_type: Literal["EXACT", "FUZZY_SEMANTIC", "VENDOR_ONLY"]
    confidence: float
    breakdown: dict[str, float] = Field(default_factory=dict)
    score_calculation: str = ""
    line_items: list[dict[str, Any]] = Field(default_factory=list)


class PoMatchResult(BaseModel):
    status: Literal["EXACT_MATCH", "FUZZY_SUGGESTED", "NO_MATCH"]
    matched_po: Optional[PoCandidate] = None
    candidates: list[PoCandidate] = Field(default_factory=list)
    reasoning: str = ""


class ValidationRuleResult(BaseModel):
    rule_id: str
    rule_name: str
    category: Literal["SCHEMA", "MATH_INTEGRITY", "FRAUD_DUPLICATE", "VENDOR", "TOLERANCE", "PO_BALANCE"]
    status: Literal["PASS", "WARN", "FAIL"]
    expected_value: str
    actual_value: str
    formula: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class PipelineStageLog(BaseModel):
    stage_num: int
    stage_key: Literal["INGEST_EXTRACT", "PO_MATCH", "DETERMINISTIC_RULES", "DECISION_LEDGER"]
    title: str
    status: Literal["PENDING", "RUNNING", "COMPLETED", "WARNING", "FAILED"]
    duration_ms: int = 0
    summary: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)


class InvoiceRunResult(BaseModel):
    run_id: str
    filename: str
    created_at: str
    decision: Literal["APPROVE", "FLAG_FOR_REVIEW", "REJECT"]
    decision_reason: str
    executive_summary: str
    vendor_email_draft: Optional[str] = None
    total_duration_ms: int
    page_count: int = 1
    page_image_urls: list[str] = Field(default_factory=list)
    extracted: ExtractedInvoice
    po_match: PoMatchResult
    validation_rules: list[ValidationRuleResult] = Field(default_factory=list)
    stages: list[PipelineStageLog] = Field(default_factory=list)
    hitl_resolved: bool = False
    hitl_action: Optional[str] = None
    hitl_note: Optional[str] = None


class HitlActionRequest(BaseModel):
    action: Literal["APPROVE_OVERRIDE", "CONFIRM_PO_MATCH", "REJECT_FINAL"]
    confirmed_po_number: Optional[str] = None
    reviewer_note: str = ""
