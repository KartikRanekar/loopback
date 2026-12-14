from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.intake import StrictBaseModel

RoutingRoleType = Literal["primary", "supporting", "conditional", "alternative"]
SharingReadinessType = Literal["ready", "blocked", "partial"]
SupportPlanStatusType = Literal[
    "draft", "validated", "blocked", "approved_for_feature_04"
]


class RoutingPolicyEvidence(StrictBaseModel):
    sourceDocument: str
    section: str | None = None
    excerpt: str
    sourceUri: str | None = None


class DepartmentRoutingNodeSchema(StrictBaseModel):
    id: str
    departmentName: str
    role: RoutingRoleType
    priorityRank: int
    selectionRationale: str
    requirementAddressed: str
    proposedTask: str
    permittedInformation: list[str] = Field(default_factory=list)
    policyEvidence: list[RoutingPolicyEvidence] = Field(default_factory=list)
    availability: str
    assignedOwner: str | None = None
    dependencies: list[str] = Field(default_factory=list)
    alternativeRouting: str | None = None
    sharingReadiness: SharingReadinessType
    includedInPlan: bool


class SupportPlanTaskSchema(StrictBaseModel):
    id: str
    departmentId: str
    departmentName: str
    role: RoutingRoleType
    sequenceOrder: int
    taskTitle: str = ""
    requirementAddressed: str = ""
    taskDescription: str
    selectionRationale: str = ""
    priority: int = 1
    permittedInformation: list[str] = Field(default_factory=list)
    dependsOnTaskIds: list[str] = Field(default_factory=list)
    conditionNote: str | None = None
    evidenceReferences: list[RoutingPolicyEvidence] = Field(default_factory=list)
    taskStatus: Literal["proposed", "draft", "approved"] = "proposed"
    createdAt: datetime | None = None
    updatedAt: datetime | None = None


class ConsultedSourceSchema(StrictBaseModel):
    documentTitle: str
    department: str
    effectiveDate: str | None = None
    excerpt: str


class RoutingSummarySchema(StrictBaseModel):
    verifiedRequirementsCount: int | None = None
    recommendationsCount: int | None = None
    knowledgeSourcesCount: int | None = None
    validationStatus: str
    directoryFreshness: str


class RoutingWorkspaceResponse(StrictBaseModel):
    caseId: uuid.UUID
    planId: uuid.UUID | None = None
    planVersion: int = 0
    planStatus: SupportPlanStatusType | None = None
    approvedAt: datetime | None = None
    approvedBy: str | None = None
    approvalNote: str | None = None
    knowledgeBaseStatus: Literal["retrieved", "empty", "unavailable"] = "empty"
    summary: RoutingSummarySchema
    nodes: list[DepartmentRoutingNodeSchema] = Field(default_factory=list)
    consultedSources: list[ConsultedSourceSchema] = Field(default_factory=list)
    planTasks: list[SupportPlanTaskSchema] = Field(default_factory=list)
    planApproved: bool
    canApprovePlan: bool
    canProceedToFollowThrough: bool
    blockingReasons: list[str] = Field(default_factory=list)


class SupportPlanTaskDraftInput(StrictBaseModel):
    id: str = Field(min_length=1, max_length=128)
    departmentId: uuid.UUID
    departmentName: str | None = Field(default=None, max_length=128)
    role: RoutingRoleType
    sequenceOrder: int = Field(ge=1, le=100)
    taskTitle: str | None = Field(default=None, max_length=200)
    requirementAddressed: str | None = Field(default=None, max_length=500)
    taskDescription: str = Field(min_length=3, max_length=2000)
    selectionRationale: str | None = Field(default=None, max_length=1500)
    priority: int | None = Field(default=None, ge=1, le=20)
    dependsOnTaskIds: list[str] = Field(default_factory=list, max_length=20)
    conditionNote: str | None = Field(default=None, max_length=1000)

    @field_validator("taskDescription")
    @classmethod
    def validate_description(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) < 3:
            raise ValueError("Task description must be at least 3 characters.")
        return trimmed


class RoutingPlanDraftUpdateRequest(StrictBaseModel):
    planTasks: list[SupportPlanTaskDraftInput] = Field(min_length=1, max_length=50)


class RoutingPlanApproveRequest(StrictBaseModel):
    approval_note: str | None = Field(default=None, max_length=1000)
