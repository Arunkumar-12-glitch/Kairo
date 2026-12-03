"""Shared enums for the pure domain core. Time is an integer tick everywhere."""
from __future__ import annotations

from enum import StrEnum

Tick = int


class Capability(StrEnum):
    VIEW = "view"
    EDIT_PARAMS = "edit_params"
    APPROVE_ACTION = "approve_action"
    EXPORT = "export"
    ADMIN = "admin"


class Confidence(StrEnum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class Provenance(StrEnum):
    DECLARED = "declared"
    DATA_SUGGESTED = "data_suggested"
    LLM_SUGGESTED = "llm_suggested"


class EdgeStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"


class Validation(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    UNTESTABLE = "untestable"
    UNVALIDATED = "unvalidated"


class IncidentStatus(StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    ACTIONED = "actioned"
    RESOLVED = "resolved"
