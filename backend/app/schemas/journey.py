"""API shapes for the simplified student journey. No internal codes reach the student."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.intake import StrictBaseModel, normalize_email

TimelineStatus = Literal["planned", "awaiting_update", "in_progress", "completed"]
OutcomePhase = Literal["planned", "in_progress", "completed"]


# --- Requests ---


class SharingPreviewRequest(StrictBaseModel):
    departmentIds: list[uuid.UUID] = Field(min_length=1, max_length=20)


class SharingDecisionRequest(StrictBaseModel):
    departmentId: uuid.UUID
    decision: Literal["approved", "rejected"]
    # Identifies exactly what the student was looking at when they decided.
    proposalHash: str = Field(min_length=64, max_length=64)


class SharingApprovalRequest(StrictBaseModel):
    planId: uuid.UUID


class RoadmapApprovalRequest(StrictBaseModel):
    roadmapId: uuid.UUID
    planHash: str = Field(min_length=64, max_length=64)


class ActionUpdateRequest(StrictBaseModel):
    status: Literal["in_progress", "completed"]
    note: str = Field(max_length=2000)

    @field_validator("note")
    @classmethod
    def check_note(cls, value: str) -> str:
        if len(value.strip()) < 10:
            raise ValueError("Describe what actually happened (at least 10 characters).")
        return value.strip()


class StudentContactRequest(StrictBaseModel):
    email: str | None = Field(default=None, max_length=320)
    studentId: str | None = Field(default=None, min_length=1, max_length=100)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str | None) -> str | None:
        return normalize_email(value)


# --- Responses ---


class StudentContactResponse(StrictBaseModel):
    maskedEmail: str | None
    linkedToStudent: bool


class SharedItem(StrictBaseModel):
    label: str
    text: str
    whyRelevant: str


class SharingDepartment(StrictBaseModel):
    departmentId: uuid.UUID
    name: str
    icon: str
    whyRelevant: str
    problemAddressed: str
    assistance: str
    explanation: str
    selected: bool
    expectedHelp: str | None
    items: list[SharedItem]
    proposalHash: str | None
    decision: Literal["pending", "approved", "rejected"]
    decidedAt: datetime | None


class SharingPlanView(StrictBaseModel):
    planId: uuid.UUID
    version: int
    status: Literal["recommended", "proposed", "approved"]
    approvedAt: datetime | None
    departments: list[SharingDepartment]


class RoadmapAction(StrictBaseModel):
    actionId: uuid.UUID
    key: str
    departmentId: uuid.UUID
    departmentName: str
    icon: str
    title: str
    description: str
    whyNeeded: str
    howItHelps: str
    expectedOutcome: str
    deliverable: str
    estimatedDays: int
    dependsOn: list[str]
    status: TimelineStatus
    plannedStart: datetime | None
    plannedEnd: datetime | None
    actualStartedAt: datetime | None
    actualCompletedAt: datetime | None
    verifiedResult: str | None


class RoadmapView(StrictBaseModel):
    roadmapId: uuid.UUID
    version: int
    sharingPlanVersion: int
    status: Literal["draft", "approved"]
    planHash: str
    problemStatement: str
    expectedOutcome: str
    totalWorkingDays: int
    approvedAt: datetime | None
    actions: list[RoadmapAction]
    completedCount: int
    inProgressCount: int
    # Planned date for the consolidated outcome: the working day after the last action.
    outcomePlannedFor: datetime | None


class OutcomeDepartment(StrictBaseModel):
    name: str
    work: list[str]


class VerifiedResult(StrictBaseModel):
    department: str
    action: str
    result: str
    completedAt: datetime


class OutcomeView(StrictBaseModel):
    outcomeId: uuid.UUID
    phase: OutcomePhase
    problem: str
    supportPathway: str
    departments: list[OutcomeDepartment]
    verifiedResults: list[VerifiedResult]
    nextSteps: list[str]
    goodToKnow: list[str]
    createdAt: datetime


class EmailDeliveryView(StrictBaseModel):
    status: Literal["sending", "sent", "failed"]
    sentAt: datetime | None
    lastAttemptAt: datetime


class JourneyResponse(StrictBaseModel):
    """Everything the three student screens need, so they never disagree with each other."""

    caseId: uuid.UUID
    caseReady: bool
    problemSummary: str
    timezone: str
    hasEarlierRecords: bool
    maskedEmail: str | None
    sharing: SharingPlanView | None
    roadmap: RoadmapView | None
    outcome: OutcomeView | None
    email: EmailDeliveryView | None


class DepartmentAction(StrictBaseModel):
    actionId: uuid.UUID
    title: str
    description: str
    deliverable: str
    status: TimelineStatus
    plannedStart: datetime | None
    plannedEnd: datetime | None


class DepartmentViewResponse(StrictBaseModel):
    """All that a department can see: its own approved snapshot and its own actions."""

    caseId: uuid.UUID
    departmentName: str
    approvedAt: datetime
    expectedHelp: str
    items: list[SharedItem]
    actions: list[DepartmentAction]
