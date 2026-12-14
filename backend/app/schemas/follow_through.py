from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.intake import StrictBaseModel

HandoffStatusType = Literal[
    "draft",
    "approved",
    "sent",
    "awaiting_acceptance",
    "accepted",
    "in_progress",
    "completed_pending_verification",
    "verified",
    "completed",
    "declined",
    "overdue",
    "escalated",
]

CaseOutcomeStateType = Literal[
    "open",
    "escalated_open",
    "resolved_pending_approval",
    "closed",
]


class FollowThroughMetricsSchema(StrictBaseModel):
    referralsPrepared: int | None = None
    referralsSent: int | None = None
    acceptedHandoffs: int | None = None
    awaitingAck: int | None = None
    overdueActions: int | None = None
    completedTasks: int | None = None


class AlternativeProposalSchema(StrictBaseModel):
    id: str
    targetDepartmentName: str
    rationale: str
    status: Literal["pending_review", "approved", "rejected"]


class DepartmentalHandoffSchema(StrictBaseModel):
    id: str
    departmentId: str
    departmentCode: str = ""
    departmentName: str
    assignedOwner: str | None = None
    status: HandoffStatusType
    permissionValidated: bool
    deliveryConfirmed: bool
    deliveryProviderStatus: str | None = None
    manualDeliveryMethod: str | None = None
    acceptanceStatusLabel: str
    acknowledgmentDeadline: str | None = None
    nextAction: str | None = None
    taskSummary: str
    outcomeNotes: str | None = None
    outcomeEvidence: list[str] = Field(default_factory=list)
    verifiedBy: str | None = None
    verifiedAt: str | None = None
    verificationNote: str | None = None
    declinedReason: str | None = None
    alternativeProposal: AlternativeProposalSchema | None = None


class CaseTimelineEventSchema(StrictBaseModel):
    id: str
    timestamp: str
    actor: str
    action: str
    result: str
    checkpointKey: str | None = None
    status: Literal["completed", "pending", "warning", "error"]


class ContinuitySummarySchema(StrictBaseModel):
    pendingAcknowledgmentsCount: int
    upcomingFollowUpsCount: int
    overdueActionsCount: int
    declinedReferralsCount: int
    alternativeProposalsCount: int
    coordinatorApprovalsRequiredCount: int


class EmailDispatchRecordSchema(StrictBaseModel):
    id: str
    category: Literal["referral", "progress", "resolution_report"]
    recipientLabel: str
    recipientAddress: str | None = None
    subject: str
    bodyPreview: str
    authorizedAttachments: list[str] = Field(default_factory=list)
    providerDeliveryStatus: str | None = None
    dispatchedAt: str | None = None
    canSend: bool
    blockedReason: str | None = None


class ResolutionReportDraftSchema(StrictBaseModel):
    originalConcernSummary: str
    departmentsAndActionsSummary: str
    resolutionOutcome: str
    nextSteps: str
    authorizedContact: str
    completionDate: str | None = None
    isFinalApproved: bool
    studentNotificationConfirmed: bool = False
    studentNotificationMethod: str | None = None


class AuditActorsSchema(StrictBaseModel):
    coordinator: str
    handoffAgent: str
    continuityAgent: str
    departmentalRecipient: str


class FollowThroughWorkspaceResponse(StrictBaseModel):
    caseId: uuid.UUID
    metrics: FollowThroughMetricsSchema
    handoffs: list[DepartmentalHandoffSchema] = Field(default_factory=list)
    timeline: list[CaseTimelineEventSchema] = Field(default_factory=list)
    continuitySummary: ContinuitySummarySchema
    emails: list[EmailDispatchRecordSchema] = Field(default_factory=list)
    resolutionReport: ResolutionReportDraftSchema | None = None
    auditActors: AuditActorsSchema
    caseOutcomeState: CaseOutcomeStateType
    canApproveClosure: bool
    closureBlockingReasons: list[str] = Field(default_factory=list)


class PrepareReferralsRequest(StrictBaseModel):
    acknowledgment_deadline_hours: int = Field(default=48, ge=1, le=720)
    recipient_emails: dict[str, str] = Field(default_factory=dict)


class SendReferralRequest(StrictBaseModel):
    recipient_email: str | None = Field(default=None, max_length=255)


class HandoffAcknowledgeRequest(StrictBaseModel):
    decision: Literal["accepted", "declined"]
    assigned_owner: str | None = Field(default=None, max_length=128)
    reason: str | None = Field(default=None, max_length=1000)
    next_action: str | None = Field(default=None, max_length=500)


class HandoffProgressUpdateRequest(StrictBaseModel):
    status: Literal[
        "in_progress",
        "completed_pending_verification",
        "overdue",
        "escalated",
    ]
    assigned_owner: str | None = Field(default=None, max_length=128)
    next_action: str | None = Field(default=None, max_length=500)
    outcome_notes: str | None = Field(default=None, max_length=2000)
    outcome_evidence: list[str] = Field(default_factory=list, max_length=20)
    escalation_reason: str | None = Field(default=None, max_length=1000)
    acknowledgment_deadline: datetime | None = None


class ManualDeliveryRequest(StrictBaseModel):
    delivery_method: str = Field(min_length=3, max_length=128)
    recipient_note: str | None = Field(default=None, max_length=500)


class HandoffVerifyOutcomeRequest(StrictBaseModel):
    decision: Literal["verified", "rejected"]
    verification_note: str = Field(min_length=3, max_length=1000)


class StudentNotificationRecordRequest(StrictBaseModel):
    method: str = Field(min_length=3, max_length=128)
    confirmation_note: str | None = Field(default=None, max_length=500)


class AlternativeProposalCreateRequest(StrictBaseModel):
    target_department_id: uuid.UUID
    rationale: str = Field(min_length=3, max_length=1000)


class AlternativeProposalReviewRequest(StrictBaseModel):
    proposalId: uuid.UUID
    decision: Literal["approved", "rejected"] = "approved"


class ResolutionReportUpdateRequest(StrictBaseModel):
    originalConcernSummary: str | None = Field(default=None, max_length=2000)
    departmentsAndActionsSummary: str | None = Field(default=None, max_length=3000)
    resolutionOutcome: str | None = Field(default=None, max_length=3000)
    nextSteps: str | None = Field(default=None, max_length=2000)
    authorizedContact: str | None = Field(default=None, max_length=255)


class CaseClosureRequest(StrictBaseModel):
    outcomeNotes: str = Field(min_length=3, max_length=3000)

    @field_validator("outcomeNotes")
    @classmethod
    def validate_notes(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) < 3:
            raise ValueError("Verified outcome notes are required to close a case.")
        return trimmed
